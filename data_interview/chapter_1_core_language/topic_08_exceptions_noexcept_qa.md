## TOPIC: Exceptions and noexcept

### INTERVIEW_QA: Interview Questions with Detailed Answers

#### Q1: Walk through what happens at runtime when an exception is thrown.
**Difficulty:** #beginner
**Category:** #exceptions #runtime
**Concepts:** #exception_object #stack_unwinding #handler_search

**Answer:**
The runtime creates an exception object (copy-initialized from the thrown expression, in runtime-managed storage), searches the call stack for a matching `catch` handler, then unwinds to it, destroying all automatic objects in between in reverse order. If no handler is found, or a `noexcept` boundary is hit, `std::terminate` is called.

**Explanation:**
- GCC and Clang use the Itanium ABI two-phase model:
  - Phase 1 walks the stack with unwind tables to **find** a handler, destroying nothing.
  - Phase 2 walks again, running destructors (landing pads), until the handler.
- Because of phase 1, GCC terminates **without** running destructors when no handler exists. The standard calls this implementation-defined.
- The exception object lives until the last handler exits without rethrowing (or until the last `exception_ptr` to it is released).
- ❌ Common wrong answer: "The exception is a local variable of the throwing function that gets copied up the stack." It lives in separate runtime storage, which is why it survives unwinding.
- ✅ What a strong answer adds: "zero-cost" refers to the no-throw path; the throw path walks tables and is slow (about a microsecond per throw on a typical machine, more with deep stacks).

**Key takeaway:** Throw = create object, find handler, unwind, run handler; no handler means terminate, possibly without cleanup.

---

#### Q2: Why should you catch exceptions by `const` reference?
**Difficulty:** #beginner
**Category:** #exceptions #best_practices
**Concepts:** #slicing #catch_by_reference #what

**Answer:**
Catching by value copies the exception object into the handler's parameter type, which slices derived exceptions and loses their `what()` override and data; the copy itself may also throw. Catching by reference binds to the original object, keeps the dynamic type, and costs nothing.

**Explanation:**
- `catch (std::exception e)` on a `std::runtime_error("disk full")` gives a plain `std::exception` whose `what()` is implementation-defined ("std::exception" on libstdc++).
- GCC with `-Wall` warns: "catching polymorphic type 'class std::exception' by value [-Wcatch-value=]".
- `const` documents that the handler does not modify it; use non-const `&` only if you add information before `throw;`.
- Never catch by pointer from `throw new X`: ownership is unclear and leaks are likely.
- ❌ Common wrong answer: "By value is safer because the original is destroyed during unwinding." The exception object is not on the unwound stack.
- ✅ What a strong answer adds: throw by value (`throw ParseError(...)`), catch by `const&`, rethrow with `throw;`.

**Key takeaway:** Throw by value, catch by const reference.

---

#### Q3: What is the difference between `throw;` and `throw e;` inside a catch block?
**Difficulty:** #intermediate
**Category:** #exceptions
**Concepts:** #rethrow #slicing #exception_object

**Answer:**
`throw;` rethrows the current exception object itself, with its full dynamic type. `throw e;` creates a new exception object by copying `e` as its static type, so a derived exception caught as `const std::exception& e` is rethrown as a sliced `std::exception`.

**Explanation:**
```cpp
#include <iostream>
#include <stdexcept>

int main() {
    for (bool plain : {true, false}) {
        try {
            try {
                throw std::out_of_range("row 7");
            } catch (const std::exception& e) {
                if (plain) throw;
                throw e;
            }
        } catch (const std::out_of_range& e) {
            std::cout << "out_of_range: " << e.what() << '\n';
        } catch (const std::exception& e) {
            std::cout << "exception: " << e.what() << '\n';
        }
    }
}
```
- Output (libstdc++): `out_of_range: row 7` then `exception: std::exception`.
- `throw;` also works in a function called from the handler (the "exception dispatcher" idiom); outside any handler it calls `std::terminate`.
- ❌ Common wrong answer: "They are equivalent, `throw e` is just more explicit."
- ✅ What a strong answer adds: when you need to add context while keeping the original, use `std::throw_with_nested` rather than `throw e;` or a new exception that discards the cause.

**Key takeaway:** Rethrow with `throw;`; `throw e;` copies and slices.

---

#### Q4: Will `catch (long)` catch `throw 1;`? How are handlers matched?
**Difficulty:** #intermediate
**Category:** #exceptions #language_rules
**Concepts:** #handler_matching #conversions #handler_order

