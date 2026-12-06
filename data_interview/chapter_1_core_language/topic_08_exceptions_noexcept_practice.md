## TOPIC: Exceptions and noexcept

### PRACTICE_TASKS: Output Prediction and Bug Hunting

#### Q1
```cpp
// Q: What does this print?
#include <iostream>

struct UploadError {
    int attempts = 1;
};

int main() {
    try {
        try {
            throw UploadError{};
        } catch (UploadError e) {
            e.attempts = 5;
            throw;
        }
    } catch (const UploadError& e) {
        std::cout << "attempts = " << e.attempts << '\n';
    }
}
```

**Answer:**
```
attempts = 1
```

**Explanation:**
- `catch (UploadError e)` copies the exception object into the parameter `e`.
- `e.attempts = 5` modifies that copy.
- `throw;` rethrows the original exception object, which still has `attempts == 1`.
- Catching by non-const reference (`catch (UploadError& e)`) would make the change visible to the outer handler.
- **Key Concept:** A by-value handler works on a copy; `throw;` always rethrows the original object.

---

#### Q2
```cpp
// Q: What does this print?
#include <iostream>
#include <string>

int main() {
    try {
        throw "disk full";
    } catch (const std::string& s) {
        std::cout << "string: " << s << '\n';
    } catch (const char* s) {
        std::cout << "c-string: " << s << '\n';
    }

    try {
        throw 7;
    } catch (long) {
        std::cout << "long\n";
    } catch (unsigned) {
        std::cout << "unsigned\n";
    } catch (...) {
        std::cout << "unknown\n";
    }
}
```

**Answer:**
```
c-string: disk full
unknown
```

**Explanation:**
- A string literal decays: the exception object has type `const char*`. `std::string`'s converting constructor is a user-defined conversion, which handler matching never uses.
- `throw 7` throws an `int`. Integral conversions (`int` to `long`, `int` to `unsigned`) are not applied when matching handlers.
- Only derived-to-base and pointer conversions are allowed.
- **Key Concept:** Handlers match by type, not by convertibility; throw class types derived from `std::exception`.

---

#### Q3
```cpp
// Q: Does this program terminate? What does it print?
#include <iostream>
#include <stdexcept>

void save(bool fail) {
    if (fail) throw std::runtime_error("write error");
}

void autosave() noexcept {
    try {
        save(true);
    } catch (const std::exception& e) {
        std::cout << "autosave handled: " << e.what() << '\n';
    }
}

int main() {
    autosave();
    std::cout << "still running\n";
}
```

**Answer:**
```
autosave handled: write error
still running
```

**Explanation:**
- `noexcept` only forbids exceptions from **leaving** `autosave`. Throwing and catching inside it is fine.
- `save` itself is not `noexcept`, and calling it from a `noexcept` function is not a compile error.
- If the handler were removed, the exception would reach the `noexcept` boundary and `std::terminate` would be called.
- **Key Concept:** `noexcept` is about escape, not about what happens inside the function.

---

#### Q4
```cpp
// Q: What does this print?
#include <iostream>
#include <string>

void log(const std::string&) {}   // body cannot throw, not declared noexcept
int compute(int x) noexcept { return x * 2; }

struct Buffer {
    std::string data;
};

int main() {
    auto plain = [] { return 1; };
    auto marked = []() noexcept { return 1; };
    Buffer b;
    std::cout << noexcept(log("x")) << noexcept(compute(1))
              << noexcept(plain()) << noexcept(marked())
              << noexcept(compute) << noexcept(Buffer(std::move(b)))
              << noexcept(Buffer(b)) << '\n';
}
```

**Answer:**
```
0101110
```

**Explanation:**
- `log("x")`: `log` is not declared `noexcept` (and the argument creates a `std::string`, which may allocate): 0.
- `compute(1)`: declared `noexcept`: 1.
- `plain()`: lambdas are not implicitly `noexcept`: 0. `marked()`: 1.
- `noexcept(compute)`: naming a function (no call) cannot throw: 1. A common slip when `noexcept(f())` was intended.
- `Buffer(std::move(b))`: the implicit move constructor is `noexcept` because `std::string`'s is: 1.
- `Buffer(b)`: the implicit copy constructor copies a `std::string`, which may allocate: 0.
- Nothing is evaluated: `noexcept` operands are unevaluated, so `b` is not actually moved.
- **Key Concept:** The `noexcept` operator reads declarations (explicit or implicit), never function bodies.

---

#### Q5
```cpp
// Q: Does this compile with -std=c++17 or later?
#include <iostream>

void onTick() { std::cout << "tick\n"; }

using SafeCallback = void (*)() noexcept;

void registerTimer(SafeCallback cb) { cb(); }

int main() {
    registerTimer(onTick);
}
```

**Answer:**
```
Compile error: invalid conversion from 'void (*)()' to 'SafeCallback' {aka 'void (*)() noexcept'}
```

