# zsharpPM — Package Manager & Build System Architecture

**`zsharpPM`** (invoked via the CLI as `zpm`) is the official package manager, dependency resolver, and native build orchestrator for **Zsharp (`.zs`)**. It manages external libraries, cross-compilation targets, and direct CPU machine-code builds without requiring external build tools like Make or CMake.

---

## 1. Standard Project Structure

Running `zpm init my_app` generates a standardized workspace layout recognized by both the Zsharp compiler and **ZStudio**:

```text
my_app/
├── zsharpPM.toml       # Project manifest, dependencies, and compiler flags
├── zsharpPM.lock       # Auto-generated exact dependency & checksum lockfile
├── src/
│   ├── main.zs         # Default entry point containing `class main { fn init() }`
│   └── utils/
│       └── math.zs     # Internal module imported via `use utils.math;`
├── tests/
│   └── math_test.zs    # Automated unit & borrow-safety tests
└── target/
    ├── debug/          # Fast unoptimized CPU binaries for development
    └── release/        # Fully optimized native machine-code executables
```

---

## 2. The `zsharpPM.toml` Manifest

Every Zsharp project is configured through `zsharpPM.toml` at the repository root.

```toml
[package]
name = "my_app"
version = "0.1.0"
edition = "2026"
authors = ["Developer <dev@example.com>"]
description = "A high-performance Zsharp native application"
license = "MIT"
entry = "src/main.zs"

[compiler]
# Target CPU architecture ("native", "x86_64-linux", "aarch64-macos", "x86_64-windows")
target = "native"
# Borrow-checker diagnostic verbosity ("concise", "standard", "detailed")
borrow_explain = "detailed"
# Optimization level for release builds (0 = none, 3 = maximum speed, "s" = binary size)
opt_level = 3

[dependencies]
# Fetched from the central Zsharp Registry
net_http = "2.4.1"
json_parser = { version = "1.1.0", features = ["simd"] }

# Local workspace or Git dependency
crypto_core = { git = "https://github.com", tag = "v0.9.0" }
shared_models = { path = "../shared_models" }

[dev-dependencies]
ztest_mock = "0.4.2"
```

---

## 3. Core CLI Commands (`zpm`)

`zpm` wraps package management and direct CPU compilation into a single unified CLI:

| Command | Description |
| :--- | :--- |
| `zpm new <name>` | Creates a new project directory with `zsharpPM.toml` and `src/main.zs`. |
| `zpm add <pkg>` | Resolves the latest compatible version, updates `zsharpPM.toml`, and downloads the source. |
| `zpm remove <pkg>` | Removes a dependency from `zsharpPM.toml` and cleans unused cached artifacts. |
| `zpm build` | Compiles `.zs` files and dependencies into a native debug binary (`target/debug/`). |
| `zpm build --release` | Compiles with full CPU optimizations, LTO (Link-Time Optimization), and stripped debug symbols. |
| `zpm run` | Builds and immediately executes the binary starting at `class main { fn init() }`. |
| `zpm check` | Runs type-checking and the borrow checker without emitting CPU machine code (fast feedback). |
| `zpm test` | Compiles and runs all test suites inside the `tests/` directory. |
| `zpm publish` | Verifies documentation, runs tests, and packages the library for the Zsharp Registry. |

---

## 4. Dependency Resolution & Lockfile (`zsharpPM.lock`)

* **Deterministic Builds:** `zpm` generates `zsharpPM.lock` automatically on the first build. It records exact semantic versions, dependency trees, and SHA-256 cryptographic hashes so every team member and CI server compiles identical code.
* **Source-Based Compilation:** Because Zsharp compiles directly to target CPU instructions, registry packages are distributed as verified `.zs` source archives rather than pre-compiled binaries. `zpm` compiles each dependency locally for your exact CPU architecture and caches the compiled `.zobj` artifacts globally.
* **Zero Dependency Hell:** If two dependencies require incompatible major versions of the same sub-package (e.g., `v1.x` and `v2.x`), `zpm` isolates their internal module namespaces at compile time so both can coexist safely in the same binary.

---

## 5. How Packages Map to `.zs` Code

Once added to `zsharpPM.toml`, packages become immediately available in `.zs` files using their manifest key name:

```zsharp
// Standard library module
use std.io;

// External package declared in zsharpPM.toml
use net_http.Server;
use json_parser.JsonValue;

class main {
    fn init() {
        var server = new Server("127.0.0.1", 8080);
        server.start();
    }
}
```

---

## 6. ZStudio IDE Integration Hooks

`zpm` exposes a built-in background daemon (`zpm daemon`) that **ZStudio** connects to automatically:
* **Auto-Sync:** Saving `zsharpPM.toml` in ZStudio triggers `zpm` to download new packages and update autocomplete indexes in real time.
* **Inline Borrow & Build Diagnostics:** Compiler and borrow-checker errors from `zpm check` stream directly into ZStudio's editor gutter as structured JSON diagnostics.