**Answer:**
No. Handler matching allows only: the same type (ignoring cv), an unambiguous public base class, and pointer conversions (standard pointer, qualification, function pointer, `nullptr` to pointer). There are no integral promotions, arithmetic or user-defined conversions, so `throw 1` (an `int`) skips `catch (long)`.

**Explanation:**
- `throw "timeout";` throws `const char*`; `catch (const std::string&)` does not match.
- Handlers are checked in source order; the first match wins, not the best match. Put derived classes before bases.
- A class that inherits `std::exception` privately, or ambiguously (twice via a non-virtual diamond), is not caught by `catch (const std::exception&)`.
- `catch (...)` matches anything and must be last.
- ❌ Common wrong answer: "The best matching handler is chosen, like overload resolution."
- ✅ What a strong answer adds: GCC warns when a handler is unreachable: "exception of type 'X' will be caught by earlier handler".

**Key takeaway:** First match in order, and only derived-to-base or pointer conversions count.

---

#### Q5: Is `noexcept` an optimization hint or a contract? What does the compiler check?
**Difficulty:** #intermediate
**Category:** #noexcept
**Concepts:** #noexcept_contract #terminate #compile_time_checks

**Answer:**
It is a contract enforced at runtime: if an exception tries to leave a `noexcept` function, `std::terminate` is called. The compiler does not verify the body; it may call throwing functions. Optimization (smaller unwind code) and library decisions (like `std::vector` choosing move over copy) are consequences of the contract.

**Explanation:**
- GCC warns only for a direct `throw` in the body: "'throw' will always call 'terminate'" (`-Wterminate`).
- Whether the stack is unwound before terminating is implementation-defined; GCC 11 does not run the function's local destructors, Clang 14 does.
- A `try`/`catch` inside the `noexcept` function that handles the exception is fine; only escaping matters.
- Interplay with the caller: the caller's `catch (...)` never sees the exception (worked example: Memory & Ownership, topic 05, Q14).
- ❌ Common wrong answer: "If a noexcept function throws, it's undefined behaviour."
- ❌ Common wrong answer: "The compiler refuses to compile a noexcept function that calls a throwing one."
- ✅ What a strong answer adds: `noexcept` is "no-throw guarantee, enforced by crashing". It does not make a function's failure handling correct; it removes the option to report failure by exception.

**Key takeaway:** `noexcept` is a runtime-enforced promise; violating it terminates the program.

---

#### Q6: What is the difference between the `noexcept` specifier and the `noexcept` operator? How do you write a conditional `noexcept`?
**Difficulty:** #intermediate
**Category:** #noexcept #templates
**Concepts:** #noexcept_operator #conditional_noexcept #unevaluated_operand

**Answer:**
The specifier is part of a function declaration and states the promise. The operator `noexcept(expr)` is a compile-time boolean that tells whether `expr` is declared non-throwing; its operand is not evaluated. A conditional specifier combines them: `noexcept(noexcept(expr))` or `noexcept(trait_v<T>)`.

**Explanation:**
- `template <class T> void swapValues(T& a, T& b) noexcept(noexcept(std::swap(a, b)));`
- `template <class T> Box(Box&& o) noexcept(std::is_nothrow_move_constructible_v<T>);`
- The operator only reads declarations: an unmarked function returns `false` even with an empty body; lambdas are `false` unless declared `noexcept`.
- `noexcept(f)` (without the call) is always `true`; a frequent bug in hand-written conditions.
- Writing `noexcept(std::swap(a, b))` is an error: the specifier needs a constant boolean (GCC: "use of parameter outside function body").
- ❌ Common wrong answer: "`noexcept(f())` runs `f` to see if it throws."
- ✅ What a strong answer adds: use `std::declval<T&>()` in conditions that need objects, e.g. `noexcept(noexcept(std::declval<T&>() = std::declval<T&&>()))`, or just the `is_nothrow_*` traits.

**Key takeaway:** Specifier = promise; operator = compile-time query; conditional `noexcept` propagates the promise through templates.

---

#### Q7: Which functions are implicitly `noexcept`?
**Difficulty:** #intermediate
**Category:** #noexcept #special_members
**Concepts:** #implicit_noexcept #destructors #defaulted_members

