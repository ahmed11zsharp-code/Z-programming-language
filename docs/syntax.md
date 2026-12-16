# Zsharp (`.zs`) Language Specification

**Zsharp** is a strictly typed, object-oriented, systems-level programming language. It compiles directly to native CPU machine code and enforces compile-time memory safety through a borrow checker designed to produce plain-English diagnostics.

---

## 1. Program Entry Point

Every Zsharp executable starts by instantiating `class main` on the stack and invoking its `fn init()` constructor. No `static` boilerplate or standard library imports are required for basic I/O.

```zsharp
class main {
    fn init() {
        print("hello world");
    }
}
```

### Command-Line Arguments
To accept command-line arguments, overload `init` with an immutable string slice:

```zsharp
class main {
    fn init(args: &[String]) {
        print("Program started with {args.len()} arguments.");
    }
}
```

---

## 2. Variables & Strict Typing

Variables are **immutable by default** (`let`) and must be explicitly marked mutable (`var`). Types are strictly checked at compile time.

```zsharp
// Immutable variables
let version: f32 = 1.0;
let app_name: String = "Zsharp";

// Type inference is allowed when the type is unambiguous
let max_retries = 3; // Inferred as i32

// Mutable variable
var active_connections: u32 = 0;
active_connections += 1;
```

### Primitive Types

| Category | Types |
| :--- | :--- |
| **Signed Integers** | `i8`, `i16`, `i32`, `i64`, `isize` |
| **Unsigned Integers** | `u8`, `u16`, `u32`, `u64`, `usize` |
| **Floating-Point** | `f32`, `f64` |
| **Boolean & Char** | `bool` (`true` / `false`), `char` (4-byte Unicode scalar, e.g., `'Z'`) |
| **Strings** | `String` (heap-allocated, owned), `&str` (borrowed string slice) |

---

## 3. Ownership & Borrowing Rules

Zsharp prevents dangling pointers, data races, and double-frees at compile time without a garbage collector:

1. **Single Owner:** Every heap-allocated value has one owning variable. When the owner goes out of scope, the CPU immediately frees the memory.
2. **Move Semantics:** Assigning an owned object to another variable transfers ownership unless explicitly cloned.
3. **Borrowing:** Functions and variables can borrow data without taking ownership using `&` (shared read-only) or `&mut` (exclusive read-write).
4. **The Golden Rule:** At any given time, a value can have **either** multiple `&` shared borrows **or** one `&mut` mutable borrow—never both at once.

```zsharp
fn read_data(data: &String) {
    print(data); // Safe read-only borrow
}

fn append_tag(data: &mut String) {
    data.push(" [VERIFIED]"); // Safe exclusive mutation
}

class main {
    fn init() {
        var message: String = "System Ready";
        
        read_data(&message);       // Immutable borrow
        append_tag(&mut message);  // Mutable borrow
        print(message);            // Prints: System Ready [VERIFIED]
    }
}
```

---

## 4. Classes, Fields, and Methods

Zsharp uses `class` for heap-allocated reference objects and `struct` for lightweight, stack-allocated value types.

* **Visibility:** Fields and methods are `private` by default unless marked `public`.
* **Self Borrowing:** Methods must declare how they access the object instance:
  * `(&self)` — Reads fields without modifying the object.
  * `(&mut self)` — Modifies fields on the object.
  * `(self)` — Consumes the object (destroys it after the method finishes).

```zsharp
public class Server {
    private let host: String;
    private var port: u16;
    private var is_running: bool;

    // Constructor
    public fn init(host: String, port: u16) {
        self.host = host;
        self.port = port;
        self.is_running = false;
    }

    // Immutable method
    public fn status(&self) -> String {
        if self.is_running {
            return "Running on {self.host}:{self.port}";
        }
        return "Stopped";
    }

    // Mutable method
    public fn start(&mut self) {
        self.is_running = true;
        print("Server started.");
    }
}
```

---

## 5. Interfaces & Composition

Instead of deep inheritance chains that complicate memory layouts, Zsharp uses `interface` contracts and composition.

```zsharp
public interface Serializable {
    fn to_json(&self) -> String;
}

public class User implements Serializable {
    public let username: String;

    public fn init(username: String) {
        self.username = username;
    }

    public fn to_json(&self) -> String {
        return "{\"username\": \"{self.username}\"}";
    }
}
```

---

## 6. Control Flow & Error Handling

Zsharp has no `null` pointers or hidden exceptions. Missing values use `Option<T>` and recoverable errors use `Result<T, E>`.

### Loops and Conditionals
```zsharp
// If / Else (no parentheses required around conditions)
if count > 10 {
    print("Limit exceeded");
} else {
    print("Within limit");
}

// For loop over ranges or collections
for i in 0..5 {
    print("Index: {i}");
}

// While loop
while is_active {
    tick();
}
```

### Safe Error Handling (`Result` & `match`)
```zsharp
fn divide(a: f64, b: f64) -> Result<f64, String> {
    if b == 0.0 {
        return Err("Cannot divide by zero");
    }
    return Ok(a / b);
}

class main {
    fn init() {
        match divide(10.0, 2.0) {
            Ok(value) => print("Result: {value}"),
            Err(error) => print("Error: {error}"),
        }
    }
}
```

---

## 7. Modules & Package Imports

External dependencies managed by **zsharpPM** and internal project files are imported at the top of a `.zs` file using the `use` keyword.

```zsharp
use std.fs.File;
use net.http.Router; // External package from zsharpPM.toml
```
