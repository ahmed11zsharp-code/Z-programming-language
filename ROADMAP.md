# Zsharp Ecosystem Engineering Roadmap

This roadmap outlines the phased development plan for building the **Zsharp (`.zs`)** native compiler (`zsc`), standard library (`std`), package manager (`zpm`), and **ZStudio** cross-platform IDE.

---

## Phase 1: Core Language & Compiler Bootstrap (`v0.1` — Alpha)
**Goal:** Compile and execute basic `.zs` programs directly on the CPU with strict static typing.

- [ ] **Lexer & AST Parser:** Implement tokenization and recursive-descent parsing for `class`, `struct`, `fn init()`, `let`, `var`, primitives, and control flow (`if`, `for`, `while`, `match`).
- [ ] **Type Checker (`Z-HIR`):** Enforce strict compile-time type checking, interface contracts (`implements`), and `Option<T>` / `Result<T, E>` exhaustiveness.
- [ ] **Cranelift Debug Backend:** Emit native machine code for x86_64 (Windows/Linux) and ARM64 (macOS) so `class main { fn init() { print("hello world"); } }` compiles into a standalone binary.
- [ ] **Minimal `std.prelude`:** Implement `print()`, `String`, `&str`, and basic stack/heap memory allocation hooks.

---

## Phase 2: Plain-English Borrow Checker (`v0.3` — Memory Safety)
**Goal:** Eliminate garbage collection by enforcing compile-time ownership and human-readable error diagnostics.

- [ ] **Control-Flow Graph (`Z-MIR`):** Lower Z-HIR into basic blocks tracking variable births, moves, borrows (`&` / `&mut`), and scope exits.
- [ ] **Deterministic Drop Insertion:** Automatically inject heap `drop()` and stack cleanup instructions at closing braces `}`.
- [ ] **Plain-English Diagnostic Engine:** Implement error templates `ZS001` through `ZS006` (see `errors.md`) with exact line/column spans, **Why** explanations, and **Fix** suggestions.
- [ ] **JSON Diagnostic Stream (`--diag-format=json`):** Expose structured borrow errors for IDE consumption.

---

## Phase 3: Standard Library & `zsharpPM` (`v0.5` — Tooling)
**Goal:** Enable multi-file projects, third-party dependencies, and production-grade systems programming.

- [ ] **`zpm` CLI & Manifest Parser:** Build `zpm new`, `zpm add`, `zpm check`, `zpm build`, and `zpm run` backed by `zsharpPM.toml` and `zsharpPM.lock`.
- [ ] **Core `std` Modules:** Deliver borrow-safe `List<T>`, `Map<K, V>`, `std.fs` (File I/O), `std.net` (TCP/UDP), and `std.sync` (`Arc<T>`, `Mutex<T>`, `Thread`).
- [ ] **LLVM Release Backend:** Integrate LLVM optimization passes (`opt_level = 3`, SIMD, and Link-Time Optimization) for `zpm build --release`.
- [ ] **Central Package Registry:** Launch the online registry hosting verified `.zs` source archives with namespace isolation.

---

## Phase 4: ZStudio Desktop & Mobile PWA (`v0.8` — Beta)
**Goal:** Deliver the official Crimson Obsidian IDE across Windows desktops, tablets, and smartphones.

- [ ] **Zsharp Language Server (`zls`):** Provide real-time autocomplete, `fn init()` snippets, go-to-definition, and inline borrow error cards.
- [ ] **Crimson Obsidian UI & Lifetime Lenses:** Build the Monaco-based editor theme (`#0D0D10` dark mode + `#DC143C` crimson accents) with visual gutter bars showing `&` and `&mut` borrow scopes.
- [ ] **Windows `.exe` Release (Electron.js):** Bundle `zsc.exe`, `zpm.exe`, and `node-pty` embedded terminal into a one-click Windows installer.
- [ ] **Android & iOS PWA:** Compile `zsc` frontend stages (Stages 1–3) to WebAssembly (`zsc.wasm`), add the mobile touch symbol bar (`{ }`, `->`, `&mut`), and connect to remote cloud runners.

---

## Phase 5: Production Stability & Self-Hosting (`v1.0` — General Availability)
**Goal:** Lock in language stability and prove Zsharp's systems capabilities.

- [ ] **1.0 Syntax & ABI Freeze:** Guarantee backward compatibility for all `.zs` 1.x code and `zsharpPM.toml` manifests.
- [ ] **Self-Hosted Tooling:** Rewrite `zpm` (the package manager) and `zls` (the language server) in pure Zsharp (`.zs`).
- [ ] **C ABI FFI (`std.ffi`):** Stabilize `extern "C"` and `unsafe` blocks for hardware drivers and native C library bindings.