**Answer:**
Destructors (unless a base or member destructor is `noexcept(false)`), `operator delete`, and defaulted special member functions whose underlying operations are all `noexcept`. Everything else, including constructors you write and lambdas, is potentially throwing unless declared `noexcept`.

**Explanation:**
- `struct Report { std::string title; Flusher f; };` where `~Flusher() noexcept(false)`: `std::is_nothrow_destructible_v<Report>` is `false`.
- A defaulted move constructor of a class with `std::string` members is `noexcept`; its defaulted copy constructor is not (string copies allocate).
- A hand-written move constructor without `noexcept` is potentially throwing, so `std::vector` copies instead of moving on reallocation (see Memory & Ownership, topic 03).
- Explicitly writing `= default` keeps the deduced specification; you can also write `Widget(Widget&&) noexcept = default;` to assert it.
- ❌ Common wrong answer: "Move constructors are always noexcept." Only defaulted ones whose members move without throwing, or ones you mark.
- ✅ What a strong answer adds: check with `static_assert(std::is_nothrow_move_constructible_v<Widget>);` next to the class.

**Key takeaway:** Destructors and suitable defaulted members are implicitly `noexcept`; hand-written moves are not.

---

#### Q8: When should you mark a function `noexcept`, and when not?
**Difficulty:** #advanced
**Category:** #noexcept #api_design
**Concepts:** #wide_contract #narrow_contract #move_operations

**Answer:**
Mark functions that truly cannot fail and whose non-throwing nature others rely on: move constructors and move assignment, `swap`, destructors (already implicit), hash functions, and simple accessors. Do not mark functions that can fail or might need to report failure later, and be careful with functions that have preconditions, because `noexcept` forbids throwing from a defensive check.

**Explanation:**
- Benefits: containers pick moves (`move_if_noexcept`), strong guarantees built from `noexcept` swaps, slightly smaller code.
- Costs:
  - Removing `noexcept` later is a breaking change: callers may have relied on it (`static_assert`, overload choices, type of function pointers).
  - A violated `noexcept` crashes instead of letting a top-level handler recover.
- The standard library follows a rule (sometimes called the Lakos rule): functions with narrow contracts (preconditions) are generally not `noexcept`, so a checked build can throw on violation in tests.
- In latency-sensitive codebases that never throw on the hot path, teams still mark moves/swaps `noexcept` and rarely bother with the rest.
- ❌ Common wrong answer: "Mark everything noexcept for speed."
- ✅ What a strong answer adds: a `noexcept` function calling a throwing function is not a compile error; review those call sites or wrap them in `try/catch` that converts to an error code.

**Key takeaway:** `noexcept` where failure is impossible and someone benefits; never as a blanket performance switch.

---

#### Q9: What changed with `noexcept` in C++17's type system?
**Difficulty:** #advanced
**Category:** #noexcept #cpp17
**Concepts:** #function_types #function_pointers #name_mangling

**Answer:**
`noexcept` became part of the function type: `void()` and `void() noexcept` are different types. A pointer to a `noexcept` function converts implicitly to a pointer to a potentially-throwing one, but not the other way round, and templates deduce the `noexcept` as part of the type. Dynamic exception specifications (`throw(X)`) were removed.

**Explanation:**
- `void (*p)() noexcept = &mayThrow;` fails: "invalid conversion from 'void (*)()' to 'void (*)() noexcept'".
- `void (*q)() = &neverThrows;` is fine.
- You still cannot overload two functions that differ only in `noexcept`.
- Mangled names of functions taking function pointers changed; GCC warns in C++14 mode with `-Wall` ("mangled name ... will change in C++17").
- `throw(int)` is an error since C++17; `throw()` (meaning `noexcept`) was removed in C++20.
- ❌ Common wrong answer: "`noexcept` is just an attribute and does not affect types."
- ✅ What a strong answer adds: callback registries can require non-throwing callbacks at compile time with `void (*)(Event) noexcept` or `std::move_only_function<void(Event) noexcept>` (C++23).

**Key takeaway:** Since C++17 `noexcept` is in the type: safe direction (noexcept to throwing) converts, the other does not.

---

#### Q10: What is `std::exception_ptr`, and when do you need it?
**Difficulty:** #intermediate
**Category:** #exceptions #error_propagation
**Concepts:** #exception_ptr #current_exception #rethrow_exception

**Answer:**
`std::exception_ptr` is a shared-ownership handle to an exception object. You capture the current exception with `std::current_exception()` inside a handler, store or pass it anywhere (another thread, a later batch report), and throw it again with `std::rethrow_exception(p)`.

