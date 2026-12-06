## TOPIC: Linkage, ODR and inline

### PRACTICE_TASKS: Output Prediction and Bug Hunting

#### Q1
```cpp
// Q: Built with `g++ -std=c++20 a.cpp main.cpp`. What does it print?
// ---- counters.h ----
#pragma once
static int per_tu = 0;        // (1)
inline int shared = 0;        // (2)
const int limit = 5;          // (3)

// ---- a.cpp ----
#include "counters.h"
void bump_a() { ++per_tu; ++shared; }
const int* limit_a() { return &limit; }

// ---- main.cpp ----
#include <iostream>
#include "counters.h"
void bump_a();
const int* limit_a();
int main() {
    bump_a();
    ++per_tu;
    ++shared;
    std::cout << per_tu << ' ' << shared << ' ' << (limit_a() == &limit) << '\n';
}
```

**Answer:**
```
1 2 0
```

**Explanation:**
- `static int per_tu` has internal linkage: `a.cpp` and `main.cpp` each have their own. `main` sees only its own increment: `1`.
- `inline int shared` (C++17) has external linkage and is one object: both increments land on it: `2`.
- `const int limit` at namespace scope has internal linkage in C++: two objects, different addresses: `0`.
- `nm -C a.o`: `b per_tu`, `r limit` (local), `u shared` (GNU unique global).
- **Key Concept:** `static` and namespace-scope `const` give one copy per TU; `inline` gives one per program.

---

#### Q2
```cpp
// Q: Built with `g++ -std=c++20 -O0 a.cpp b.cpp main.cpp`, then with -O2. What is printed?
// ---- a.cpp ----
inline int version() { return 1; }
int version_from_a() { return version(); }

// ---- b.cpp ----
inline int version() { return 2; }
int version_from_b() { return version(); }

// ---- main.cpp ----
#include <iostream>
int version_from_a();
int version_from_b();
int main() { std::cout << version_from_a() << version_from_b() << '\n'; }
```

**Answer:**
```
ODR violation (ill-formed, no diagnostic required). Observed with GCC 11:
-O0: 11   (22 if b.cpp is listed before a.cpp)
-O2: 12
```

**Explanation:**
- Inline functions may be defined in several TUs only if all definitions are identical. These are not, and no tool complains: both objects export a weak `version()` and the linker keeps one.
- `-O0`: no inlining, so both TUs call the surviving copy; which one survives depends on link order.
- `-O2`: each TU inlines its own body, so each sees its own definition.
- `-flto -Wodr` in GCC 11 did not report it either.
- **Key Concept:** Differing inline definitions link silently; results depend on optimization and link order.

---

#### Q3
```cpp
// Q: Built with `g++ -std=c++20 a.cpp main.cpp`. What happens?
// ---- util.h ----
#pragma once
int square(int x) { return x * x; }     // defined in a header, not inline

// ---- a.cpp ----
#include "util.h"
int area_a() { return square(3); }

// ---- main.cpp ----
#include <iostream>
#include "util.h"
int area_a();
int main() { std::cout << area_a() + square(2) << "\n"; }
```

**Answer:**
```
Link error: multiple definition of `square(int)'; ... first defined here
```

**Explanation:**
- `#pragma once` only prevents double inclusion within one TU. Each of the two TUs still contains a strong, external definition of `square`.
- Fixes: mark it `inline` (header-only function), or keep only the declaration in the header and define it in one `.cpp`.
- Marking it `static` would also link, but gives every TU its own copy (see Q4).
- With `inline` the program prints `13`.
- **Key Concept:** Non-inline functions in headers break the "exactly one definition" rule; guards do not help across TUs.

---

#### Q4
```cpp
// Q: Built with `g++ -std=c++20 a.cpp main.cpp`. What does it print?
// ---- ids.h ----
#pragma once
static int next_id() {           // internal linkage: each TU gets its own function
    static int counter = 0;      // ... and therefore its own counter
    return ++counter;
}

// ---- a.cpp ----
#include "ids.h"
int id_from_a() { return next_id(); }

// ---- main.cpp ----
#include <iostream>
#include "ids.h"
int id_from_a();
int main() {
    int x = next_id();
    int y = id_from_a();
    int z = next_id();
    std::cout << x << ' ' << y << ' ' << z << '\n';
}
```

**Answer:**
```
1 1 2
```

**Explanation:**
- `static` gives `next_id` internal linkage, so `main.cpp` and `a.cpp` each have a separate function with a separate function-local `counter`.
- `x` and `z` come from `main.cpp`'s counter (1, 2); `y` from `a.cpp`'s (1).
- Replace `static` with `inline`: one function, one counter (`nm`: `u next_id()::counter`), output `1 2 3`.
- **Key Concept:** `static` in a header duplicates code and state per TU; `inline` shares them.

