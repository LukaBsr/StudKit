"""Compare native artifacts or stream 64 independent 16,384-triangle grid tiles."""

import argparse
import hashlib
import json
import statistics
import subprocess
import sys
import time
from pathlib import Path

from studkit.__main__ import build, load_recipe
from studkit.native import artifacts
from studkit.worker import RustWorker


def tile(index):
    points = [
        (x + 128 * (index % 8), 0, z + 64 * (index // 8))
        for z in range(65)
        for x in range(129)
    ]
    faces = [
        (i, i + 129, i + 130, i + 1)
        for z in range(64)
        for x in range(128)
        for i in [129 * z + x]
    ]
    return dict(
        name=f"Tile{index}",
        palette={"rock": "879199"},
        triangles=16384,
        groups=[(points, faces, ["rock"] * len(faces)), ([], [], [])],
    )


def measure(args):
    worker = RustWorker(args.worker) if args.worker else None
    data = None if args.stress else build(load_recipe(args.recipe), args.pack)
    digest = hashlib.sha256()

    def export(model):
        start = time.perf_counter()
        files = artifacts(model, worker=worker)
        elapsed = time.perf_counter() - start
        for key in sorted(files):
            digest.update(files[key])
        return elapsed

    if args.stress:
        total = sum(export(tile(i)) for i in range(64))
        triangles = 64 * 16384
    else:
        export(data)
        digest = hashlib.sha256()
        total = statistics.median(export(data) for _ in range(3))
        triangles = data["triangles"]
    print(
        json.dumps(
            dict(
                triangles=triangles,
                ms=round(total * 1000, 2),
                triangles_s=round(triangles / total),
                digest=digest.hexdigest(),
            )
        )
    )


def rss(pid):
    # Linux snapshot of the Python host and the current synchronous worker.
    folder = Path("/proc") / str(pid)
    try:
        children = (folder / "task" / str(pid) / "children").read_text().split()
        return sum(
            int(line.split()[1])
            for item in [pid, *children]
            for line in (Path("/proc") / str(item) / "status").read_text().splitlines()
            if line.startswith("VmRSS:")
        )
    except (OSError, ValueError):
        return 0


def run(args, worker):
    cmd = [sys.executable, "-m", "benchmarks.backends", "--child"]
    if worker:
        cmd += ["--worker", str(worker)]
    times = []
    for _ in range(5):
        start = time.perf_counter()
        subprocess.run([*cmd, "--startup"], check=True)
        times.append(time.perf_counter() - start)
    cmd += ["--stress"] if args.stress else [str(args.recipe)]
    if args.pack:
        cmd += ["--pack", str(args.pack)]
    peak = 0
    with subprocess.Popen(cmd, stdout=subprocess.PIPE, text=True) as proc:
        while proc.poll() is None:
            if sys.platform == "linux":
                peak = max(peak, rss(proc.pid))
            time.sleep(0.005)
        if proc.returncode:
            raise RuntimeError("benchmark subprocess failed")
        result = json.loads(proc.stdout.read())
    result.update(
        startup_ms=round(statistics.median(times) * 1000, 2),
        peak_rss_kib=peak or None,
        worker_bytes=worker.stat().st_size if worker else 0,
    )
    return result


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "recipe", type=Path, nargs="?", default=Path("examples/arcade.stud")
    )
    parser.add_argument("--pack", type=Path)
    parser.add_argument("--worker", type=Path)
    parser.add_argument("--stress", action="store_true")
    parser.add_argument("--child", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--startup", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    if args.startup:
        if args.worker:
            RustWorker(args.worker)
    elif args.child:
        measure(args)
    else:
        if not args.worker:
            parser.error("--worker is required")
        reference = run(args, None)
        print("python", json.dumps(reference), flush=True)
        candidate = run(args, args.worker)
        print("rust", json.dumps(candidate), flush=True)
        if reference["digest"] != candidate["digest"]:
            raise ValueError("native artifact mismatch")


if __name__ == "__main__":
    main()