**Explanation:**
- Use cases:
  - Transporting errors across threads (`std::promise::set_exception`, thread pools, see Concurrency, topic 10).
  - Collecting errors from many tasks and reporting them later.
  - Crossing a boundary that cannot propagate exceptions (C callbacks): catch everything at the boundary, store the `exception_ptr`, rethrow on the C++ side.
- The exception object stays alive as long as any `exception_ptr` refers to it.
- `std::make_exception_ptr(e)` creates one without a `try` block.
- A default-constructed `exception_ptr` is null; `std::rethrow_exception` on a null pointer is undefined behaviour.
- ❌ Common wrong answer: "Store a `const std::exception&` from the catch block." It dangles after the handler ends.
- ✅ What a strong answer adds: `std::current_exception()` inside a terminate handler can recover the active exception for a crash report.

**Key takeaway:** `exception_ptr` lets an exception outlive its handler and travel between threads.

---

#### Q11: How do you add context to an exception without losing the original cause?
**Difficulty:** #intermediate
**Category:** #exceptions #error_reporting
**Concepts:** #nested_exception #throw_with_nested #rethrow_if_nested

**Answer:**
Inside the handler, call `std::throw_with_nested(HigherLevelError("context"))`. It throws an object that derives from your type and from `std::nested_exception`, which captured the current exception. At the top, walk the chain with `std::rethrow_if_nested`.

**Explanation:**
```cpp
#include <exception>
#include <iostream>
#include <stdexcept>
#include <string>

void connect() { throw std::runtime_error("port 8080 refused"); }

void startService() {
    try {
        connect();
    } catch (...) {
        std::throw_with_nested(std::runtime_error("service start failed"));
    }
}

void print(const std::exception& e, int level = 0) {
    std::cout << std::string(level, '-') << e.what() << '\n';
    try {
        std::rethrow_if_nested(e);
    } catch (const std::exception& inner) {
        print(inner, level + 1);
    }
}

int main() {
    try {
        startService();
    } catch (const std::exception& e) {
        print(e);
    }
}
```
- Output: `service start failed` then `-port 8080 refused`.
- The catching code can still `catch (const std::runtime_error&)` the outer exception normally.
- ❌ Common wrong answer: "Concatenate the strings into a new exception." That loses the original type, so callers cannot react to the root cause.
- ✅ What a strong answer adds: nesting is cheap only relative to the throw itself; do not use it on hot paths.

**Key takeaway:** `throw_with_nested` and `rethrow_if_nested` build an exception cause chain.

---

#### Q12: What were dynamic exception specifications (`throw()`, `throw(X)`), and why did `noexcept` replace them?
**Difficulty:** #intermediate
**Category:** #exceptions #language_history
**Concepts:** #dynamic_exception_specification #std_unexpected #noexcept #unwinding

**Answer:**
C++98 let a function list what it may throw: `void f() throw(A, B);`, with `throw()` meaning "nothing". The list was checked at run time: an exception outside it unwound the function's stack and then called `std::unexpected()`, which by default called `std::terminate`. They were deprecated in C++11, `throw(X)` was removed in C++17 (where `throw()` became a synonym for `noexcept`), and `throw()` itself was removed in C++20.

**Explanation:**
```cpp
struct Guard { ~Guard() { std::fprintf(stderr, "guard released\n"); } };

void load() throw(std::runtime_error) {   // C++14 only
    Guard g;
    throw std::logic_error("not allowed");  // not in the list
}
// main: std::set_unexpected(...) prints "unexpected handler" and aborts
```
- `-std=c++14` (GCC 11): warning "dynamic exception specifications are deprecated in C++11", then the run prints `guard released`, `unexpected handler`: the stack was unwound before the handler ran.
- `-std=c++17`: "error: ISO C++17 does not allow dynamic exception specifications".
- The same body with `throw()`: in C++14 GCC 11 prints `guard released`, then terminates; in C++17 and C++20 it terminates without running `~Guard`, exactly like `noexcept` (see Edge Case 6). GCC 11 and GCC 14 still accept `throw()` in `-std=c++20` and `-std=c++23`, even with `-pedantic`; strictly it is gone, so write `noexcept`.
- Why they failed: the list was not checked at compile time, templates could not state "throws whatever `T` throws", every call needed unwind-and-check code, and the only reaction to a violation was to end the program anyway.
- `noexcept` keeps the one useful bit (throws / does not throw), can be conditional (`noexcept(expr)`), can be queried with the `noexcept` operator, and drops the requirement to unwind before `std::terminate`.
- ❌ Common wrong answer: "`throw()` and `noexcept` were always the same." Before C++17 `throw()` required unwinding and went through `std::unexpected`; `noexcept` does not.
- ✅ What a strong answer adds: `std::unexpected`/`set_unexpected` were removed in C++17 too; the name `std::unexpected` now means the error wrapper of `std::expected` (C++23), an unrelated class template.

