# Zsharp Standard Library (`std`) Specification

The **Zsharp Standard Library (`std`)** provides core data structures, memory-safe collections, file/network I/O, and multi-threading primitives. Built directly on top of OS system calls with zero garbage collection overhead, `std` enforces Zsharp's ownership and borrowing rules (see `syntax.md`) across every API.

---

## 1. The Automatic Prelude (`std.prelude`)

Every `.zs` file automatically imports `std.prelude` without requiring explicit `use` statements. This keeps minimal programs clean while exposing core types and I/O:

* **Console I/O:** `print(msg: &str)`
* **Owned & Borrowed Strings:** `String`, `&str`
* **Safe Error & Nullability Types:** `Option<T>` (`Some(T)`, `None`) and `Result<T, E>` (`Ok(T)`, `Err(E)`)
* **Core Collections:** `List<T>` (dynamic array) and `Map<K, V>` (hash map)
* **Core Interfaces:** `Clone`, `Equatable`, `Printable`, `Drop`

```zsharp
class main {
    fn init() {
        // print() and List<T> are available immediately via std.prelude
        var items = new List<String>();
        items.push("Zsharp");
        print("Loaded: {items.len()} item");
    }
}
```

---

## 2. Core Module Hierarchy

All non-prelude modules live under the `std` namespace and are imported via `use`:

| Module | Purpose & Key Classes |
| :--- | :--- |
| `std.io` | Standard input/output, buffered readers/writers (`Console`, `Reader`, `Writer`). |
| `std.fs` | Cross-platform file system access (`File`, `Path`, `Directory`). |
| `std.collections` | Specialized memory-safe structures (`Set<T>`, `Queue<T>`, `Stack<T>`). |
| `std.net` | TCP/UDP sockets and HTTP primitives (`TcpListener`, `TcpStream`, `UdpSocket`). |
| `std.sync` | Thread-safe ownership wrappers (`Mutex<T>`, `Arc<T>`, `Channel<T>`). |
| `std.time` | Monotonic clocks, durations, and timers (`Instant`, `Duration`). |
| `std.sys` | OS environment variables, CLI arguments, and process exit codes (`Env`, `Process`). |

---

## 3. Borrow-Safe Collections (`List<T>` & `Map<K, V>`)

Collections own their heap memory and free all elements automatically when dropped. Accessing elements returns **borrowed references** (`&T` or `&mut T`) so the compiler guarantees you never hold a dangling pointer if the collection resizes.

```zsharp
class main {
    fn init() {
        var scores = new Map<String, u32>();
        scores.insert("Alice", 95);
        scores.insert("Bob", 88);

        // .get() returns Option<&u32> (an immutable borrow)
        match scores.get("Alice") {
            Some(score) => print("Alice's score: {score}"),
            None => print("Player not found"),
        }
    }
}
```

> **Borrow Checker Protection:** If you hold an active reference `let s = scores.get("Alice")` and try to call `scores.insert("Charlie", 70)` on the next line, `zsc` blocks compilation with a plain-English error explaining that inserting could reallocate the map's memory and invalidate `s`.

---

## 4. File System & Error Handling (`std.fs`)

Zsharp has no hidden exceptions. All fallible OS operations return `Result<T, IoError>`, forcing safe handling at compile time. Files are automatically closed by the CPU when their owning variable goes out of scope (RAII / Deterministic Drop).

```zsharp
use std.fs.File;

class main {
    fn init() {
        match File.read_to_string("config.toml") {
            Ok(contents) => {
                print("Config loaded ({contents.len()} bytes)");
            },
            Err(err) => {
                print("Failed to read file: {err.message()}");
            }
        }
        // File handle is guaranteed closed here
    }
}
```

---

## 5. Fearless Concurrency (`std.sync`)

Because Zsharp enforces single ownership and exclusive `&mut` access at compile time, **data races are impossible**. To share mutable state across CPU threads, `std.sync` provides explicit synchronization wrappers:

* **`Arc<T>` (Atomic Reference Counted):** Allows multiple threads to safely share read-only ownership of an object.
* **`Mutex<T>` (Mutual Exclusion):** Wraps a value so only one thread can acquire a `&mut T` lock at a time.

```zsharp
use std.sync.Thread;
use std.sync.Mutex;
use std.sync.Arc;

class main {
    fn init() {
        let counter = new Arc<Mutex<u32>>(new Mutex<u32>(0));
        let worker_counter = counter.clone();

        let handle = Thread.spawn(fn() {
            var guard = worker_counter.lock(); // Acquires exclusive &mut u32
            *guard += 1;
        }); // Lock automatically releases here

        handle.join();
        print("Final count: {*counter.lock()}");
    }
}
```

---

## 6. Low-Level CPU & FFI Interop (`std.ffi`)

For systems programming, hardware drivers, or calling existing C libraries, `std.ffi` allows direct C ABI interoperability inside explicitly marked `unsafe` blocks—isolating raw pointer operations from safe Zsharp code:

```zsharp
use std.ffi.c_int;

extern "C" {
    fn abs(input: c_int) -> c_int;
}

class main {
    fn init() {
        let result = unsafe { abs(-42) };
        print("Absolute value: {result}");
    }
}
```

