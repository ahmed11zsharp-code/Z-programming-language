<img width="1200" height="896" alt="zsharp-icon" src="https://github.com/user-attachments/assets/94b1e5aa-7832-4d0c-9fe1-efd11907b5ef" />

# Zsharp (`.zs`) Programming Language

Zsharp is an experimental, statically typed, object-oriented programming language designed around memory safety and clear compiler diagnostics. It pairs a clean class-based syntax with a borrow checker (`ZS001`–`ZS006`) that explains ownership and lifetime errors in plain English.

---

## Project Status

* **Working Prototype (`v0.1`):**
  * **Lexer & Recursive-Descent Parser:** Full `.zs` parsing for classes, structs, interfaces, generics, pattern matching, ranges, and string interpolation.
  * **Z-HIR Lowering & Type Checking:** Desugars `for` loops and string interpolation while validating types and mutability (`let` vs. `var`).
  * **Z-MIR Control-Flow & Borrow Checker:** Detects use-after-move (`ZS001`), mutate-while-borrowed (`ZS002`), double mutable borrows (`ZS003`), dangling borrows (`ZS004`), immutable mutation (`ZS005`), and partial field moves (`ZS006`).
  * **Z-MIR Interpreter:** Executes `.zs` programs directly in Python and tracks deterministic scope drops.
  * **Package Manager CLI:** Scaffold projects, manage `zsharpPM.toml` dependencies, and generate lockfiles.
* **Planned / Looking for Contributors:**
  * Native machine-code backend (Cranelift / LLVM codegen)
  * Expanded standard library (`List`, `Map`, file I/O)
  * VS Code syntax highlighting and editor tooling

---

## Quick Start (Runs Today)

### 1. Clone the Repository
```bash
git clone https://github.com
cd Z-programming-language
```

### 2. Run Your First `.zs` Program
Create a file named `hello.zs`:
```zsharp
class main {
    fn init() {
        print("hello world");
    }
}
```

Run it through the full compiler and interpreter pipeline (requires Python 3.11+):
```bash
python run_zsharp.py hello.zs
```

---

## Repository Map

* `zsharp.py` — Tokenizer and recursive-descent AST parser
* `Z-HIR.py` — High-level IR lowering and static type checks
* `Z-MIR.py` — Control-flow graph builder and borrow checker
* `Z-MIR_engine.py` — Tree/CFG execution engine for `v0.1`
* `zpm.py` — Project and dependency manager CLI
* `run_zsharp.py` — End-to-end runner connecting all four compiler stages
* `syntax.md`, `compiler.md`, `errors.md`, `stdlib.md`, `ROADMAP.md` — Language and architecture docs

---
----------------
# a live 15 second preview of zsharp


https://github.com/user-attachments/assets/baad2eb6-c4c1-4436-bffe-0fb6d4b738be





## Join the Team & Contribute

I'm Ahmed, a 13-year-old developer building Zsharp, and I'm looking for fellow teen coders, compiler enthusiasts, and builders to team up on this project!

### Ways You Can Help
* **Write Test Cases:** Add `.zs` programs that test edge cases or trigger borrow-checker errors (`ZS001`–`ZS006`).
* **Expand the Runtime:** Add support for arrays, standard library collections, and built-in functions in `Z-MIR_engine.py`.
* **Build Tooling:** Help create a VS Code syntax extension or improve CLI commands in `zpm.py`.
* **Explore Native Codegen:** Help prototype LLVM or Cranelift compilation from Z-MIR.

### How to Get Involved
1. Check the **Issues** tab for tasks labeled `good first issue`.
2. Fork the repository, create a new branch, and open a **Pull Request**.
3. Open a **GitHub Issue** or **Discussion** to share ideas, report bugs, or say hello!
