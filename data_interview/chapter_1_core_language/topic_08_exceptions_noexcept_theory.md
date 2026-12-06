## TOPIC: Exceptions and noexcept

### THEORY_SECTION: Core Concepts

#### 1. Mental model
- `throw expr;` does three things:
  - Creates an **exception object**, copy-initialized from `expr` (its static type, top-level cv removed), in storage managed by the runtime (not on the throwing function's stack).
  - Searches outward through the call stack for a matching `catch` handler.
  - **Unwinds** the stack to that handler: destroys every automatic object between the throw point and the handler, in reverse order of construction (RAII cleanup; details in Memory & Ownership, topic 05).
- If no handler matches, `std::terminate` is called. If the exception leaves a `noexcept` function, `std::terminate` is called.
- Typical implementation (GCC and Clang, Itanium C++ ABI "zero-cost" model):
  - **Phase 1 (search)**: walk the stack using unwind tables, without destroying anything, to find a handler.
  - **Phase 2 (cleanup)**: walk again, running destructors, until the handler is reached.
  - Consequence: when phase 1 finds no handler (or hits a `noexcept` boundary), GCC calls `std::terminate` **without running any destructors** (Clang 14 differs at a `noexcept` boundary: it runs the destructors inside the `noexcept` function first). The standard allows both: whether the stack is unwound before `std::terminate` is implementation-defined.
- Exception objects are usually of class types derived from `std::exception`, but any complete, copy-constructible type can be thrown (the standard requires a usable copy constructor even when the copy is elided; GCC 11 and Clang 14 do not diagnose a move-only type): `throw 42;`, `throw "text";` (a `const char*`).
- Version map:

| Feature | Since |
|---|---|
| `std::exception_ptr`, `current_exception`, `rethrow_exception`, `nested_exception`, `throw_with_nested` | C++11 |
| `noexcept` specifier and operator; dynamic exception specs (`throw(int)`) deprecated | C++11 |
| `std::uncaught_exceptions()` (plural, a count) | C++17 |
| `noexcept` part of the function type; dynamic exception specs removed (except `throw()`) | C++17 |
| `throw()` removed; `std::uncaught_exception()` (singular) removed | C++20 |
| `std::expected` as an alternative error channel | C++23 |

#### 2. How a handler matches
- A `catch (T)` / `catch (T&)` / `catch (const T&)` handler matches an exception object of type `E` if:
  - `T` and `E` are the same type (ignoring top-level cv), or
  - `T` is an **unambiguous public base** class of `E`, or
  - Both are pointers and `E` converts to `T` by a standard pointer conversion, qualification conversion or function pointer conversion (C++17), or `T` is a pointer and `E` is `std::nullptr_t`.
- **No other conversions**: no integral promotion, no arithmetic conversion, no user-defined conversion.
  - `throw 1;` is not caught by `catch (long)`.
  - `throw "disk full";` throws a `const char*` and is not caught by `catch (const std::string&)`.
- Handlers are tried **in order**, first match wins. A base-class handler before a derived-class handler makes the latter unreachable (GCC warns: "exception of type 'X' will be caught by earlier handler").
- `catch (...)` matches everything and must be last.
- Private or ambiguous bases do not match: a type inheriting `std::exception` twice (diamond without virtual inheritance) is not caught by `catch (const std::exception&)`.

#### 3. Catching and rethrowing correctly
- **Throw by value, catch by `const&`** (or `&` if you must modify):
  - Catch by value copies the exception object and **slices** derived types: `catch (std::exception e)` loses the derived `what()`. GCC's `-Wcatch-value` (on with `-Wall`) warns: "catching polymorphic type 'class std::exception' by value".
  - Catch by pointer means someone must `delete` it; never `throw new X`.
- **Rethrow**:
  - `throw;` rethrows the **current exception object** unchanged (same dynamic type, same object).
  - `throw e;` throws a **new copy** of `e`'s static type: inside `catch (const std::exception& e)` it slices a `std::runtime_error` into a plain `std::exception`.
  - `throw;` works in any function called (directly or indirectly) from a handler while the exception is being handled; with no exception being handled it calls `std::terminate`.
- `catch (...)` is legitimate for: logging plus `throw;`, translating exceptions at module boundaries (C APIs, callbacks from C, thread entry points), and converting to `std::exception_ptr`.
- Swallowing in `catch (...) {}` without rethrow hides bugs and also swallows things like thread-cancellation exceptions on some platforms (glibc's `abi::__forced_unwind`, which must be rethrown).

#### 4. Exception object lifetime, exception_ptr and nested exceptions
- The exception object lives until the **last handler** for it exits other than by `throw;`, or until the last `std::exception_ptr` referring to it is destroyed, whichever is later.
- Keeping a reference or a `what()` pointer after the `catch` block ends is dangling (unless an `exception_ptr` keeps the object alive).
- `std::exception_ptr` (C++11): a shared-ownership handle to an exception object.
  - `std::current_exception()` inside a handler captures the current exception (may copy it; libstdc++ shares it).
  - `std::rethrow_exception(p)` throws it again, anywhere, even on another thread.
  - `std::make_exception_ptr(e)` creates one without throwing (implementation may throw internally).
  - It is how `std::promise`/`std::future` transport exceptions across threads (see Concurrency, topic 10).
- Nested exceptions: keep the low-level cause while adding context.
  - `std::throw_with_nested(HighLevelError("loading config"))` inside a handler throws an object deriving from both `HighLevelError` and `std::nested_exception`, which stores `current_exception()`.
  - `std::rethrow_if_nested(e)` rethrows the stored inner exception if `e` has one; a recursive printer walks the chain.

#### 5. Function-try-blocks
- Syntax: `int parse(int v) try { ... } catch (...) { return -1; }`: the `try` wraps the whole body (and, for a constructor, its member initializer list).
- **Ordinary functions**: the handler can return a value; flowing off the end of a non-void function's handler is UB (like any missing return; practice Q7).
- **Constructors and destructors**: the handler cannot swallow the exception (it is rethrown at the end), and members are already destroyed inside it. Use, rules and examples: Memory & Ownership, topic 05.
- A function-try-block on `main` does not catch exceptions from constructors of namespace-scope static objects or from destructors of static objects.

#### 6. noexcept: specifier and operator
- **Specifier** `noexcept` / `noexcept(true)` / `noexcept(false)` on a function: a promise that no exception escapes.
  - If one does, `std::terminate` is called. It is **not** UB and the caller's `catch` never sees it.
  - The compiler does not check the body: a `noexcept` function may call throwing functions; the check happens at runtime. GCC warns only for a direct `throw` in the body ("'throw' will always call 'terminate'" under `-Wterminate`, on by default).
- **Operator** `noexcept(expr)`: a compile-time `bool`, `true` if `expr` cannot throw according to the declarations involved.
  - The operand is **unevaluated** (like `sizeof`): no call happens.
  - It reports the declared specification, not reality: a function without `noexcept` gives `false` even if its body never throws.
  - Lambdas are **not** implicitly `noexcept`: `noexcept([]{}())` is `false` unless the lambda is declared `noexcept`.
- **Conditional noexcept**: `noexcept(condition)` with a constant boolean, often from traits or from the operator:
```cpp
template <class T>
void relocate(T& dst, T& src) noexcept(std::is_nothrow_move_assignable_v<T>);

template <class T>
void swapValues(T& a, T& b) noexcept(noexcept(std::swap(a, b)));  // operator in specifier
```
- `noexcept(noexcept(expr))` is not a typo: the outer is the specifier, the inner is the operator.
- What `noexcept` buys:
  - **Library decisions**: `std::vector` reallocation uses `std::move_if_noexcept`, so a throwing move constructor means copies (see Memory & Ownership, topic 03).
  - **Code generation**: callers need no unwind path for that call, which can reduce code size; the runtime speed gain is usually small.
  - **Documentation**: a contract other code can query with the operator and traits.

#### 7. noexcept in the type system (C++17)
- Since C++17 `void()` and `void() noexcept` are **different function types**:
  - A pointer to a `noexcept` function converts to a pointer to a potentially-throwing function, not the reverse: `void (*p)() noexcept = &mayThrow;` is an error.
  - The same applies to member function pointers. `std::function` has no `noexcept` signature form; `std::move_only_function<void() noexcept>` (C++23) accepts only non-throwing targets.
  - Overloading on `noexcept` alone is still not allowed.
- Template deduction can see the difference: `template <class F> void reg(F*)` deduces `F = void() noexcept` for a `noexcept` function.
- Name mangling changed, so C++14 and C++17 code may disagree on symbols for function-pointer parameters; GCC warns in C++14 mode ("mangled name for ... will change in C++17", `-Wnoexcept-type`, enabled by `-Wall`).
- Dynamic exception specifications:
  - `void f() throw(std::bad_alloc);` is an error since C++17.
  - `void f() throw();` meant `noexcept(true)` in C++17 and was removed in C++20.

#### 8. What is implicitly noexcept
| Function | Implicit specification |
|---|---|
| Destructor (user-declared or implicit) | `noexcept(true)` unless a base or member destructor is `noexcept(false)` |
| Defaulted special members (default ctor, copy, move, assignment) | `noexcept` exactly when every operation they call is `noexcept` |
| `operator delete`, `operator delete[]` | `noexcept` |
| Lambda call operator | **Not** noexcept unless declared |
| Ordinary functions, constructors you write | Potentially throwing unless declared |
| `constexpr` functions | No special rule (pre-C++17 the operator could treat constant calls as non-throwing) |

- A destructor declared `noexcept(false)` propagates: the containing class's implicit destructor becomes `noexcept(false)` too (`std::is_nothrow_destructible_v` is `false`).
- A class whose member has a throwing copy constructor (for example `std::string`) gets a defaulted copy constructor that is not `noexcept`, while its defaulted move constructor is `noexcept` if the member moves are.
- Declaring `Widget(Widget&&) = default;` keeps the deduced specification; writing your own move constructor requires an explicit `noexcept`.

#### 9. The paths to std::terminate
| Cause | Notes |
|---|---|
| No matching handler anywhere | Unwinding before termination is implementation-defined (GCC: no destructors run) |
| Exception escapes a `noexcept` function | Implementation-defined whether the stack is unwound (GCC: not unwound) |
| Exception escapes a destructor during unwinding (destructor is `noexcept(false)`) | Two exceptions in flight; always terminate |
| Exception escapes a thread's entry function | `std::thread` calls `std::terminate` (see Concurrency, topic 10) |
| `throw;` with no exception being handled | Terminate |
| Exception escapes the constructor or destructor of a non-local static (or `thread_local`) object, or an `atexit` handler | Terminate |
| `std::rethrow_exception` with a null `exception_ptr` | Undefined behaviour (not a terminate guarantee) |

- `std::terminate()` calls the current terminate handler, which by default calls `std::abort()`. libstdc++'s default "verbose terminate handler" first prints "terminate called after throwing an instance of 'X'" and `what()`.
- `std::set_terminate(handler)` installs a custom handler (log, flush, write a crash dump); it must not return, it must end the program (`std::abort`, `_Exit`).
- `std::uncaught_exceptions()` (C++17) returns how many exceptions are currently in flight on this thread; a destructor compares it with the count at construction time to know whether it runs because of unwinding (the basis of `scope_fail`/`scope_success`, see Memory & Ownership, topic 05).

#### 10. Cost model and choosing an error mechanism
- **Happy path**: with table-based ("zero-cost") exception handling, a `try` block costs no extra instructions when nothing throws. The cost is in binary size (unwind tables, landing pads) and in some optimizations that must preserve unwind paths.
- **Throw path**: expensive: allocating the exception object, a two-phase table walk, running destructors. Typically on the order of a microsecond or more per throw (much more with deep stacks); orders of magnitude slower than returning an error code.
- Throwing also takes a global lock in some older runtimes during the unwind table lookup, so frequent throws across many threads can scale badly.
- Rules of thumb:

| Mechanism | Use for |
|---|---|
| Exceptions | Rare, unexpected failures far from where they can be handled (resource exhaustion, broken invariants of input, constructor failure) |
| Error codes / `bool` + out-param | C interop, hot paths where failure is frequent |
| `std::expected<T, E>` (C++23) / `std::optional` | Expected failures that the immediate caller handles (parsing, lookups) (see STL & Templates, topic 03) |
| `assert` / contract checks / `std::terminate` | Programming errors that must not be recovered from |

- Latency-sensitive code commonly keeps exceptions off the hot path: validate up front, use `expected` or codes per message, reserve exceptions for startup and configuration errors.
- `-fno-exceptions` (common in games, embedded, some low-latency code): `throw` and `try` become compile errors; standard library code that would throw calls `abort` (or, for out-of-line library code compiled with exceptions, still throws and terminates). Constructors can then only report failure through a factory or a `valid()` state (see Memory & Ownership, topic 05).

#### 11. Misconceptions to unlearn
- ❌ "An exception escaping a `noexcept` function is undefined behaviour." ✅ It calls `std::terminate`; well defined, just fatal.
- ❌ "Destructors always run when an exception is thrown." ✅ Only if a handler is found; with no handler or a `noexcept` boundary GCC terminates without unwinding.
- ❌ "`throw e;` rethrows the exception." ✅ It throws a copy of the static type (slicing); `throw;` rethrows the original.
- ❌ "`catch (long)` catches `throw 1`." ✅ No arithmetic conversions in handler matching.
- ❌ "`noexcept(f())` calls `f`." ✅ The operand is unevaluated; it only inspects declarations.
- ❌ "The compiler checks that a `noexcept` function cannot throw." ✅ It only warns about direct `throw` statements; the guarantee is enforced at runtime by terminate.
- ❌ "Lambdas are noexcept when the body cannot throw." ✅ Only if declared `noexcept`.
- ❌ "Marking everything `noexcept` makes code faster." ✅ Gains are small; a wrong `noexcept` turns a recoverable error into a crash. Use it for moves, swaps, destructors and functions that truly cannot fail.
- ❌ "Exceptions are slow even when nothing is thrown." ✅ Table-based implementations add no instructions to the happy path; costs are binary size and the throw itself.
- ❌ "A moved-from or copied `exception_ptr` loses the exception." ✅ It is shared ownership; the object lives while any `exception_ptr` refers to it.

### EDGE_CASES: Traps and Misconceptions

#### Edge Case 1: `throw e;` slices, `throw;` does not
```cpp
try {
    try {
        throw std::out_of_range("index 9");
    } catch (const std::exception& e) {
        throw e;          // throws a std::exception copy: dynamic type lost
    }
} catch (const std::out_of_range&) {
    // never reached
} catch (const std::exception& e) {
    // reached; e.what() is "std::exception" on libstdc++, the message is gone
}
```
- `throw e;` copy-initializes a new exception object from the **static** type of `e` (`std::exception`).
- `throw;` rethrows the same object; the outer `catch (const std::out_of_range&)` would match.

#### Edge Case 2: Catching by value
- `catch (std::exception e)` copies the exception into a `std::exception` and slices it; virtual `what()` then returns the base message.
- The copy can itself throw (a copy constructor that allocates), which terminates during handling.
- GCC 11 with `-Wall` warns: "catching polymorphic type 'class std::exception' by value [-Wcatch-value=]".
- Always `catch (const T&)`.

#### Edge Case 3: Base handler before derived handler
```cpp
try {
    parseConfig();
} catch (const std::exception& e) {        // catches everything derived too
    report(e);
} catch (const std::runtime_error& e) {    // unreachable
    retry();
}
```
- GCC warns (`-Wexceptions`, on by default): "exception of type 'std::runtime_error' will be caught by earlier handler", with a note pointing at the `std::exception` handler.
- Order handlers from most derived to most general, with `catch (...)` last.

#### Edge Case 4: No conversions in handler matching
- `throw 1;` does not match `catch (long)` or `catch (double)`; it propagates (and may terminate).
- `throw "disk full";` throws `const char*`; `catch (const std::string&)` does not match.
- `throw nullptr;` matches `catch (int*)` (null pointer conversion is allowed for pointer handlers).
- Throw class types derived from `std::exception` and the problem disappears.

#### Edge Case 5: The noexcept operator does not evaluate and does not look inside
- `noexcept(sendMessage())` does not call `sendMessage`; it returns `false` because `sendMessage` is not declared `noexcept`, even if its body is empty.
- `noexcept(f)` (no call) asks whether naming `f` can throw: always `true`. A common slip in conditional specifiers.
- `void swapAll(T& a, T& b) noexcept(std::swap(a, b));` does not compile (GCC 11: "use of parameter outside function body"): the specifier needs a constant boolean, so the call is treated as one; you meant `noexcept(noexcept(std::swap(a, b)))`.

#### Edge Case 6: Leaving a noexcept function skips cleanup on GCC
```cpp
struct Guard { ~Guard() { std::puts("guard released"); } };
void commit() noexcept {
    Guard g;
    // GCC warns: 'throw' will always call 'terminate'
    throw std::runtime_error("commit failed");
}
```
- Output on GCC 11: the libstdc++ terminate message, then abort; `"guard released"` is never printed.
- Clang 14 behaves differently: it runs `~Guard` (prints `"guard released"`) and then terminates. Both are conforming.
- The standard makes unwinding before `std::terminate` implementation-defined, so do not rely on destructors running (files not flushed, locks not released in shared memory).
- Same with an exception that has no handler at all: GCC does not unwind (see Memory & Ownership, topic 05 for the RAII consequences).
- The caller's view (its `catch (...)` never runs) is shown in Memory & Ownership, topic 05, Q14; this edge case is about what runs inside the function.

#### Edge Case 7: A reference to the exception after the handler
```cpp
const std::exception* last = nullptr;
try { throw std::runtime_error("timeout"); }
catch (const std::exception& e) { last = &e; }
std::cout << last->what();   // UB: exception object destroyed when the handler ended
```
- Keep `std::exception_ptr p = std::current_exception();` instead, or copy the message into a `std::string`.

#### Edge Case 8: `throw;` with nothing to rethrow
- A helper `void handleError() { try { throw; } catch (const NetError&) {...} }` (the "exception dispatcher" idiom) works only when called from inside a `catch` block.
- Called outside a handler, `throw;` calls `std::terminate`.
- Make it explicit by passing an `exception_ptr`: `void handleError(std::exception_ptr p) { try { std::rethrow_exception(p); } ... }`.

#### Edge Case 9: A destructor that throws while another exception is in flight
- Two active exceptions at once cannot be handled: a destructor that throws during unwinding calls `std::terminate`, even when declared `noexcept(false)`.
- Full treatment (why destructors must not throw, `std::uncaught_exceptions()` guards): Memory & Ownership, topic 05.

### CODE_EXAMPLES: Practical Demonstrations

#### Example 1: Handler matching, ordering and rethrow
- Shows derived-to-base matching, the effect of `throw;` vs `throw e;`, and `catch (...)` with `throw;` for logging.
```cpp
#include <iostream>
#include <stdexcept>

void load(int mode) {
    if (mode == 0) throw std::out_of_range("slot 12");
    if (mode == 1) throw std::invalid_argument("bad header");
    throw 42;
}

void loadAndLog(int mode, bool sliceIt) {
    try {
        load(mode);
    } catch (const std::exception& e) {
        std::cout << "  log: " << e.what() << '\n';
        if (sliceIt) throw e;   // copy of static type std::exception
        throw;                  // original object
    } catch (...) {
        std::cout << "  log: non-standard exception\n";
        throw;
    }
}

int main() {
    for (int mode = 0; mode < 3; ++mode) {
        for (bool slice : {false, true}) {
            try {
                loadAndLog(mode, slice);
            } catch (const std::out_of_range& e) {
                std::cout << "out_of_range: " << e.what() << '\n';
            } catch (const std::logic_error& e) {
                std::cout << "logic_error: " << e.what() << '\n';
            } catch (const std::exception& e) {
                std::cout << "exception: " << e.what() << '\n';
            } catch (int code) {
                std::cout << "int: " << code << '\n';
            }
        }
    }
}
```
- Output (GCC 11, libstdc++):
```
  log: slot 12
out_of_range: slot 12
  log: slot 12
exception: std::exception
  log: bad header
logic_error: bad header
  log: bad header
exception: std::exception
  log: non-standard exception
int: 42
  log: non-standard exception
int: 42
```
- `invalid_argument` derives from `logic_error`, so the `logic_error` handler takes it.
- After `throw e;` the message is gone: `std::exception::what()` returns an implementation-defined string ("std::exception" on libstdc++).

#### Example 2: Transporting exceptions with exception_ptr and adding context with nesting
```cpp
#include <exception>
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

void readFile(const std::string& path) {
    throw std::runtime_error("cannot open " + path);
}

void loadConfig() {
    try {
        readFile("settings.ini");
    } catch (...) {
        std::throw_with_nested(std::runtime_error("loading config failed"));
    }
}

void printChain(const std::exception& e, int depth = 0) {
    std::cout << std::string(depth * 2, ' ') << e.what() << '\n';
    try {
        std::rethrow_if_nested(e);
    } catch (const std::exception& inner) {
        printChain(inner, depth + 1);
    }
}

int main() {
    std::vector<std::exception_ptr> errors;       // collected, handled later
    for (int i = 0; i < 2; ++i) {
        try {
            loadConfig();
        } catch (...) {
            errors.push_back(std::current_exception());
        }
    }
    std::cout << errors.size() << " errors\n";
    try {
        std::rethrow_exception(errors.front());
    } catch (const std::exception& e) {
        printChain(e);
    }
}
```
- Output:
```
2 errors
loading config failed
  cannot open settings.ini
```
- The exception objects stay alive inside the vector after their handlers ended, because `exception_ptr` shares ownership.
- `std::promise::set_exception` uses the same mechanism to carry an exception to another thread.

#### Example 3: The noexcept operator and conditional noexcept
```cpp
#include <iostream>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

void mayFail();                       // declared only: never called below
void safe() noexcept;

struct Fragile {
    Fragile() = default;
    Fragile(Fragile&&) {}             // user-written, not noexcept
    Fragile& operator=(Fragile&&) { return *this; }
};

template <class T>
void moveInto(T& dst, T& src) noexcept(std::is_nothrow_move_assignable_v<T>) {
    dst = std::move(src);
}

template <class T>
void swapPair(T& a, T& b) noexcept(noexcept(std::swap(a, b))) {
    std::swap(a, b);
}

int main() {
    std::cout << std::boolalpha;
    std::cout << "mayFail(): " << noexcept(mayFail()) << '\n';
    std::cout << "safe(): " << noexcept(safe()) << '\n';
    std::cout << "lambda: " << noexcept([] {}()) << '\n';
    std::cout << "int + int: " << noexcept(1 + 2) << '\n';
    std::cout << "new int: " << noexcept(new int) << '\n';

    std::string a, b;
    Fragile f1, f2;
    std::cout << "moveInto<string>: " << noexcept(moveInto(a, b)) << '\n';
    std::cout << "swapPair<Fragile>: " << noexcept(swapPair(f1, f2)) << '\n';
    std::cout << "vector move ctor: "
              << std::is_nothrow_move_constructible_v<std::vector<int>> << '\n';
}
```
- Output (GCC 11):
```
mayFail(): false
safe(): true
lambda: false
int + int: true
new int: false
moveInto<string>: true
swapPair<Fragile>: false
vector move ctor: true
```
- `mayFail` and `safe` are never defined: the operand is unevaluated, so nothing is odr-used and the program links.
- `std::string` move assignment is `noexcept` with the default allocator; `Fragile`'s hand-written move operations are not, so `std::swap` on it is not either.

#### Example 4: noexcept is part of the function type (C++17)
```cpp
#include <iostream>
#include <type_traits>

void notify() { std::cout << "notify\n"; }
void beep() noexcept { std::cout << "beep\n"; }

template <class F>
void info(F*) {
    std::cout << std::boolalpha
              << "deduced noexcept type: " << std::is_nothrow_invocable_v<F> << '\n';
}

int main() {
    void (*any)() = beep;                 // OK: noexcept -> potentially-throwing
    // void (*strict)() noexcept = notify;   // error: invalid conversion
    void (*strict)() noexcept = beep;
    any();
    strict();
    info(notify);
    info(beep);
    std::cout << std::is_same_v<decltype(notify), decltype(beep)> << '\n';
}
```
- Output:
```
beep
beep
deduced noexcept type: false
deduced noexcept type: true
false
```
- The commented line fails with GCC 11: "invalid conversion from 'void (*)()' to 'void (*)() noexcept'".
- In C++14 mode `is_same` would be `true`. (`-Wnoexcept-type`, enabled by `-Wall`, warns in C++14 mode only where a mangled name changes, for example a function with a `void (*)() noexcept` parameter; this program triggers no warning.)

#### Example 5: Implicit noexcept of destructors and defaulted members
```cpp
#include <iostream>
#include <string>
#include <type_traits>

struct Flusher {
    ~Flusher() noexcept(false) {}       // explicitly allowed to throw
};

struct Report {                         // all members implicit
    std::string title;
    Flusher f;
};

struct Record {
    std::string name;
    Record() = default;
    Record(const Record&) = default;
    Record(Record&&) = default;
};

struct Handwritten {
    std::string name;
    Handwritten(Handwritten&& o) : name(std::move(o.name)) {}   // forgot noexcept
};

int main() {
    std::cout << std::boolalpha
              << "Report dtor nothrow: " << std::is_nothrow_destructible_v<Report> << '\n'
              << "Record move nothrow: "
              << std::is_nothrow_move_constructible_v<Record> << '\n'
              << "Record copy nothrow: "
              << std::is_nothrow_copy_constructible_v<Record> << '\n'
              << "Handwritten move nothrow: "
              << std::is_nothrow_move_constructible_v<Handwritten> << '\n';
}
```
- Output:
```
Report dtor nothrow: false
Record move nothrow: true
Record copy nothrow: false
Handwritten move nothrow: false
```
- One `noexcept(false)` destructor member makes the enclosing class's implicit destructor `noexcept(false)`.
- `= default` deduces `noexcept` from the members; a hand-written move constructor is potentially throwing unless you write `noexcept`, which then makes `std::vector<Handwritten>` copy on reallocation where it could (see Memory & Ownership, topic 03).

#### Example 6: A terminate handler, and what does not run
```cpp
#include <cstdio>
#include <cstdlib>
#include <exception>
#include <stdexcept>

struct Session {
    ~Session() { std::puts("session closed"); }
};

[[noreturn]] void onTerminate() {
    std::puts("terminate handler: writing crash report");
    if (auto p = std::current_exception()) {
        try {
            std::rethrow_exception(p);
        } catch (const std::exception& e) {
            std::printf("reason: %s\n", e.what());
        } catch (...) {
        }
    }
    std::fflush(stdout);
    std::abort();
}

void flush() noexcept {
    Session s;
    throw std::runtime_error("flush failed");   // escapes a noexcept function
}

int main() {
    std::set_terminate(onTerminate);
    flush();
    std::puts("not reached");
}
```
- Output (GCC 11; then the process aborts with SIGABRT, exit status 134):
```
terminate handler: writing crash report
reason: flush failed
```
- `"session closed"` is not printed: GCC does not unwind the `noexcept` function before terminating (implementation-defined). Clang 14 prints `session closed` first, then the two handler lines.
- GCC also warns at compile time: "throw will always call 'terminate'" (`-Wterminate`).
- Inside a terminate handler reached because of an exception, `std::current_exception()` gives access to it: useful for crash reports.

#### Example 7: What a throw costs compared to an error code
- Rough microbenchmark; numbers vary by machine, compiler and stack depth.
```cpp
#include <chrono>
#include <cstdio>
#include <stdexcept>

__attribute__((noinline)) int parseCode(int v) { return v < 0 ? -1 : v; }

__attribute__((noinline)) int parseThrow(int v) {
    if (v < 0) throw std::invalid_argument("negative");
    return v;
}

int main() {
    using clk = std::chrono::steady_clock;
    constexpr int N = 200000;
    long sum = 0;

    auto t0 = clk::now();
    for (int i = 0; i < N; ++i) {
        int r = parseCode(-i - 1);
        if (r < 0) ++sum;
    }
    auto t1 = clk::now();
    for (int i = 0; i < N; ++i) {
        try {
            sum += parseThrow(-i - 1);
        } catch (const std::invalid_argument&) {
            ++sum;
        }
    }
    auto t2 = clk::now();

    auto ns = [](auto d) { return std::chrono::duration<double, std::nano>(d).count(); };
    std::printf("error code: %.1f ns per failure\n", ns(t1 - t0) / N);
    std::printf("exception:  %.1f ns per failure\n", ns(t2 - t1) / N);
    std::printf("sum = %ld\n", sum);
}
```
- One run (GCC 11, `-O2`, x86-64 Linux):
```
error code: 0.6 ns per failure
exception:  961.3 ns per failure
sum = 400000
```
- Exact values vary from run to run; the ratio of roughly three orders of magnitude is the point. The happy path (no throw) costs the same in both versions.

### QUICK_REFERENCE: Cheat Sheet

#### Throw and catch rules
| Rule | Detail |
|---|---|
| Throw | By value, a type derived from `std::exception` |
| Catch | By `const&`, most derived first, `catch (...)` last |
| Rethrow | `throw;` (same object), never `throw e;` (copy, slices) |
| Matching conversions | Derived-to-public-base, pointer and qualification conversions only |
| `throw 1` vs `catch (long)` | No match |
| `throw "x"` vs `catch (const std::string&)` | No match (it is `const char*`) |
| Keep an exception after the handler | `std::exception_ptr` via `std::current_exception()` |
| Add context | `std::throw_with_nested`, read with `std::rethrow_if_nested` |

#### noexcept at a glance
| Spelling | Meaning |
|---|---|
| `void f() noexcept;` | Promise: escape calls `std::terminate` |
| `noexcept(expr)` operator | Compile-time bool from declarations; operand not evaluated |
| `noexcept(noexcept(expr))` | Conditional specifier based on an expression |
| `noexcept(std::is_nothrow_move_constructible_v<T>)` | Conditional specifier based on a trait |
| `void (*)() noexcept` | Distinct type since C++17 |
| `throw(X)` | Removed in C++17; `throw()` removed in C++20 |

#### What terminates
| Situation | Destructors before terminate? |
|---|---|
| No handler | Implementation-defined (GCC: no) |
| Escape from `noexcept` | Implementation-defined (GCC: no; Clang 14: yes, inside the `noexcept` function) |
| Throw from a destructor during unwinding | Partially unwound already |
| `throw;` outside a handler | No exception, nothing unwound |
| Exception leaves a thread function | Implementation-defined |

#### Interview one-liners
| Question | Answer |
|---|---|
| Exception escapes `noexcept`? | `std::terminate`, not UB; unwinding is implementation-defined |
| `throw;` vs `throw e;`? | Rethrow original vs throw a sliced copy |
| Why catch by reference? | No slicing, no copy, `what()` stays virtual |
| What does `noexcept(expr)` do? | Compile-time check of declared specifications; does not evaluate |
| Are destructors noexcept? | Implicitly yes, unless a member or base destructor is `noexcept(false)` |
| Are lambdas noexcept? | No, unless declared |
| Is `noexcept` part of the type? | Yes since C++17 |
| Cost of exceptions? | Zero instructions on the happy path; microseconds per throw; bigger binaries |
| Move exception to another thread? | `std::exception_ptr` + `std::rethrow_exception` |
| Detect "running during unwinding"? | `std::uncaught_exceptions()` count comparison (C++17) |
| Why mark move constructors `noexcept`? | So `std::vector` moves instead of copying on reallocation |
