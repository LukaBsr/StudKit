"""Upload one native GLB through Roblox Open Cloud, only when asked to."""

import argparse
import http.client
import json
import os
import re
import secrets
import struct
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

API = "https://apis.roblox.com/assets/v1"
DASHBOARD = "https://create.roblox.com/dashboard/creations"
KEY_VARIABLE = "ROBLOX_API_KEY"
MAX_BYTES = 20_000_000
MAX_DESCRIPTION = 1000
MAX_REPLY = 1 << 20
DESCRIPTION = "Low-poly model made with StudKit"
# A socket timeout covers sending the whole body, so leave slow links room.
UPLOAD_TIMEOUT = 300
POLL_TIMEOUT = 30
POLL_DELAYS = (1, 2, 4, 8, 15, 15, 15, 30, 30)
MAX_RETRY_AFTER = 60

HINTS = {
    400: "check the owner ID, name and description, and that the upload costs no Robux",
    401: "check that the key is valid, enabled, not expired and allowed from this IP",
    403: "check that the key has asset:read and asset:write and may act for this owner",
    413: "the file is too large",
    429: "too many requests, wait before trying again",
}
UNCERTAIN = (
    "The model may or may not have been created. Nothing was sent again. "
    f"Look for it in {DASHBOARD} before you retry, or you may create a duplicate."
)


class PublishError(RuntimeError):
    """An upload that failed or whose outcome is unknown."""


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    """Never forward the key to an address chosen by a response."""

    def redirect_request(self, *args):
        return None


def read_glb(path):
    """Return the bytes of a complete glTF 2.0 binary within the upload limit."""
    with Path(path).open("rb") as stream:
        content = stream.read(MAX_BYTES + 1)
    if len(content) > MAX_BYTES:
        raise ValueError("file exceeds the 20 MB upload limit")
    if len(content) < 20 or content[:8] != b"glTF\x02\0\0\0":
        raise ValueError("expected a binary glTF 2.0 file")
    if struct.unpack_from("<I", content, 8)[0] != len(content):
        raise ValueError("GLB length differs from its header, export it again")
    offset, chunks = 12, []
    while offset < len(content):
        if len(content) - offset < 8:
            raise ValueError("incomplete GLB chunk, export it again")
        size, tag = struct.unpack_from("<I4s", content, offset)
        offset += 8
        if size % 4 or size > len(content) - offset:
            raise ValueError("incomplete GLB chunk, export it again")
        chunks.append((tag, content[offset : offset + size]))
        offset += size
    try:
        scene = json.loads(chunks[0][1]) if chunks[0][0] == b"JSON" else None
    except (ValueError, RecursionError):
        scene = None
    asset = scene.get("asset") if isinstance(scene, dict) else None
    if not isinstance(asset, dict) or asset.get("version") != "2.0":
        raise ValueError("GLB does not describe a glTF 2.0 asset")
    if not scene.get("meshes"):
        raise ValueError("GLB contains no mesh")
    return content


def asset_request(name, description, *, user=None, group=None):
    """Return the metadata sent with the file."""
    if (user is None) == (group is None):
        raise ValueError("expected either a user or a group")
    owner = user if group is None else group
    if type(owner) is not int or not 0 < owner < 2**63:
        raise ValueError("expected a positive owner ID")
    if not isinstance(name, str) or not name.strip() or not name.isprintable():
        raise ValueError("expected a name on one line without control characters")
    if (
        not isinstance(description, str)
        or not description.strip()
        or not description.replace("\n", "").isprintable()
    ):
        raise ValueError("expected a description without control characters")
    if len(description) > MAX_DESCRIPTION:
        raise ValueError(f"description exceeds {MAX_DESCRIPTION} characters")
    return {
        "assetType": "Model",
        "displayName": name,
        "description": description,
        "creationContext": {
            "creator": {"userId" if group is None else "groupId": str(owner)},
            # The service refuses the upload if it would cost more than this.
            "expectedPrice": 0,
        },
    }


def multipart(request, content):
    """Encode the form. No caller text reaches a header."""
    boundary = secrets.token_hex(24)
    body = b"".join(
        (
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="request"\r\n\r\n'
            f"{json.dumps(request)}\r\n"
            f"--{boundary}\r\n"
            'Content-Disposition: form-data; name="fileContent"; '
            'filename="model.glb"\r\n'
            "Content-Type: model/gltf-binary\r\n\r\n".encode("ascii"),
            content,
            f"\r\n--{boundary}--\r\n".encode("ascii"),
        )
    )
    return f"multipart/form-data; boundary={boundary}", body


