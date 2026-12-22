"""Explicit path to a trusted, optional Rust worker."""

import struct
import subprocess
from pathlib import Path


def check_worker(path):
    binary = Path(path).resolve(strict=True)
    result = subprocess.run([binary, "--protocol"], capture_output=True, timeout=10)
    if result.returncode or result.stdout.strip() != b"studkit-1":
        raise ValueError("Incompatible StudKit worker")
    return binary


class RustWorker:
    """One local subprocess per nonempty mesh layer or transform batch."""

    def __init__(self, path):
        self.binary = check_worker(path)

    def _run(self, request):
        try:
            proc = subprocess.run(
                [self.binary], input=request, capture_output=True, timeout=180
            )
        except subprocess.TimeoutExpired as exc:
            raise ValueError("Rust worker timed out") from exc
        if proc.returncode:
            raise ValueError(
                proc.stderr.decode(errors="replace").strip() or "Rust worker failed"
            )
        return proc.stdout

    @staticmethod
    def _points(header, points):
        request = bytearray(header)
        request.extend(struct.pack("<I", len(points)))
        for p in points:
            if len(p) != 3:
                raise ValueError("Expected finite XYZ points")
            request.extend(struct.pack("<3d", *p))
        return request

    def transform(self, points, placement):
        *values, axis = placement
        header = struct.pack(
            "<4s10d",
            b"POS1",
            *values,
            -1 if axis == "x" else 1,
            -1 if axis == "z" else 1,
        )
        raw = self._run(self._points(header, points))
        if len(raw) != 24 * len(points):
            raise ValueError("Invalid transformed points")
        return list(struct.iter_unpack("<3d", raw))

    def triangulate(self, points, faces, paint):
        if len(faces) != len(paint):
            raise ValueError("Expected one material per face")
        if not points and not faces:
            return []
        request = self._points(b"TRI1", points)
        request.extend(struct.pack("<I", len(faces)))
        for i, face in enumerate(faces):
            if any(type(x) is not int or not 0 <= x < len(points) for x in face):
                raise ValueError(f"Face {i + 1} has invalid vertex indices")
            request.extend(struct.pack(f"<I{len(face)}I", len(face), *face))
        raw = self._run(request)
        if len(raw) != 40 * sum(len(face) - 2 for face in faces):
            raise ValueError("Invalid Rust triangle count")
        return [
            (a, b, c, paint[i], (x, y, z))
            for i, a, b, c, x, y, z in struct.iter_unpack("<4I3d", raw)
        ]