**Key takeaway:** Exception lists were run-time checked, slow and useless to generic code; `noexcept` kept only the yes/no promise.

---

#### Q13: List the ways a C++ program can end up in `std::terminate`. Can you customize what happens?
**Difficulty:** #advanced
**Category:** #exceptions #runtime
**Concepts:** #terminate #set_terminate #unwinding

**Answer:**
An exception with no handler; an exception escaping a `noexcept` function; an exception thrown out of a destructor during unwinding; an exception escaping a `std::thread` function; `throw;` with no current exception; an exception from a non-local static object's constructor/destructor or an `atexit` handler; destroying a joinable `std::thread`. `std::set_terminate` installs a handler that may log and must then end the program.

**Explanation:**
- Default handler calls `std::abort()` (SIGABRT, exit status 134 in a shell). libstdc++'s default handler first prints "terminate called after throwing an instance of 'X'" and `what()`.
- Unwinding before terminate is implementation-defined; GCC does not unwind when no handler is found or at a `noexcept` boundary.
- A custom handler can call `std::current_exception()` to log the active exception, flush logs, write a core/minidump, then `std::abort()`.
- The handler must not return (returning is UB) and must not throw.
- ❌ Common wrong answer: "`std::terminate` runs all destructors and then exits normally like `exit(1)`."
- ✅ What a strong answer adds: terminate does not call `atexit` handlers or static destructors (it aborts); an orderly shutdown is impossible from there, so do only async-signal-tolerant work (write to an already-open fd).

**Key takeaway:** Many paths lead to `std::terminate`; customize it for diagnostics, never for recovery.

---

#### Q14: What does an exception cost when nothing is thrown, and when something is?
**Difficulty:** #intermediate
**Category:** #exceptions #performance
**Concepts:** #zero_cost_model #unwind_tables #throw_cost

**Answer:**
With table-based (Itanium "zero-cost") handling, a `try` block adds no instructions to the normal path; the cost is larger binaries (unwind tables and landing pads) and some constraints on optimization. A throw is expensive: allocating the exception object, a two-phase stack walk with table lookups, and destructor calls; around a microsecond or more per throw, several hundred times slower than returning an error code.

**Explanation:**
- Measured on GCC 11, `-O2`, x86-64 Linux, shallow stack: about 1 ns per failure with an error code, about 1000 ns per failure with a throw/catch (varies by machine and stack depth).
- Throw cost grows with the number of frames and destructors between throw and catch.
- Multi-threaded heavy throwing can also contend inside the unwinder on some platforms.
- Error codes are not free either: every caller pays a branch on the happy path, but it is a predictable one.
- ❌ Common wrong answer: "Exceptions slow down every function that has a try block."
- ✅ What a strong answer adds: exceptions are fine for rare failures; for failures that happen per message or per request, use `std::expected` or codes.

**Key takeaway:** Free when not thrown (except binary size), expensive when thrown.

---

#### Q15: In a latency-sensitive service, how do you choose between exceptions, error codes and `std::expected`?
**Difficulty:** #advanced
**Category:** #exceptions #design #performance
**Concepts:** #error_handling_strategy #expected #fno_exceptions

**Answer:**
Use exceptions for rare, non-local failures, especially at startup and in constructors (missing config, failed allocation, broken input files). Use `std::expected` (C++23) or error codes for failures that are frequent or handled by the immediate caller on the hot path (validation, parsing each message). Use assertions or `std::terminate` for programming bugs.