def _key(value):
    value = (value or "").strip()
    if not value:
        raise ValueError(f"set {KEY_VARIABLE} to an Open Cloud API key")
    if not re.fullmatch(r"[!-~]+", value):
        raise ValueError(f"{KEY_VARIABLE} contains characters no API key has")
    return value


def _clean(value, key):
    """Make service text safe to print, and drop the key if it was echoed."""
    text = str(value).replace(key, "[key]")
    return "".join(c if c.isprintable() else " " for c in text)[:300].strip()


def _message(reply, key):
    """Return the explanation from any of the documented error shapes."""
    if not isinstance(reply, dict):
        return "no explanation given"
    errors = reply.get("errors")
    if isinstance(errors, list) and errors and isinstance(errors[0], dict):
        reply = errors[0]
    elif isinstance(errors, dict):
        return _clean(json.dumps(errors, ensure_ascii=False), key)
    text = reply.get("message") or reply.get("error") or reply.get("code")
    return _clean(text, key) if text else "no explanation given"


def _json(raw):
    try:
        return json.loads(raw)
    except (ValueError, RecursionError):
        return None


def _send(url, key, timeout, body=None, content_type=None):
    """Return status, headers and decoded JSON. Raise OSError without a reply."""
    headers = {"x-api-key": key, "Accept": "application/json"}
    if body is not None:
        headers["Content-Type"] = content_type
    request = urllib.request.Request(url, data=body, headers=headers)
    opener = urllib.request.build_opener(_NoRedirect)
    try:
        try:
            with opener.open(request, timeout=timeout) as reply:
                return reply.status, reply.headers, _json(reply.read(MAX_REPLY))
        except urllib.error.HTTPError as error:
            with error:
                return error.code, error.headers, _json(error.read(MAX_REPLY))
    except http.client.HTTPException as error:
        raise OSError(type(error).__name__) from None


def _refusal(status, reply, key):
    if 300 <= status < 400:
        return f"HTTP {status}: the service redirected the request, not followed"
    hint = HINTS.get(status)
    text = f"HTTP {status}: {_message(reply, key)}"
    return f"{text} ({hint})" if hint else text


def _operation(reply):
    """Return the operation ID if the reply has the documented path."""
    path = reply.get("path") if isinstance(reply, dict) else None
    match = isinstance(path, str) and re.fullmatch(
        r"operations/([A-Za-z0-9_-]{1,200})", path
    )
    return match[1] if match else None


def create(request, content, key, *, base=None):
    """Send the file once and return the first operation. Never retries."""
    key = _key(key)
    content_type, body = multipart(request, content)
    try:
        status, _, reply = _send(
            f"{base or API}/assets", key, UPLOAD_TIMEOUT, body, content_type
        )
    except OSError as error:
        reason = _clean(getattr(error, "reason", None) or error, key)
        raise PublishError(f"No reply to the upload ({reason}). {UNCERTAIN}") from None
    if status >= 500 or status in {408, 499}:
        raise PublishError(f"{_refusal(status, reply, key)}. {UNCERTAIN}")
    if status >= 300:
        raise PublishError(f"Upload refused. {_refusal(status, reply, key)}")
    if _operation(reply) is None:
        raise PublishError(f"The upload reply had no operation ID. {UNCERTAIN}")
    return reply


