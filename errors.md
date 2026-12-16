# Zsharp Plain-English Borrow-Checker Error Catalog

One of **Zsharp's** core goals is eliminating cryptic compiler messages. Instead of dumping raw lifetime equations, `zsc` (see `compiler.md`) translates Z-MIR control-flow conflicts into structured, plain-English diagnostics:

1. **What happened:** The exact variables, types, and line numbers in conflict.
2. **Why it's unsafe:** How the CPU memory could be corrupted, freed twice, or invalidated.
3. **How to fix it:** Concrete, copy-pasteable solutions—also surfaced as one-click **Quick Fixes** in **ZStudio** (see `zstudio.md`).

---

## Error Index

| Code | Error Name | Memory Bug Prevented |
| :--- | :--- | :--- |
| **`ZS001`** | Use After Move | Double-free / Reading freed heap memory |
| **`ZS002`** | Mutate While Borrowed | Dangling pointer / Iterator invalidation |
| **`ZS003`** | Multiple Mutable Borrows | Data race / Aliasing corruption |
| **`ZS004`** | Borrow Outlives Owner | Dangling reference to dropped stack/heap frame |
| **`ZS005`** | Mutate Immutable Binding | Accidental state mutation on `let` or `&` |
| **`ZS006`** | Partial Move of Class Field | Half-initialized object state during drop |

---

## `ZS001`: Use After Move

Occurs when ownership of a heap-allocated value (`String` or `class` instance) is transferred to a new variable or function, and the original variable is accessed afterward.

### Broken Code
```zsharp
fn consume_token(token: String) {
    print("Using token: {token}");
} // 'token' is freed from CPU memory here

class main {
    fn init() {
        let api_key: String = "zs_live_9981";
        consume_token(api_key); // Ownership moves here
        print(api_key);         // ERROR [ZS001]
    }
}
```

### Zsharp Compiler Output
> **Error [ZS001]:** Cannot use `api_key` on line 9 because its ownership was moved on line 8.
> **Why:** `consume_token()` took ownership of `api_key` and freed its heap memory when the function ended. Reading `api_key` afterward would read freed memory.
> **Fix:** Pass a read-only borrow (`&api_key`) instead, or pass `api_key.clone()`.

### Fixed Code
```zsharp
fn read_token(token: &String) {
    print("Using token: {token}");
}

class main {
    fn init() {
        let api_key: String = "zs_live_9981";
        read_token(&api_key); // Borrows without taking ownership
        print(api_key);       // Safe!
    }
}
```

---

## `ZS002`: Mutate While Borrowed

Occurs when you try to modify (`&mut`) a variable or collection while an immutable reference (`&`) is still actively reading it.

### Broken Code
```zsharp
class main {
    fn init() {
        var users = new List<String>();
        users.push("Ada");

        let first_user: &String = &users[0]; // Shared borrow starts
        users.push("Linus");                 // ERROR [ZS002]: Mutates 'users'
        print(first_user);                   // Shared borrow still active here
    }
}
```

### Zsharp Compiler Output
> **Error [ZS002]:** Cannot modify `users` on line 7 while `first_user` is borrowing it.
> **Why:** Adding `"Linus"` may force `List<String>` to allocate a larger block of CPU memory and move its items, leaving `first_user` pointing to invalid memory.
> **Fix:** Finish using `first_user` before calling `users.push()`, or `.clone()` the string.

### Fixed Code
```zsharp
class main {
    fn init() {
        var users = new List<String>();
        users.push("Ada");

        let first_user: &String = &users[0];
        print(first_user);   // Last use of 'first_user' — borrow ends here

        users.push("Linus"); // Safe to mutate now!
    }
}
```

---

## `ZS003`: Multiple Mutable Borrows

Occurs when two `&mut` exclusive references to the same value are active at the same time.

### Broken Code
```zsharp
class main {
    fn init() {
        var score: u32 = 10;

        let ref_a = &mut score; // First mutable borrow
        let ref_b = &mut score; // ERROR [ZS003]: Second mutable borrow

        *ref_a += 5;
        *ref_b += 10;
    }
}
```

