# Zsharp Compiler (`zsc`) Pipeline Architecture

**`zsc`** is the official Ahead-of-Time (AOT) native compiler for **Zsharp (`.zs`)**. It parses Zsharp's object-oriented syntax (see `syntax.md`), enforces strict type and ownership rules without a garbage collector, and lowers verified code directly into native CPU machine instructions.

---

## 1. End-to-End Compilation Pipeline

Every `.zs` file passes through six deterministic stages before producing an executable binary:

```text
  [.zs Source Files]
          │
          ▼
  1. Lexer & Parser ──────────► Abstract Syntax Tree (AST)
          │
          ▼
  2. Name & Type Resolver ────► High-Level IR (Z-HIR)
          │
          ▼
  3. Borrow & Ownership Engine ─► Mid-Level Control-Flow IR (Z-MIR)
          │                      └─► Plain-English Error Engine (ZS001–ZS999)
          ▼
  4. Memory & Drop Inserter ──► Deterministic Stack/Heap Free Instructions
          │
          ▼
  5. Optimizer & LLVM/Cranelift Backend ─► Target Assembly (.s / .zobj)
          │
          ▼
  6. Native Linker ───────────► Standalone CPU Executable (.exe / ELF / Mach-O)
```

---

## 2. Detailed Stage Breakdown

### Stage 1: Lexer & Recursive-Descent Parser
* **Tokenization:** Converts `.zs` text into strict tokens (`class`, `fn`, `let`, `var`, `&`, `&mut`, `->`, literals, and exact `line:column` byte spans).
* **AST Construction:** Builds an Abstract Syntax Tree representing classes, interfaces, methods, and expressions.
* **Entry Point Verification:** Locates `class main` and verifies a valid `fn init()` constructor exists (either `fn init()` or `fn init(args: &[String])`).

### Stage 2: Strict Type Checker & Z-HIR
* **Type Resolution:** Resolves all explicit types (`u32`, `String`, `Server`) and infers unambiguous local `let`/`var` bindings.
* **Interface Enforcement:** Verifies that any `class` declaring `implements InterfaceName` provides exact matching method signatures and `&self` / `&mut self` mutability contracts.
* **Desugaring:** Lowers high-level OOP constructs (such as `for` loops, string interpolation `"Hello {name}"`, and method calls `obj.start()`) into explicit function calls (`Server::start(&mut obj)`).

### Stage 3: Borrow Checker & Z-MIR (Control-Flow Graph)
Before generating any CPU instructions, `zsc` lowers Z-HIR into **Z-MIR** (a Control-Flow Graph tracking every variable's birth, borrow, mutation, and death across all `if`/`else` branches and loops):
* **Move Tracking:** Flags use-after-move errors if an owned variable (`String` or `class` instance) is accessed after ownership transferred elsewhere.
* **Alias Verification:** Ensures no `&mut` exclusive borrow overlaps with any active `&` shared borrow or another `&mut` borrow.
* **Lifetime Inference:** Automatically computes reference lifetimes across method calls (`&self` -> returned `&str`) so developers rarely need manual lifetime annotations.

### Stage 4: Deterministic Memory & Drop Insertion
Because Zsharp has **no garbage collector**, the compiler injects automatic cleanup instructions directly into Z-MIR:
* **Stack Allocation:** Primitive types, `struct` values, and `class main` are placed directly on the CPU call stack.
* **Heap Allocation & Drop:** `class` instances and `String` buffers are allocated on the heap. At the exact closing brace `}` where an owner's scope ends, `zsc` inserts an automatic `drop()` call to free the memory immediately.

### Stage 5: Backend Code Generation (CPU Targets)
`zsc` supports two compilation backends selectable via `zsharpPM.toml` (see `zsharpPM.md`):
* **Fast Debug Backend (Cranelift):** Compiles `.zs` directly to machine code in milliseconds for instant `zpm run` feedback during development.
* **Release Backend (LLVM):** Applies aggressive inlining, dead-code elimination, SIMD vectorization, and Link-Time Optimization (LTO) for `zpm build --release`.
* **WASM Target (`wasm32-unknown`):** Compiles the frontend stages (Stages 1–3) into `zsc.wasm` so the **ZStudio mobile/tablet PWA** can run full type and borrow checks offline in the browser.

---

## 3. Plain-English Diagnostic Engine

Unlike traditional systems compilers that output cryptic lifetime equations, `zsc` maps every Z-MIR graph conflict to a structured human-readable template:

1. **The Conflict (What):** Names the exact variables and line numbers involved.
2. **The Cause (Why):** Explains the timeline of the borrow in plain language (e.g., *"borrowed on line 4, still needed on line 9"*).
3. **The Fix (How):** Suggests concrete code adjustments (reordering lines, using `.clone()`, or narrowing scope with `{ ... }`).

### Dual Output Modes
* **CLI Mode (`zpm build`):** Prints color-coded terminal arrows pointing directly to the conflicting lines.
* **IDE JSON Mode (`zsc --diag-format=json`):** Streams exact line/column ranges and automated quick-fix patches directly into **ZStudio** (see `zstudio.md`).

---

## 4. Direct `zsc` CLI Usage

While most developers invoke the compiler through `zpm`, `zsc` can compile standalone `.zs` files directly:

```bash
# Compile a single file into a native executable
zsc main.zs -o app.exe

# Run type and borrow checks only (no binary output)
zsc --check main.zs

# Emit raw CPU assembly to inspect generated machine instructions
zsc --emit=asm main.zs
```