**Explanation:**
- Since C++17 `noexcept` is part of the function type. A potentially-throwing function cannot be converted to a pointer to a `noexcept` function.
- The opposite direction (passing a `noexcept` function where `void (*)()` is expected) is allowed.
- Before C++17 the exception specification was not part of the type, and C++14 does not even allow `noexcept` in a type alias ([except.spec]): Clang 14 rejects the alias with `-std=c++14`, GCC 11 accepts it as an extension.
- **Key Concept:** Function pointer types can demand `noexcept` at compile time; mark the callback `noexcept` to satisfy them.

**Fixed Version:**
```cpp
#include <iostream>

void onTick() noexcept { std::cout << "tick\n"; }

using SafeCallback = void (*)() noexcept;

void registerTimer(SafeCallback cb) { cb(); }

int main() {
    registerTimer(onTick);   // tick
}
```

---

#### Q6
```cpp
// Q: What does this print? Does the program terminate?
#include <iostream>
#include <stdexcept>
#include <string>

struct ParseError : std::runtime_error {
    explicit ParseError(int line) : std::runtime_error(describe(line)) {}
    static std::string describe(int line) {
        if (line <= 0) throw std::invalid_argument("bad line number");
        return "parse error at line " + std::to_string(line);
    }
};

void parse(int line) { throw ParseError(line); }

int main() {
    for (int line : {12, 0}) {
        try {
            parse(line);
        } catch (const ParseError& e) {
            std::cout << "ParseError: " << e.what() << '\n';
        } catch (const std::exception& e) {
            std::cout << "other: " << e.what() << '\n';
        }
    }
}
```

**Answer:**
```
ParseError: parse error at line 12
other: bad line number
```
(no terminate: exit status 0)

**Explanation:**
- `throw ParseError(line);` first has to build the exception object. For `line == 0` its constructor calls `describe`, which throws `std::invalid_argument` before the `ParseError` exists.
- No exception is in flight yet (the throw never got past initializing its object), so this is not "an exception during an exception": the `invalid_argument` simply propagates and replaces the intended error. Only `std::exception` matches it.
- The danger is real in error paths: an exception class whose constructor formats a message, allocates (`bad_alloc`) or validates its input can turn a precise error into a vague one.
- Keep exception constructors simple: validate and format in the caller before the `throw`, or store raw data (the line number) and let the handler format it. Never validate by throwing inside an exception's constructor.
- **Key Concept:** The operand of `throw` is evaluated first; if building the exception object throws, that new exception is what the caller sees.

---

#### Q7
```cpp
// Q: Find the bug.
#include <iostream>
#include <stdexcept>
#include <string>

int parsePort(const std::string& text)
try {
    int v = std::stoi(text);
    if (v <= 0 || v > 65535) throw std::out_of_range("port");
    return v;
} catch (const std::exception& e) {
    std::cout << "bad port '" << text << "': " << e.what() << '\n';
}

int main() {
    std::cout << parsePort("8080") << '\n';
    std::cout << parsePort("http") << '\n';
}
```

**Answer:**
```
Undefined behaviour on the second call: the handler of the function-try-block flows off
the end of a function returning int. GCC 11 warns "control reaches end of non-void function".
With -fsanitize=undefined it reports: execution reached the end of a value-returning function
without returning a value. One possible output (GCC 11, -O0, no sanitizer):
8080
bad port 'http': stoi
0
```

**Explanation:**
- In a function-try-block of an ordinary function, the handler is part of the function body. Falling off its end is like a missing `return`.
- (Only for constructors and destructors does the handler rethrow automatically.)
- The parameter `text` is still in scope in the handler of an ordinary function, so printing it is fine.
- **Key Concept:** A non-void function-try-block handler must `return` or `throw`.

**Fixed Version:**
```cpp
#include <iostream>
#include <stdexcept>
#include <string>

int parsePort(const std::string& text)
try {
    int v = std::stoi(text);
    if (v <= 0 || v > 65535) throw std::out_of_range("port");
    return v;
} catch (const std::exception& e) {
    std::cout << "bad port '" << text << "': " << e.what() << '\n';
    return -1;
}

int main() {
    std::cout << parsePort("8080") << '\n';
    std::cout << parsePort("http") << '\n';   // message, then -1
}
```

---

#### Q8
```cpp
// Q: What does this print?
#include <iostream>
#include <stdexcept>

struct NetworkError : std::runtime_error {
    using std::runtime_error::runtime_error;
};
struct Timeout : NetworkError {
    using NetworkError::NetworkError;
};

void fetch() { throw Timeout("no reply in 2s"); }

int main() {
    try {
        fetch();
    } catch (const std::runtime_error& e) {
        std::cout << "runtime: " << e.what() << '\n';
    } catch (const NetworkError& e) {
        std::cout << "network: " << e.what() << '\n';
    } catch (const Timeout& e) {
        std::cout << "timeout: " << e.what() << '\n';
    }
}
```

