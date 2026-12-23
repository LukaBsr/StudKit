# Optional Rust prototype

The Python package works independently. Build the standalone worker with stable Rust and Cargo from the repository root.

```sh
cargo test --locked --manifest-path rust/Cargo.toml
cargo build --release --locked --manifest-path rust/Cargo.toml
rust/target/release/studkit-worker --protocol
```

Append .exe on Windows. The executable must report studkit-1. Build on each target platform. Only use a trusted binary since it runs with your local permissions.

## Use the prototype

```sh
python -m studkit examples/arcade.stud --mode native --rust-worker rust/target/release/studkit-worker
python -m studkit examples/arcade.stud --mode preview --rust-worker rust/target/release/studkit-worker --no-open
```

Omit --rust-worker for the Python reference. Supplying an unavailable or incompatible executable fails explicitly. The CLI accepts this flag only for recipe-based native exports and previews. An explicit choice keeps ordinary installs independent of Rust.

Python builds the recipe, resolves placements and writes the GLB, shape data, palette and collision files. The Rust worker runs once per nonempty layer, with every unique mesh of a scene in the same request. It validates faces, clips ears, corrects connected winding and returns flat normals. The separate RustWorker.transform(points, placement) API applies a batch of points from scene.placements. It does not change face order or collisions. The CLI keeps scene assembly in Python to avoid starting a process for each instance.

## Compare backends

```sh
python -m benchmarks.backends examples/arcade.stud --worker rust/target/release/studkit-worker
python -m benchmarks.backends --worker rust/target/release/studkit-worker --stress
```

The runner uses fresh Python processes and compares SHA-256 digests of the same ordered artifact bytes. A mismatch fails the run. Use --pack only with a trusted Python extension. CI runs a small public example on Linux. Manually triggering the Rust workflow also runs the stress case.

- Startup is the median of five fresh benchmark process launches including imports, shutdown and the optional protocol probe. OS caches are not cleared.
- Recipe results use three timed exports after one warm-up. Timing includes marshaling, subprocess launches, triangulation and in-memory serialization. Recipe construction, digest computation, disk writes and rendering are excluded.
- Stress streams 64 distinct grid tiles of 128 × 64 quads each. The 1,048,576 triangles cover a continuous surface in separate batches. Time sums the 64 exports. A single million-triangle allocation would have a different memory profile.
- Linux RSS samples the Python process and its immediate worker every 5 ms, including setup. Short peaks may be missed and shared pages can be counted twice. Other platforms return null.
- Worker bytes measure the extra uncompressed executable alongside the Python installation. The compiler and build directories are excluded.

### Reference run

Linux x86-64 in Docker Desktop, Python 3.13.18, Rust 1.93 release build. Both artifact comparisons passed. The separate stripped executable added 426,104 bytes.

| Public input | Engine | Export (ms) | Triangles/s | Startup (ms) | Sampled peak (KiB) |
| --- | --- | ---: | ---: | ---: | ---: |
| Arcade | Python | 45.89 | 35,302 | 106.24 | 23,624 |
| Arcade | Rust worker | 23.49 | 68,953 | 81.71 | 23,956 |
| 64 grid tiles | Python | 32,446.65 | 32,317 | 83.08 | 43,656 |
| 64 grid tiles | Rust worker | 10,309.39 | 101,711 | 97.07 | 64,704 |

The tiled workload exported 3.15 times as many triangles per second with the worker while using about 48% more sampled peak RSS. Startup varied between runs. Keep Python as the default for portability and use the worker where repeated export time justifies the extra process and memory. Recheck on the intended machine before choosing a backend.

### After the convex quad path

The reference run predates the direct triangulation of convex quads in Python. The same runner was repeated on 23 December 2026 on a shared 4-core Linux x86-64 virtual machine (Intel Xeon, 2.10 GHz) with Python 3.13.18. Artifact digests matched the worker and the previous Python code. Arcade is the range of two runs and the grid is a single run. Compare the columns with each other, not with the table above.

| Public input | Python before (ms) | Python after (ms) | Rust worker (ms) |
| --- | ---: | ---: | ---: |
| Arcade | 24.75–26.81 | 14.47–18.37 | 10.01–11.50 |
| 64 grid tiles | 15,847.48 | 8,084.01 | 5,377.81–5,465.68 |

On this machine the worker exported the grid 1.5 times as fast as Python, down from 2.9 times before the change. Memory use was not compared.