---

#### Q5
```cpp
// Q: Does this compile?
#include <iostream>

struct Stats {
    constinit static int hits = 0;
};

int main() { std::cout << Stats::hits << '\n'; }
```

**Answer:**
```
Compile error: ISO C++ forbids in-class initialization of non-const static member 'Stats::hits'
```

**Explanation:**
- A non-inline static data member declared in the class is only a declaration; it cannot carry an initializer unless it is `const` integral, `constexpr` or `inline`.
- `constinit` only requires constant initialization; it does not turn the declaration into a definition.
- Fix: `inline static constinit int hits = 0;` (C++20). The variable stays mutable.
- **Key Concept:** `inline` decides where a static member is defined; `constinit` decides how it is initialized.

**Fixed Version:**
```cpp
#include <iostream>

struct Stats {
    inline static constinit int hits = 0;
};

int main() {
    ++Stats::hits;
    std::cout << Stats::hits << '\n';   // 1
}
```

---

#### Q6
```cpp
// Q: Compile and link with -std=c++14 -O0, then with -std=c++17. What happens?
#include <algorithm>
#include <iostream>

struct Limits {
    static constexpr int max_items = 64;     // declaration with initializer
};

int main() {
    int requested = 100;
    int n = std::min(requested, Limits::max_items);   // binds const int&
    std::cout << n << '\n';
}
```

**Answer:**
```
-std=c++14 -O0: link error: undefined reference to `Limits::max_items'
-std=c++17:     64
```

**Explanation:**
- `std::min` takes its arguments by `const int&`. Binding a reference odr-uses `max_items`, which requires a definition with storage.
- In C++14 the in-class line is only a declaration; a definition `constexpr int Limits::max_items;` was needed in one `.cpp`.
- In C++17 `static constexpr` data members are implicitly `inline`, so the in-class line is the definition.
- `-std=c++14 -O2` linked and printed `64` because the call was inlined away: a debug-only link failure.
- **Key Concept:** Odr-use needs a definition; C++17 inline variables removed this classic trap.

---

#### Q7
```cpp
// Q: Does this compile?
extern "C" void notify(int code);
extern "C" void notify(double value);
int main() {}
```

**Answer:**
```
Compile error: conflicting declaration of C function 'void notify(double)'
```

**Explanation:**
- `extern "C"` disables name mangling: both declarations would produce the same symbol `notify`, so they cannot be two overloads.
- C++ overloading works at link time only because parameter types are encoded in mangled names (`_Z6notifyi`, `_Z6notifyd`).
- Give C-callable functions distinct names (`notify_int`, `notify_double`), optionally wrapped by C++ overloads.
- **Key Concept:** C language linkage means one function per name.

---

#### Q8
```cpp
// Q: Built with `g++ -std=c++20 -O0 parser.cpp lexer.cpp main.cpp`. What happens?
// ---- parser.cpp ----
#include <string>
struct Token {
    std::string text;
    Token() : text("parser") {}
};
std::string parser_name() { Token t; return t.text; }

// ---- lexer.cpp ----
struct Token {
    int kind;
    Token() : kind(7) {}
};
int lexer_kind() { Token t; return t.kind; }

// ---- main.cpp ----
#include <iostream>
#include <string>
std::string parser_name();
int lexer_kind();
int main() {
    std::cout << lexer_kind() << '\n';
    std::cout << parser_name() << '\n';
}
```

**Answer:**
```
ODR violation, undefined behaviour. Observed (GCC 11, -O0): "*** stack smashing detected ***: terminated"
(with lexer.cpp listed first: prints 7, then "terminate called after throwing an instance of 'std::bad_alloc'")
```

**Explanation:**
- Two different classes named `Token` with external linkage. Their constructors are defined in the class, so they are inline, emitted as weak `Token::Token()` symbols, and the linker keeps only one.
- One TU then runs the other TU's constructor on its own object:
  - `parser.cpp`'s constructor (a 32-byte `std::string`) running on `lexer.cpp`'s 4-byte stack object overwrites the stack: stack smashing.
  - `lexer.cpp`'s constructor running on `parser.cpp`'s object writes only an `int`, leaving the `std::string` as garbage; copying it throws `bad_alloc`.
- At -O2 the constructors were inlined and it printed `7` and `parser`: the bug hides in release builds.
- `-flto -Wodr` diagnoses it: "type 'struct Token' violates the C++ One Definition Rule".
- **Key Concept:** File-local types need an unnamed namespace, exactly like file-local functions.

**Fixed Version:**
```cpp
// ---- parser.cpp ----
#include <string>
namespace {
struct Token {
    std::string text;
    Token() : text("parser") {}
};
}  // namespace
std::string parser_name() { Token t; return t.text; }