def wait(operation, key, *, base=None):
    """Poll an accepted upload for a bounded time and return its asset."""
    key = _key(key)
    identifier = _operation(operation)
    if identifier is None:
        raise ValueError("expected an operation returned by create")
    accepted = (
        f"Roblox accepted the upload as operation {identifier}. Do not send it "
        f"again before looking for the model in {DASHBOARD}."
    )
    reply, problem, pause = operation, "still in progress", 0
    for delay in (*POLL_DELAYS, None):
        if reply.get("done") is True:
            break
        if delay is None:
            raise PublishError(f"No result yet: {problem}. {accepted}")
        time.sleep(max(delay, pause))
        pause = 0
        try:
            status, headers, answer = _send(
                f"{base or API}/operations/{identifier}", key, POLL_TIMEOUT
            )
        except OSError as error:
            problem = _clean(getattr(error, "reason", None) or error, key)
            continue
        if status == 429 or status >= 500:
            problem = _refusal(status, answer, key)
            after = headers.get("Retry-After", "")
            if re.fullmatch(r"[0-9]{1,6}", after):
                pause = min(int(after), MAX_RETRY_AFTER)
            continue
        if status >= 300 or not isinstance(answer, dict):
            raise PublishError(
                f"Cannot read the result. {_refusal(status, answer, key)}. {accepted}"
            )
        reply, problem = answer, "still in progress"
    failure = reply.get("error") or reply.get("status")
    if failure:
        raise PublishError(f"Roblox could not import it: {_message(failure, key)}")
    asset = reply.get("response")
    if not isinstance(asset, dict) or not re.fullmatch(
        r"[1-9][0-9]*", str(asset.get("assetId"))
    ):
        raise PublishError(f"The result had no asset ID. {accepted}")
    moderation = asset.get("moderationResult")
    state = moderation.get("moderationState") if isinstance(moderation, dict) else None
    return {
        "id": str(asset["assetId"]),
        "moderation": _clean(state or "not reported", key),
    }


def _identifier(text):
    if not re.fullmatch(r"[1-9][0-9]{0,18}", text) or int(text) >= 2**63:
        raise argparse.ArgumentTypeError("expected a positive integer ID")
    return int(text)


def _print(text):
    """Never lose a result to a console that lacks one of its characters."""
    encoding = sys.stdout.encoding or "utf-8"
    print(text.encode(encoding, "backslashreplace").decode(encoding), flush=True)


def main():
    parser = argparse.ArgumentParser(
        prog="studkit-publish",
        description="Upload one GLB to Roblox as a new model. "
        f"The API key is read from {KEY_VARIABLE} only.",
        allow_abbrev=False,
    )
    parser.add_argument("glb", type=Path, help="GLB written by native mode")
    owner = parser.add_mutually_exclusive_group(required=True)
    owner.add_argument("--user", type=_identifier, metavar="ID", help="Owning user")
    owner.add_argument("--group", type=_identifier, metavar="ID", help="Owning group")
    parser.add_argument("--name", help="Model name, the file name by default")
    parser.add_argument("--description", default=DESCRIPTION)
    parser.add_argument("--yes", action="store_true", help="Upload without asking")
    parser.add_argument(
        "--dry-run", action="store_true", help="Check and show, but send nothing"
    )
    a, unknown = parser.parse_known_args()
    if unknown:
        # Do not repeat the text, it could be a key given by mistake.
        parser.error("unknown argument, see --help")
    try:
        content = read_glb(a.glb)
        name = a.glb.stem if a.name is None else a.name
        request = asset_request(name, a.description, user=a.user, group=a.group)
        key = None if a.dry_run else _key(os.environ.get(KEY_VARIABLE))
    except (OSError, ValueError) as error:
        parser.error(str(error))
    _print(f"File         {a.glb} ({len(content):,} bytes)")
    _print(f"Owner        {'group' if a.user is None else 'user'} {a.group or a.user}")
    _print(f"Name         {name}")
    _print(f"Description  {json.dumps(a.description, ensure_ascii=False)}")
    _print("Action       create a new model on Roblox")
    if a.dry_run:
        _print("Dry run, nothing was sent.")
        return
    if not a.yes:
        if not sys.stdin.isatty():
            parser.error("pass --yes to upload without a prompt")
        try:
            answer = input("Upload? [y/N] ")
        except (EOFError, KeyboardInterrupt):
            answer = ""
        if answer.strip().lower() not in {"y", "yes"}:
            raise SystemExit("Cancelled, nothing was sent.")
    try:
        operation = create(request, content, key)
        _print(f"Accepted     operation {_operation(operation)}")
        asset = wait(operation, key)
    except PublishError as error:
        parser.exit(1, f"{parser.prog}: {error}\n")
    except KeyboardInterrupt:
        parser.exit(1, f"\n{parser.prog}: Interrupted. {UNCERTAIN}\n")
    _print(f"Asset        {asset['id']} (rbxassetid://{asset['id']})")
    _print(f"Moderation   {asset['moderation']}")
    _print(f"Manage       {DASHBOARD}")
    if asset["moderation"] == "Rejected":
        parser.exit(1, f"{parser.prog}: Roblox moderation rejected this model\n")


if __name__ == "__main__":
    main()
