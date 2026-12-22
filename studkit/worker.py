"""Explicit path to a trusted, optional Rust worker."""

import subprocess
from pathlib import Path


def check_worker(path):
    binary = Path(path).resolve(strict=True)
    result = subprocess.run([binary, "--protocol"], capture_output=True, timeout=10)
    if result.returncode or result.stdout.strip() != b"studkit-1":
        raise ValueError("Incompatible StudKit worker")
    return binary
