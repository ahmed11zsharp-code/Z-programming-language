# Contributing to Zsharp (`.zs`)

Welcome to **Zsharp**! Whether you're a teen coder building your first compiler feature, writing test cases, or improving documentation, we're excited to build this language together.

---

## 1. Local Setup

Zsharp's current prototype (`v0.1`) runs on **Python 3.11+** with zero external dependencies.

### Fork & Clone
1. Click **Fork** at the top right of the [Zsharp repository](https://github.com).
2. Clone your fork locally:
   ```bash
   git clone https://github.com<your-username>/Z-programming-language-.git
   cd Z-programming-language-
   ```
3. Verify your setup by running a `.zs` file:
   ```bash
   python run_zsharp.py test_hello.zs
   ```

---

## 2. How the Compiler Pipeline Works

Before diving into the code, here is how each file fits together:

1. **`zsharp.py` (Lexer & Parser):** Turns `.zs` source text into tokens and builds the Abstract Syntax Tree (AST).
2. **`Z-HIR.py` (High-Level IR):** Desugars syntax (like `for` loops and string interpolation) and checks types, interfaces, and `let` vs. `var` mutability.
3. **`Z-MIR.py` (Mid-Level IR & Borrow Checker):** Builds a Control-Flow Graph (CFG) and enforces ownership/borrowing rules (`ZS001`–`ZS006`) with plain-English diagnostics.
4. **`Z-MIR_engine.py` (Interpreter):** Executes the lowered program and records deterministic scope drops.
5. **`zpm.py` (Package Manager):** Handles `zsharpPM.toml` manifests, lockfiles, and CLI commands (`new`, `add`, `check`, `build`, `run`, `test`).
6. **`run_zsharp.py` (Runner):** Connects all four stages end-to-end.

---

## 3. Finding Something to Work On

* Check the **[Issues](https://github.com)** tab for tasks labeled **`good first issue`** or **`help wanted`**.
* Comment on an issue (e.g., *"I'd like to work on this!"*) so two people don't accidentally build the exact same thing at once.
* Have a new idea? Open an issue or start a **Discussion** before writing large changes so we can design it together.

---

## 4. Submitting a Pull Request (PR)

1. **Create a new branch** for your feature or fix:
   ```bash
   git checkout -b fix/my-feature-name
   ```
2. **Make your changes** and test them against both valid `.zs` programs and broken borrow-checker cases (`ZS001`–`ZS006`).
3. **Keep code clean:**
   * Stick to Python standard library modules so anyone can run Zsharp without installing extra packages.
   * Keep borrow-checker error messages clear, friendly, and written in plain English.
4. **Commit and push** your branch:
   ```bash
   git add .
   git commit -m "Add array indexing support in Z-HIR and Z-MIR_engine"
   git push origin fix/my-feature-name
   ```
5. Go to GitHub and click **Compare & pull request**. Describe what you changed and link the issue number (for example, `Closes #3`).

---

## 5. Community Guidelines

* **Be supportive and respectful:** Many contributors here are students and young developers learning systems programming together.
* **Ask questions openly:** Nobody knows everything about compilers on day one—if something in `Z-HIR.py` or `Z-MIR.py` is confusing, ask in an issue!
* **Stay safe:** Keep all project discussions, reviews, and collaboration on GitHub.
