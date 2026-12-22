# Optional Rust prototype

The Python package works independently. Build the standalone worker with stable Rust and Cargo from the repository root.

```sh
cargo test --locked --manifest-path rust/Cargo.toml
cargo build --release --locked --manifest-path rust/Cargo.toml
rust/target/release/studkit-worker --protocol
```

Append .exe on Windows. The executable must report studkit-1. Build on each target platform. Only use a trusted binary since it runs with your local permissions.
