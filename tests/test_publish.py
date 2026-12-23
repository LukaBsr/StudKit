import io
import json
import re
import struct
import tempfile
import threading
import unittest
from contextlib import redirect_stderr, redirect_stdout
from email.parser import BytesParser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from unittest.mock import patch

from studkit import publish
from studkit.glb import glb_bytes
from studkit.native import palette_png

KEY = "secret+key/with=signs"
OPERATION = {"path": "operations/abc-123", "done": False}
ASSET = {
    "path": "operations/abc-123",
    "done": True,
    "response": {
        "assetId": "2205400862",
        "moderationResult": {"moderationState": "Reviewing"},
    },
}


def model():
    points = [(0, 0, 0), (1, 0, 0), (0, 1, 0)]
    layers = [(points, [(0, 1, 2, 0, (0, 0, 1))]), ([], [])]
    return glb_bytes("Port", layers, palette_png([(1, 2, 3)]))


class Handler(BaseHTTPRequestHandler):
    def answer(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        self.server.seen.append((self.command, self.path, self.headers, body))
        status, reply, headers = self.server.replies.pop(0)
        if status is None:
            self.close_connection = True
            return
        if status == "stall":
            self.server.release.wait(10)
            self.close_connection = True
            return
        raw = reply if isinstance(reply, bytes) else json.dumps(reply).encode("utf-8")
        self.send_response(status)
        for name, value in headers.items():
            self.send_header(name, value)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    do_GET = do_POST = answer

    def log_message(self, *args):
        pass


class Terminal(io.StringIO):
    def isatty(self):
        return True


class FakeCloud(unittest.TestCase):
    """Every test talks to a local server, never to the real address."""

    def setUp(self):
        self.server = self.serve()
        self.base = f"http://127.0.0.1:{self.server.server_port}"
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.glb = Path(temp.name) / "Port.glb"
        self.glb.write_bytes(model())
        self.sleep = self.replace(publish.time, "sleep")
        self.replace(publish, "API", self.base)
        environment = patch.dict(
            "os.environ", {"no_proxy": "127.0.0.1", publish.KEY_VARIABLE: KEY}
        )
        environment.start()
        self.addCleanup(environment.stop)

    def replace(self, target, name, *value):
        patcher = patch.object(target, name, *value)
        self.addCleanup(patcher.stop)
        return patcher.start()

    def serve(self):
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
        server.replies, server.seen = [], []
        server.release = threading.Event()
        thread = threading.Thread(target=server.serve_forever, args=(0.01,))
        thread.start()
        for step in (server.server_close, thread.join, server.shutdown):
            self.addCleanup(step)
        self.addCleanup(server.release.set)
        return server

    def reply(self, status, body=None, **headers):
        headers = {name.replace("_", "-"): value for name, value in headers.items()}
        self.server.replies.append((status, body, headers))

    def run_main(self, *arguments, stdin=None):
        out, err = io.StringIO(), io.StringIO()
        argv = ["studkit-publish", str(self.glb), *arguments]
        code = 0
        with (
            patch("sys.argv", argv),
            patch("sys.stdin", stdin or io.StringIO()),
            redirect_stdout(out),
            redirect_stderr(err),
        ):
            try:
                publish.main()
            except SystemExit as stop:
                code = stop.code
        self.assertNotIn(KEY, out.getvalue() + err.getvalue() + str(code))
        return code, out.getvalue(), err.getvalue()

    def upload(self):
        request = publish.asset_request("Port", "A port", user=7)
        return publish.wait(publish.create(request, model(), KEY), KEY)


class UploadTests(FakeCloud):
    def test_request_on_the_wire(self):
        self.reply(200, OPERATION)
        self.reply(200, OPERATION)
        self.reply(200, ASSET)
        self.assertEqual(self.upload(), {"id": "2205400862", "moderation": "Reviewing"})
        post, first, second = self.server.seen
        self.assertEqual(post[:2], ("POST", "/assets"))
        self.assertEqual(first[:2], ("GET", "/operations/abc-123"))
        self.assertEqual(second[:2], first[:2])
        self.assertTrue(all(seen[2]["x-api-key"] == KEY for seen in self.server.seen))
        self.assertNotIn(KEY.encode(), post[3])
        head = f"Content-Type: {post[2]['Content-Type']}\r\n\r\n".encode()
        meta, file = BytesParser().parsebytes(head + post[3]).get_payload()
        self.assertEqual(
            meta.get_param("name", header="Content-Disposition"), "request"
        )
        self.assertEqual(
            json.loads(meta.get_payload()),
            {
                "assetType": "Model",
                "displayName": "Port",
                "description": "A port",
                "creationContext": {"creator": {"userId": "7"}, "expectedPrice": 0},
            },
        )
        self.assertEqual(
            file.get_param("name", header="Content-Disposition"), "fileContent"
        )
        self.assertEqual(file.get_content_type(), "model/gltf-binary")
        self.assertIn(b"\r\n\r\n" + model() + b"\r\n--", post[3])

    def test_hostile_text_stays_inside_the_json_part(self):
        hostile = '"; filename="x" --boundary é'
        request = publish.asset_request(hostile, "a\nb", group=9)
        self.assertEqual(request["creationContext"]["creator"], {"groupId": "9"})
        content_type, body = publish.multipart(request, model())
        boundary = content_type.partition("boundary=")[2].encode()
        self.assertEqual(body.count(b"--" + boundary), 3)
        self.assertEqual(body.count(b"Content-Disposition"), 2)
        self.assertNotEqual(content_type, publish.multipart(request, model())[0])

    def test_refusals_explain_and_send_once(self):
        shapes = (
            {"code": 3, "message": "Because"},
            {"errors": [{"code": 0, "message": "Because"}]},
            {"errors": {"assetId": ["Because"]}},
            {"error": "Because"},
        )
        for status in (400, 401, 403, 413, 429):
            for shape in shapes:
                with self.subTest(status=status, shape=shape):
                    self.server.seen.clear()
                    self.reply(status, shape)
                    with self.assertRaisesRegex(
                        publish.PublishError, f"refused. HTTP {status}: .*Because"
                    ) as caught:
                        self.upload()
                    self.assertIn(publish.HINTS[status], str(caught.exception))
                    self.assertEqual(len(self.server.seen), 1)

    def test_uncertain_uploads_are_never_repeated(self):
        cases = (
            (500, {"message": "Oops"}),
            (503, b"<html>"),
            (200, b"not json"),
            (200, {"path": "operations/../assets/1"}),
            (200, {"path": "operations/a\nb"}),
            (None, None),
            ("stall", None),
        )
        with patch.object(publish, "UPLOAD_TIMEOUT", 0.3):
            for status, body in cases:
                with self.subTest(status=status, body=body):
                    self.server.seen.clear()
                    self.reply(status, body)
                    with self.assertRaisesRegex(
                        publish.PublishError, "may or may not.*duplicate"
                    ):
                        self.upload()
                    self.assertEqual(len(self.server.seen), 1)
        self.sleep.assert_not_called()

    def test_redirects_do_not_carry_the_key(self):
        other = self.serve()
        target = f"http://127.0.0.1:{other.server_port}/assets"
        for status in (301, 302, 303, 307, 308):
            with self.subTest(status=status):
                self.reply(status, {}, Location=target)
                with self.assertRaisesRegex(publish.PublishError, "not followed"):
                    self.upload()
                self.reply(200, OPERATION)
                self.reply(status, {}, Location=target)
                with self.assertRaisesRegex(publish.PublishError, "not followed"):
                    self.upload()
        self.assertEqual(other.seen, [])

    def test_polling_backs_off_and_stops(self):
        self.reply(200, OPERATION)
        for _ in publish.POLL_DELAYS:
            self.reply(200, OPERATION)
        with self.assertRaisesRegex(publish.PublishError, "abc-123.*Do not send"):
            self.upload()
        self.assertEqual(
            [call.args[0] for call in self.sleep.call_args_list],
            list(publish.POLL_DELAYS),
        )
        self.assertEqual(sum(seen[0] == "POST" for seen in self.server.seen), 1)

    def test_polling_survives_temporary_failures(self):
        self.reply(200, OPERATION)
        self.reply(429, {}, Retry_After="20")
        self.reply(503, b"")
        self.reply(None)
        self.reply(429, {}, Retry_After="999999")
        self.reply(200, ASSET)
        self.assertEqual(self.upload()["id"], "2205400862")
        self.assertEqual(
            [call.args[0] for call in self.sleep.call_args_list], [1, 20, 4, 8, 60]
        )

    def test_polling_reports_missing_read_scope(self):
        self.reply(200, OPERATION)
        self.reply(403, {"message": "No"})
        with self.assertRaisesRegex(
            publish.PublishError, "asset:read.*accepted.*abc-123"
        ):
            self.upload()

    def test_failed_and_incomplete_operations(self):
        done = {**OPERATION, "done": True}
        for reply, message in (
            ({**done, "error": {"code": 3, "message": "Bad mesh"}}, "Bad mesh"),
            ({**done, "status": {"message": "Bad mesh"}}, "Bad mesh"),
            (done, "no asset ID"),
            ({**done, "response": {"assetId": "x"}}, "no asset ID"),
        ):
            with self.subTest(reply=reply):
                self.reply(200, reply)
                with self.assertRaisesRegex(publish.PublishError, message):
                    self.upload()

    def test_service_text_is_safe_to_print(self):
        self.reply(400, {"message": f"\x1b[2J{KEY}\n" + "x" * 999})
        with self.assertRaises(publish.PublishError) as caught:
            self.upload()
        text = str(caught.exception)
        self.assertTrue(text.isprintable())
        self.assertIn("[key]", text)
        self.assertNotIn(KEY, text)
        self.assertLess(len(text), 500)


class ValidationTests(unittest.TestCase):
    def read(self, content):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "Model.glb"
            path.write_bytes(content)
            return publish.read_glb(path)

    def test_glb(self):
        good = model()
        self.assertEqual(self.read(good), good)

        def rebuild(value, tag=b"JSON"):
            text = json.dumps(value).encode()
            text += b" " * (-len(text) % 4)
            chunk = struct.pack("<I4s", len(text), tag) + text
            return struct.pack("<4sII", b"glTF", 2, 12 + len(chunk)) + chunk

        for content, message in (
            (b"", "binary glTF"),
            (b"PK\3\4" + good[4:], "binary glTF"),
            (good[:4] + b"\1" + good[5:], "binary glTF"),
            (good[:-1], "differs from its header"),
            (good + b"\0", "differs from its header"),
            (good[:12] + b"\xfc\xff\xff\xff" + good[16:], "incomplete"),
            (rebuild({"asset": {"version": "2.0"}, "meshes": [{}]}, b"BIN\0"), "2.0"),
            (rebuild({"asset": {"version": "1.0"}, "meshes": [{}]}), "2.0"),
            (rebuild([]), "2.0"),
            (rebuild({"asset": {"version": "2.0"}}), "no mesh"),
        ):
            with self.subTest(message=message, size=len(content)):
                with self.assertRaisesRegex(ValueError, message):
                    self.read(content)

    def test_size_limit(self):
        good = model()
        with patch.object(publish, "MAX_BYTES", len(good)):
            self.assertEqual(self.read(good), good)
        with patch.object(publish, "MAX_BYTES", len(good) - 1):
            with self.assertRaisesRegex(ValueError, "20 MB"):
                self.read(good)

    def test_metadata(self):
        for name, description, owner in (
            ("", "ok", dict(user=1)),
            ("a\r\nb", "ok", dict(user=1)),
            ("ok", " ", dict(user=1)),
            ("ok", "a\0b", dict(user=1)),
            ("ok", "x" * 1001, dict(user=1)),
            ("ok", "ok", {}),
            ("ok", "ok", dict(user=1, group=1)),
            ("ok", "ok", dict(user=0)),
            ("ok", "ok", dict(group=True)),
            ("ok", "ok", dict(user=2**63)),
        ):
            with self.subTest(name=name, owner=owner), self.assertRaises(ValueError):
                publish.asset_request(name, description, **owner)
        publish.asset_request("ok", "x" * 1000, user=1)

    def test_keys(self):
        self.assertEqual(publish._key(f" {KEY}\r\n"), KEY)
        for value in (None, "", " ", "one\r\ntwo", "clé"):
            with self.subTest(value=value), self.assertRaises(ValueError) as caught:
                publish._key(value)
            if value and value.strip():
                self.assertNotIn(value, str(caught.exception))


class CommandTests(FakeCloud):
    def test_dry_run_needs_no_key_and_sends_nothing(self):
        with patch.dict("os.environ"):
            del publish.os.environ[publish.KEY_VARIABLE]
            code, out, _ = self.run_main("--group", "12", "--dry-run", "--yes")
        self.assertEqual(code, 0)
        for text in (str(self.glb), f"{len(model()):,} bytes", "group 12", "Port"):
            self.assertIn(text, out)
        self.assertIn("nothing was sent", out)
        self.assertEqual(self.server.seen, [])

    def test_confirmed_upload(self):
        for arguments, stdin in (
            (["--yes"], None),
            ([], Terminal("y\n")),
        ):
            with self.subTest(arguments=arguments):
                self.reply(200, OPERATION)
                self.reply(200, ASSET)
                code, out, err = self.run_main("--user", "7", *arguments, stdin=stdin)
                self.assertEqual((code, err), (0, ""))
                self.assertIn("rbxassetid://2205400862", out)
                self.assertIn("Reviewing", out)

    def test_no_upload_without_consent(self):
        for stdin, message in (
            (Terminal("\n"), "Cancelled"),
            (Terminal("no\n"), "Cancelled"),
            (Terminal(""), "Cancelled"),
            (io.StringIO("y\n"), "pass --yes"),
        ):
            with self.subTest(message=message):
                code, _, err = self.run_main("--user", "7", stdin=stdin)
                self.assertIn(message, f"{code} {err}")
                self.assertNotEqual(code, 0)
        self.assertEqual(self.server.seen, [])

    def test_missing_key_stops_before_the_prompt(self):
        with patch.dict("os.environ", {publish.KEY_VARIABLE: ""}):
            code, out, err = self.run_main("--user", "7", "--yes")
        self.assertEqual((code, out), (2, ""))
        self.assertIn(publish.KEY_VARIABLE, err)

    def test_bad_arguments(self):
        for arguments in (
            [],
            ["--user", "1", "--group", "2"],
            ["--user", "0"],
            ["--user", "-1"],
            ["--user", "1_0"],
            ["--group", "9223372036854775808"],
            ["--user", "1", "--key", KEY],
            ["--user", "1", f"--key={KEY}"],
            ["--user", "1", "--y"],
        ):
            with self.subTest(arguments=arguments):
                self.assertEqual(self.run_main(*arguments)[0], 2)
        self.assertEqual(self.server.seen, [])

    def test_failures_exit_with_one(self):
        self.reply(500, {})
        code, _, err = self.run_main("--user", "7", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("may or may not", err)
        rejected = {"moderationResult": {"moderationState": "Rejected"}}
        self.reply(200, {**ASSET, "response": {**ASSET["response"], **rejected}})
        code, out, err = self.run_main("--user", "7", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("2205400862", out)
        self.assertIn("rejected", err)

    def test_interruption_warns_about_duplicates(self):
        with patch.object(publish, "_send", side_effect=KeyboardInterrupt):
            code, _, err = self.run_main("--user", "7", "--yes")
        self.assertEqual(code, 1)
        self.assertIn("duplicate", err)

    def test_output_survives_a_narrow_console(self):
        raw = io.BytesIO()
        with redirect_stdout(io.TextIOWrapper(raw, encoding="cp1252")) as out:
            publish._print("é \u4e2d")
            out.flush()
            self.assertEqual(raw.getvalue().strip(), b"\xe9 \\u4e2d")


class SeparationTests(unittest.TestCase):
    def test_nothing_else_uses_this_module(self):
        for path in Path(publish.__file__).parent.glob("*.py"):
            if path.name != "publish.py":
                source = path.read_text(encoding="utf-8")
                self.assertIsNone(
                    re.search(r"(import|\.|-)\s*publish\b", source), path.name
                )

    def test_address(self):
        self.assertEqual(publish.API, "https://apis.roblox.com/assets/v1")


if __name__ == "__main__":
    unittest.main()