**Answer:**
```
runtime: no reply in 2s
(GCC also warns twice: exception of type 'NetworkError' / 'Timeout' will be caught by earlier handler)
```

**Explanation:**
- Handlers are tried in order and the first match wins. `Timeout` is-a `runtime_error`, so the first handler takes it.
- The more specific handlers are unreachable; there is no "best match" selection.
- **Key Concept:** Order handlers from most derived to most general.

**Fixed Version:**
```cpp
#include <iostream>
#include <stdexcept>

struct NetworkError : std::runtime_error {
    using std::runtime_error::runtime_error;
};
struct Timeout : NetworkError {
    using NetworkError::NetworkError;
};

void fetch() { throw Timeout("no reply in 2s"); }

int main() {
    try {
        fetch();
    } catch (const Timeout& e) {
        std::cout << "timeout: " << e.what() << '\n';   // printed
    } catch (const NetworkError& e) {
        std::cout << "network: " << e.what() << '\n';
    } catch (const std::runtime_error& e) {
        std::cout << "runtime: " << e.what() << '\n';
    }
}
```

---

#### Q9
```cpp
// Q: Find the bug. What happens when this runs?
#include <iostream>
#include <stdexcept>

void reportError() {
    try {
        throw;                           // rethrow "the current exception"
    } catch (const std::invalid_argument& e) {
        std::cout << "input error: " << e.what() << '\n';
    } catch (...) {
        std::cout << "other error\n";
    }
}

bool validate(int qty) {
    if (qty <= 0) {
        reportError();                   // called outside any handler
        return false;
    }
    return true;
}

int main() {
    std::cout << validate(5) << std::endl;
    std::cout << validate(0) << std::endl;
}
```

**Answer:**
```
1
terminate called without an active exception
(aborted, exit status 134)
```

**Explanation:**
- The "exception dispatcher" idiom (`try { throw; } catch ...`) only works when called from inside a `catch` block.
- `validate(0)` calls it with no exception being handled. `throw;` then calls `std::terminate`; `catch (...)` cannot help because nothing was thrown.
- **Key Concept:** `throw;` needs a currently handled exception; pass a `std::exception_ptr` explicitly to make the dependency visible.

**Fixed Version:**
```cpp
#include <exception>
#include <iostream>
#include <stdexcept>

void reportError(std::exception_ptr p) {
    try {
        std::rethrow_exception(p);
    } catch (const std::invalid_argument& e) {
        std::cout << "input error: " << e.what() << '\n';
    } catch (...) {
        std::cout << "other error\n";
    }
}

bool validate(int qty) {
    try {
        if (qty <= 0) throw std::invalid_argument("qty must be positive");
        return true;
    } catch (...) {
        reportError(std::current_exception());
        return false;
    }
}

int main() {
    std::cout << validate(5) << '\n';   // 1
    std::cout << validate(0) << '\n';   // input error: qty must be positive, then 0
}
```

---

#### Q10
```cpp
// Q: What does this print?
#include <iostream>
#include <stdexcept>

template <class F>
void runGuarded(F f) noexcept(noexcept(f())) {
    f();
}

int main() {
    auto risky = [] { throw std::runtime_error("risky failed"); };
    auto quiet = []() noexcept {};
    std::cout << noexcept(runGuarded(risky)) << noexcept(runGuarded(quiet)) << '\n';
    try {
        runGuarded(risky);
    } catch (const std::exception& e) {
        std::cout << "caught: " << e.what() << '\n';
    }
}
```

**Answer:**
```
01
caught: risky failed
```

**Explanation:**
- `noexcept(noexcept(f()))` makes `runGuarded` exactly as `noexcept` as the callable it runs.
- `risky` is not declared `noexcept`, so `runGuarded<decltype(risky)>` is `noexcept(false)` and the exception reaches `main`'s handler.
- If the wrapper were unconditionally `noexcept`, the same call would terminate.
- **Key Concept:** Generic wrappers should propagate `noexcept` with a conditional specifier instead of guessing.

---

#### Q11
```cpp
// Q: What does this print?
#include <exception>
#include <iostream>

struct ConfigError : private std::exception {      // note: private
    const char* what() const noexcept override { return "config"; }
};

int main() {
    try {
        throw ConfigError{};
    } catch (const std::exception& e) {
        std::cout << "std::exception: " << e.what() << '\n';
    } catch (...) {
        std::cout << "unknown exception\n";
    }
}
```

**Answer:**
```
unknown exception
```

**Explanation:**
- A handler for a base class matches only if the base is **public** and unambiguous. Private inheritance hides the `std::exception` base from the handler.
- `struct` defaults to public inheritance; the explicit `private` here is the bug. The same happens with `class ConfigError : std::exception` (class defaults to private).
- A type inheriting `std::exception` twice without virtual inheritance is also not caught (ambiguous base).
- **Key Concept:** Derive custom exceptions publicly from one `std::exception` base.

---
