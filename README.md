# Zsharp (`.zs`) Programming Language & Ecosystem

**Zsharp** is a strictly typed, object-oriented, systems-level programming language built for bare-metal performance and developer clarity. It compiles directly to native CPU machine code with zero garbage collection overhead, pairing a clean class-based syntax with a strict borrow checker that explains memory errors in plain English.

---

## Core Architecture Pillars

* **Strictly Typed & Object-Oriented:** Clean `class` and `interface` design with immutable-by-default bindings (`let`) and explicit mutability (`var`).
* **Direct CPU Compilation (`zsc`):** Ahead-of-Time (AOT) compilation straight to native machine instructions via Cranelift (fast debug builds) and LLVM (optimized release builds).
* **Plain-English Borrow Checker:** Prevents dangling pointers, double-frees, and data races at compile time—translating lifetime conflicts into clear, actionable explanations.
* **Unified Package Manager (`zpm`):** Built-in dependency resolution, `zsharpPM.toml` manifests, and native build orchestration.
* **Cross-Platform IDE (`ZStudio`):** A VS Code-inspired workspace featuring a **Crimson Obsidian** dark theme, available as a native Windows `.exe` (Electron.js) and an installable mobile/tablet Progressive Web App (PWA).

---

## Quick Start: Hello, World!

Every Zsharp executable starts by instantiating `class main` on the stack and invoking its `fn init()` constructor:

```zsharp
class main {
    fn init() {
        print("hello world");
    }
}
```

### Run with `zsharpPM` (`zpm`)

```bash
# Create a new Zsharp project
zpm new hello_zsharp
cd hello_zsharp

# Compile and run directly on your CPU
zpm run
```

---

## Ecosystem Documentation

Explore the complete architectural specifications for each component of the Zsharp platform:

| Document | Component | Description |
| :--- | :--- | :--- |
| **[`syntax.md`](syntax.md)** | **Language Specification** | Core `.zs` syntax, `class main` entry points, strict types, `&`/`&mut` borrowing rules, interfaces, and pattern matching. |
| **[`compiler.md`](compiler.md)** | **Compiler Pipeline (`zsc`)** | Six-stage AOT compilation architecture (AST → Z-HIR → Z-MIR → CPU machine code) and the plain-English diagnostic engine. |
| **[`errors.md`](errors.md)** | **Borrow-Checker Error Catalog** | Plain-English diagnostics (`ZS001`–`ZS006`) with broken `.zs` examples, memory-safety explanations, and working fixes. |
| **[`stdlib.md`](stdlib.md)** | **Standard Library (`std`)** | Built-in prelude (`print`, `Option`, `Result`), borrow-safe collections (`List`, `Map`), file I/O, concurrency, and C FFI. |
| **[`zsharpPM.md`](zsharpPM.md)** | **Package Manager (`zpm`)** | Project directory layout, `zsharpPM.toml` manifest schema, deterministic lockfiles, and CLI build commands. |
| **[`zstudio.md`](zstudio.md)** | **Official IDE (`ZStudio`)** | Cross-platform Windows `.exe` and Android/iOS PWA architecture, Crimson Obsidian theme, and interactive lifetime lenses. |
| **[`ROADMAP.md`](ROADMAP.md)** | **Engineering Roadmap** | Phased development milestones from compiler bootstrap (`v0.1`) to ZStudio desktop/mobile releases (`v1.0`). |

---

## Repository Layout

When organizing your Zsharp documentation repository, place this `README.md` at the root alongside the specification files:

```text
zsharp-docs/
├── README.md          # Ecosystem overview and navigation hub (this file)
├── ROADMAP.md         # Phased engineering milestones (v0.1 to v1.0)
├── syntax.md          # Zsharp (.zs) language grammar and borrow semantics
├── compiler.md        # zsc native CPU compiler and diagnostic pipeline
├── errors.md          # Plain-English borrow-checker error catalog (ZS001–ZS006)
├── stdlib.md          # Core std modules, collections, and concurrency APIs
├── zsharpPM.md        # zpm CLI, dependency resolution, and zsharpPM.toml
└── zstudio.md         # ZStudio IDE (Windows Electron .exe + Mobile PWA)