### Zsharp Compiler Output
> **Error [ZS003]:** Cannot borrow `score` as mutable (`&mut`) on line 6 because `ref_a` already holds an exclusive mutable borrow from line 5.
> **Why:** Zsharp allows only one active writer at a time to prevent conflicting updates and data races.
> **Fix:** Complete updates through `ref_a` before creating `ref_b`.

### Fixed Code
```zsharp
class main {
    fn init() {
        var score: u32 = 10;

        let ref_a = &mut score;
        *ref_a += 5; // Last use of 'ref_a'

        let ref_b = &mut score;
        *ref_b += 10; // Safe!
    }
}
```

---

## `ZS004`: Borrow Outlives Owner

Occurs when a reference (`&`) tries to survive past the closing brace `}` where the variable it points to is destroyed.

### Broken Code
```zsharp
class main {
    fn init() {
        var outer_ref: &String;

        {
            let temp_name: String = "Temporary";
            outer_ref = &temp_name; // ERROR [ZS004]
        } // 'temp_name' is freed from CPU memory here

        print(outer_ref);
    }
}
```

### Zsharp Compiler Output
> **Error [ZS004]:** `temp_name` does not live long enough for `outer_ref` on line 7.
> **Why:** `temp_name` is destroyed at the closing brace on line 8, which would leave `outer_ref` pointing to freed memory on line 10.
> **Fix:** Declare `temp_name` in the same outer scope as `outer_ref`, or store an owned `.clone()`.

### Fixed Code
```zsharp
class main {
    fn init() {
        let temp_name: String = "Temporary";
        let outer_ref: &String = &temp_name;

        print(outer_ref); // Both live until the end of init()
    }
}
```

---

## `ZS005`: Mutate Immutable Binding

Occurs when attempting to modify a `let` variable or call a `(&mut self)` method on an immutable object or shared `&` reference.

### Broken Code
```zsharp
class main {
    fn init() {
        let port: u16 = 8080;
        port = 9090; // ERROR [ZS005]
    }
}
```

### Zsharp Compiler Output
> **Error [ZS005]:** Cannot assign a new value to immutable variable `port` on line 4.
> **Why:** `port` was declared with `let` (immutable by default in Zsharp).
> **Fix:** Change `let port` to `var port` on line 3 to allow mutation.

### Fixed Code
```zsharp
class main {
    fn init() {
        var port: u16 = 8080;
        port = 9090; // Safe!
    }
}
```

---

## `ZS006`: Partial Move of Class Field

Occurs when ownership of a single heap-allocated field is moved out of a `class` instance, leaving the parent object partially invalid.

### Broken Code
```zsharp
public class Packet {
    public var payload: String;

    public fn init(payload: String) {
        self.payload = payload;
    }
}

class main {
    fn init() {
        let pkt = new Packet("DATA_CHUNK");
        let raw_data: String = pkt.payload; // Moves field out of 'pkt'
        print(pkt.payload);                 // ERROR [ZS006]
    }
}
```

### Zsharp Compiler Output
> **Error [ZS006]:** Cannot read `pkt.payload` on line 13 because ownership of that field was moved to `raw_data` on line 12.
> **Why:** Moving `pkt.payload` leaves `pkt` in an incomplete state in memory.
> **Fix:** Borrow the field (`&pkt.payload`) or clone it (`pkt.payload.clone()`).

### Fixed Code
```zsharp
class main {
    fn init() {
        let pkt = new Packet("DATA_CHUNK");
        let raw_data: &String = &pkt.payload; // Borrows field safely
        print(pkt.payload);                   // Safe!
    }
}
```

---

## Controlling Diagnostic Verbosity

Developers can adjust how detailed these explanations appear in `zsharpPM.toml` (see `zsharpPM.md`):

```toml
[compiler]
# Options: "concise" (1-line summary), "standard" (What + Why), "detailed" (What + Why + Fix)
borrow_explain = "detailed"
```