**Explanation:**
| Concern | Exceptions | `std::expected` / codes |
|---|---|---|
| Happy-path cost | None | A branch per call |
| Failure cost | Microseconds | Nanoseconds |
| Can be ignored silently | No (propagates) | Yes, unless `[[nodiscard]]` |
| Works across constructors | Yes | Needs factory functions |
| Works with `-fno-exceptions` | No | Yes |
- Common pattern: exceptions allowed during initialization; the hot loop catches nothing and calls only `noexcept` or `expected`-returning functions; a top-level `catch` logs and restarts the component.
- Validate inputs at the boundary once so inner layers can assume valid data.
- ❌ Common wrong answer: "Never use exceptions in high-performance code." The happy path is free; the issue is throwing frequently.
- ✅ What a strong answer adds: whichever you choose, be consistent per layer and convert at boundaries (`expected` to exception at the API edge or the reverse); `std::expected` itself is covered in STL & Templates, topic 03.

**Key takeaway:** Exceptions for rare and far-away failures; values (`expected`, codes) for frequent and local ones.

---

#### Q16: What does `catch (...)` catch, and why is an empty `catch (...) {}` dangerous?
**Difficulty:** #advanced
**Category:** #exceptions #error_handling
**Concepts:** #catch_all #forced_unwind #thread_cancellation #rethrow

**Answer:**
It catches every C++ exception, whatever its type: `std::exception` hierarchies, `throw 42;`, `throw "text";`, foreign library types. On Linux with glibc it also catches the internal `abi::__forced_unwind` used by thread cancellation, which must be rethrown. It does not catch crashes, signals, UB or a call to `std::terminate`. The handler cannot name the object, so it can only rethrow (`throw;`), capture (`std::current_exception()`) or give up the error.

**Explanation:**
```cpp
void* worker(void*) {
    try { for (;;) sleep(1); }                              // cancellation point
    catch (...) { std::fprintf(stderr, "swallowed\n"); }    // no rethrow
    return nullptr;
}
// main: pthread_create(&t, ...); sleep(1); pthread_cancel(t); pthread_join(t, ...);
```
- Output (GCC 11, glibc, x86-64 Linux): `swallowed`, then `FATAL: exception not rethrown` and abort (exit status 134).
- `pthread_cancel` unwinds the thread with a special exception so that destructors run; a handler that does not rethrow it makes glibc abort the whole process.
- Safe shape: `catch (abi::__forced_unwind&) { throw; }` before `catch (...)`, or `catch (...) { log(); throw; }`.
- Legitimate uses of a catch-all: boundaries where nothing may escape (thread entry functions, callbacks from C code, destructors, `main`), always logging, translating or storing via `std::current_exception()`.
- To find out what was caught, rethrow inside a nested `try` with typed handlers (the dispatcher idiom, Q3), or pass an `exception_ptr` (Q10).
- ❌ Common wrong answer: "`catch (...)` catches everything, including segfaults and divide-by-zero." Those are signals or UB, not C++ exceptions.
- ✅ What a strong answer adds: an exception escaping a `noexcept` function never reaches the caller's `catch (...)` (Q5); the program terminates first.

**Key takeaway:** `catch (...)` is for boundaries; log or translate, and rethrow anything you cannot fully handle.

---

#### Q17: Why should custom exceptions derive from `std::exception`, and how do you design a hierarchy?
**Difficulty:** #intermediate
**Category:** #exceptions #design
**Concepts:** #exception_hierarchy #what #noexcept_copy

**Answer:**
Deriving from `std::exception` (usually via `std::runtime_error` or `std::logic_error`) lets generic code catch everything with `catch (const std::exception&)` and print `what()`. Design a small hierarchy by how callers react (retryable vs fatal, bad input vs I/O), not by where the error was raised.

**Explanation:**
- Keep exception types cheap and safe to copy: copying may happen when throwing, and a copy constructor that throws while an exception is being thrown leads to `std::terminate`. The standard requires the copy operations of standard exception classes not to throw (libstdc++ achieves it for `std::runtime_error` with a reference-counted message buffer).
- `what()` is `noexcept` and returns `const char*`; do not build the string inside `what()`.
- Add structured data (error code, file, line, offending key) as members, not only in the message.
- Inherit publicly and non-ambiguously; with multiple exception bases use virtual inheritance from `std::exception`, or a handler for `std::exception` will not match.
- ❌ Common wrong answer: "One exception class per function." Callers cannot react to that granularity.
- ✅ What a strong answer adds: C++20 `std::source_location` can be captured in the constructor's default argument to record where it was thrown.

**Key takeaway:** Derive publicly from standard exceptions, keep them nothrow-copyable, and organize by how callers handle them.

---