// ---- lexer.cpp ----
namespace {
struct Token {
    int kind;
    Token() : kind(7) {}
};
}  // namespace
int lexer_kind() { Token t; return t.kind; }

// ---- main.cpp ----
#include <iostream>
#include <string>
std::string parser_name();
int lexer_kind();
int main() {
    std::cout << lexer_kind() << '\n';     // 7
    std::cout << parser_name() << '\n';    // parser
}
```

---

#### Q9
```cpp
// Q: Built with `g++ -std=c++20 config.cpp main.cpp`. What happens?
// ---- config.cpp ----
const int max_connections = 16;

// ---- main.cpp ----
#include <iostream>
extern const int max_connections;
int main() { std::cout << max_connections << '\n'; }
```

**Answer:**
```
Link error: undefined reference to `max_connections'
```

**Explanation:**
- In C++, a namespace-scope `const` variable without `extern` has internal linkage. `config.cpp` defines a private `max_connections` that no other TU can see.
- `main.cpp` declares an external one, which nobody defines.
- Fixes: `extern const int max_connections = 16;` in `config.cpp` (prints `16`), or put `inline constexpr int max_connections = 16;` in a shared header and drop the `extern` declarations.
- In C this program links, because C gives `const` globals external linkage: a classic difference when porting.
- **Key Concept:** `const` implies internal linkage at namespace scope unless declared `extern` or `inline`.

---

#### Q10
```cpp
// Q: Built with `g++ -std=c++20 -Wall -Wextra name.cpp main.cpp`. What happens?
// ---- name.cpp ----
char device_name[] = "sensor-7";

// ---- main.cpp ----
#include <iostream>
extern char* device_name;           // "it is a char string, so char*"
int main() { std::cout << device_name << '\n'; }
```

**Answer:**
```
Compiles and links without a warning. Undefined behaviour at run time.
One observed result (GCC 11, x86-64, -O0 and -O2): Segmentation fault.
```

**Explanation:**
- The definition is an array of 9 `char`s; the declaration says "a pointer is stored here". `main` loads the first 8 bytes of the text `"sensor-7"` and uses them as an address.
- The linker matches names only. A variable's symbol is not mangled with its type: `nm` shows a plain `D device_name` in `name.o` and `U device_name` in `main.o`, so the mismatch is invisible at link time.
- The two declarations of one entity with different types make the program ill-formed, no diagnostic required. Only whole-program tools see it: `-O2 -flto` warned "'device_name' violates the C++ One Definition Rule [-Wodr]".
- Fix: one header with `extern char device_name[];`, included by **both** files. The defining file then gets a compile-time check: changing the definition to `char* device_name` gives "conflicting declaration 'char* device_name'".
- Same trap for `extern int` vs `double`, or a stale hand-written `extern` after someone changes a global's type.
- **Key Concept:** Write every `extern` declaration once, in a header that the defining `.cpp` also includes; the linker does not check types.

**Fixed Version:**
```cpp
// ---- device.h ----
#pragma once
extern char device_name[];          // one declaration, shared by every TU

// ---- name.cpp ----
#include "device.h"
char device_name[] = "sensor-7";      // checked against device.h

// ---- main.cpp ----
#include <iostream>
#include "device.h"
int main() { std::cout << device_name << '\n'; }   // sensor-7
```

---

#### Q11
```cpp
// Q: Built with `g++ -std=c++20 a.cpp main.cpp`. What happens?
// ---- a.cpp ----
int counter = 0;
void tick_a() { ++counter; }

// ---- main.cpp ----
#include <iostream>
int counter = 0;
void tick_a();
int main() { tick_a(); ++counter; std::cout << counter << "\n"; }
```

**Answer:**
```
Link error: multiple definition of `counter'; ... first defined here
```

**Explanation:**
- A non-const namespace-scope variable has external linkage. Two TUs define the same external variable: two strong definitions.
- If each file wanted its own counter: `namespace { int counter = 0; }` (or `static`) in both.
- If they meant to share one: keep `int counter = 0;` in one file and `extern int counter;` in the other; the program then prints `2`.
- **Key Concept:** Decide per global whether it is file-local (internal linkage) or shared (one definition plus `extern` declarations).

---
