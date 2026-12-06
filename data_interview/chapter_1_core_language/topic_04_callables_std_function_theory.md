## TOPIC: std::function, Function Pointers and Invoke

### THEORY_SECTION: Core Concepts

#### 1. Mental model
- A **callable** is anything you can "call" with `std::invoke(f, args...)`. The standard's *Callable* family:

| Kind | Example | Has state | Type known at compile time |
|---|---|---|---|
| Function | `int parse(const char*)` | No | Yes (but decays to a pointer when passed) |
| Function pointer | `int (*fp)(const char*)` | No (just an address) | Pointer type only; target chosen at runtime |
| Pointer to member function | `&Logger::write` | No | Needs an object to call |
| Pointer to data member | `&Point::x` | No | "Calling" it reads the member |
| Functor (class with `operator()`) | `std::less<>{}` | Yes | Yes |
| Lambda (closure) | `[k](int x) { return x * k; }` | Yes | Yes (unique type) |
| `std::function<R(Args...)>` | Type-erased holder of any of the above | Yes | Only the signature |

- Two ways to accept "any callable":
  - **Template parameter** (`template <class F> void run(F f)`): the exact type is known, calls can be inlined, but each callable type creates a new instantiation and the type cannot be stored in a non-template member.
  - **Type erasure** (`std::function<void()>`): one concrete type for every callable with that signature; storable and assignable at runtime; costs an indirect call and possibly a heap allocation.
- Version map:

| Feature | Since |
|---|---|
| `std::function`, `std::bind`, `std::mem_fn`, `std::ref` | C++11 |
| `std::invoke`, `std::apply`, `std::is_invocable`, `std::invoke_result`, `std::not_fn`, `noexcept` in the function type | C++17 |
| `std::bind_front` | C++20 |
| `std::move_only_function`, `std::invoke_r`, `std::bind_back` | C++23 |
| `std::copyable_function`, `std::function_ref` | C++26 |

#### 2. Function pointers
- Syntax: `R (*name)(Params)`. The parentheses matter: `int* f(int)` declares a function returning `int*`.
- Prefer an alias: `using Handler = void (*)(int code);` then `Handler h = &onError;` (the `&` is optional: functions decay to pointers).
- Array of function pointers as a dispatch table: `Handler table[] = {onOpen, onClose};`.
- Taking the address of an **overloaded** function needs a target type: `void (*p)(int) = &log;` or `static_cast<void (*)(int)>(&log)`. Passing an overload set to a template parameter cannot deduce `F` (see Edge Case 5).
- Since C++17, `noexcept` is part of the function type:
  - `void (*p)() noexcept = &mayThrow;` does not compile.
  - `void (*q)() = &neverThrows;` is fine (a `noexcept` function converts to the non-`noexcept` pointer).
- Calls through a pointer are **indirect**: the compiler can inline only if it can prove the target (constant propagation, devirtualization-like reasoning).
- A captureless lambda converts to a function pointer; a capturing one does not (see topic 03).

#### 3. Pointers to members
- **Pointer to data member**: `int Point::* pm = &Point::x;` then `p.*pm` or `ptr->*pm`.
- **Pointer to member function**: `void (Logger::*pmf)(const std::string&) = &Logger::write;` then `(log.*pmf)("msg")` or `(ptr->*pmf)("msg")`.
  - The parentheses around `log.*pmf` are required: `log.*pmf("msg")` parses as `log.*(pmf("msg"))`.
  - `const` member functions need `const` in the type: `int (Shape::*)() const`.
- A pointer to a **virtual** member function still dispatches virtually: `(base.*pmf)()` calls the override of the dynamic type.
- Size and representation are implementation-specific:
  - GCC 11, x86-64 (Itanium ABI): pointer to data member is 8 bytes (an offset), pointer to member function is 16 bytes (function address or vtable offset, plus `this` adjustment).
  - MSVC sizes typically vary with the class's inheritance model (single, multiple, virtual).
- `std::mem_fn(&Logger::write)` wraps a member pointer into a callable taking the object as first argument (object, pointer or smart pointer).
- `std::invoke(&Logger::write, log, "msg")` and `std::invoke(&Point::x, p)` handle both kinds uniformly.

#### 4. std::invoke, std::apply and invocation traits
- `std::invoke(f, args...)` (C++17) calls anything callable:
  - Ordinary callables: `f(args...)`.
  - Member function pointer: `(obj.*pmf)(rest...)`, also for pointers, smart pointers and `std::reference_wrapper` objects.
  - Data member pointer: `obj.*pm`.
- Generic code should call through `std::invoke` (or `std::invoke_r<R>` in C++23) so that member pointers work as callbacks.
- `std::apply(f, tuple)` unpacks a tuple (or `pair`, `array`) into arguments: `std::apply(f, std::tuple{1, 2.5})` calls `f(1, 2.5)`.
- Traits for constraints: `std::is_invocable_v<F, Args...>`, `std::is_invocable_r_v<R, F, Args...>`, `std::is_nothrow_invocable_v`, `std::invoke_result_t<F, Args...>`; concepts `std::invocable<F, Args...>`, `std::predicate<F, Args...>` (C++20).

#### 5. std::function: type erasure
- `std::function<R(Args...)>` stores **any copyable callable** whose call with `Args...` is convertible to `R`.
- Conceptual layout: storage for the target (small buffer or heap pointer) plus a pointer to type-specific "manager" and "invoker" functions that know how to call, copy, move and destroy the erased type. That is why a `void*` alone is not enough.
- Main operations:
  - **Call**: `f(args...)` is `const`, goes through an indirect call to the invoker.
  - **Empty state**: default-constructed or assigned `nullptr`; `if (f)` tests it; calling an empty one throws `std::bad_function_call` (not UB).
  - **Copy**: copies the target (deep copy of the callable, including its captured state). Copying a `std::function` holding a large closure can allocate again.
  - **Move**: transfers the target. The moved-from object is in a "valid but unspecified" state (the standard does not promise empty; libstdc++ leaves it empty). Do not rely on either.
  - **Inspection**: `f.target_type()` returns the `type_info` of the target; `f.target<T>()` returns `T*` if the stored type is exactly `T`, else `nullptr`.
  - **Comparison**: only with `nullptr`; two `std::function`s cannot be compared for equality (so "unsubscribe by comparing callbacks" does not work: use tokens/IDs).
- The target must be **CopyConstructible**: a lambda capturing `unique_ptr` is rejected with a hard compile error (libstdc++: "std::function target must be copy-constructible"), still true in C++20.
- `operator()` is `const`, but it calls the stored target as non-const: a `const std::function` holding a `mutable` lambda still changes the lambda's state. This is a known const-correctness hole, fixed in `move_only_function` / `copyable_function` by explicit `const` qualifiers in the signature.

#### 6. Small buffer optimization and cost
- Implementations may store small targets inside the `std::function` object (small buffer optimization, SBO); larger ones are heap-allocated. What the standard says ([func.wrap.func.con]):
  - Construction from a function pointer or a `reference_wrapper` is specified as **throwing nothing**, so in practice these are always stored inline (no allocation).
  - For other small callables (for example an object pointer plus a member function pointer) it only **recommends** avoiding dynamic allocation.
- libstdc++ (GCC 11, x86-64), verified by counting `operator new` calls:
  - `sizeof(std::function<void()>)` is 32 bytes.
  - Stored locally only if the target is at most 16 bytes, suitably aligned, **and trivially copyable** (libstdc++'s "location invariant" test).
  - Function pointers, member function pointers, captureless lambdas, lambdas capturing two `long`s: no allocation.
  - Lambda capturing three `long`s (24 bytes): 1 allocation.
  - Lambda capturing a `std::shared_ptr` (16 bytes but not trivially copyable): 1 allocation.
  - libc++ and MSVC use different buffer sizes and storage rules. Never write code that depends on these numbers.
- Cost model:

| Operation | Cost |
|---|---|
| Construction from a large or non-trivial callable | Heap allocation + copy of the callable |
| Copy of `std::function` | Copy of the target (possibly another allocation) |
| Call | Indirect call through the invoker; rarely inlined |
| Move | Cheap (pointer swap, or copy of the small buffer) |
| Empty check | One pointer comparison |

- In latency-sensitive code: construct `std::function` objects once (at setup), not per event; pass them by `const&` or move them; or avoid them in the hot path with templates.

#### 7. Beyond std::function: move_only_function, copyable_function, function_ref
| Wrapper | Since | Owns target | Copyable | Accepts move-only callables | Qualifiers in signature |
|---|---|---|---|---|---|
| `std::function<R(A...)>` | C++11 | Yes | Yes | No | No (const hole) |
| `std::move_only_function<R(A...) const noexcept>` | C++23 | Yes | No (move only) | Yes | `const`, `&`, `&&`, `noexcept` |
| `std::copyable_function<R(A...) const>` | C++26 | Yes | Yes | No | Yes |
| `std::function_ref<R(A...)>` | C++26 | No (non-owning view) | Trivially | Yes | `const`, `noexcept` |

- `std::move_only_function`:
  - Calling an empty one is **undefined behaviour** (no `bad_function_call`).
  - No `target()` / `target_type()`.
  - Available in libstdc++ since GCC 12 and in MSVC's STL; check your libc++ version before relying on it.
- `std::function_ref` is like `string_view` for callables: cheap to pass, never allocates, but must not outlive the referenced callable. Ideal for "callback used only during this call" parameters.

#### 8. std::bind and why lambdas replaced it
- `std::bind(f, args...)` produces a callable with some arguments fixed and placeholders `_1, _2` for the rest.
- Pitfalls:
  - Bound arguments are **copied** (or moved) into the bind object: `std::bind(inc, counter)` increments a copy. Use `std::ref(counter)` / `std::cref(x)` to bind by reference.
  - Extra call arguments are **silently ignored**: `std::bind(f)(1, 2, 3)` compiles and calls `f()`.
  - Overloaded functions cannot be bound without a cast.
  - Nested bind expressions are evaluated eagerly as sub-calls, which surprises readers.
  - Harder for the optimizer to inline than a lambda, and error messages are long.
- Lambdas say the same thing explicitly: `[&counter] { inc(counter); }`, `[this](int x) { onData(x); }`.
- `std::bind_front(f, a)` (C++20) is a simpler, safer replacement for the "fix the first arguments" case (no placeholders, perfect forwarding of call arguments).
- `std::ref(x)` creates a `std::reference_wrapper<T>`: copyable, rebindable, converts to `T&`. Used with `bind`, `std::thread` arguments, `make_pair`, and to put references into containers.

#### 9. Accepting callables in your own APIs
| Parameter style | Use when |
|---|---|
| `template <class F> void each(F&& f)` | Called immediately, possibly hot; maximum inlining; header-only |
| `template <std::invocable<int> F>` (C++20) | Same, with readable errors |
| `void each(std::function_ref<void(int)> f)` (C++26) | Called immediately, non-template, no allocation |
| `void subscribe(std::function<void(int)> f)` | The callable is **stored**; take by value and `std::move` into the member |
| `void post(std::move_only_function<void()> task)` (C++23) | Stored, and tasks may own move-only resources |
| `void (*cb)(void* ctx, int)` | C interop, plugin ABIs |

- Taking `F&&` and calling `std::forward<F>(f)(args)` preserves rvalue-qualified `operator()&&`; call it that way only once (a forwarded rvalue may be consumed).
- Taking `F` by value is the convention in the standard algorithms; it copies stateful callables (see topic 03, practice Q5).
- Passing an overload set (`std::abs`, a member function name) to a template parameter fails to deduce; wrap it: `[](auto x) { return std::abs(x); }`.
- Store callables in containers as `std::vector<std::function<void()>>` (heterogeneous) or `std::vector<F>` (one type).

#### 10. Misconceptions to unlearn
- ❌ "`std::function` is a function pointer." ✅ It is an owning, type-erasing object that can hold any copyable callable with a compatible signature.
- ❌ "`std::function` always allocates." ✅ Small, trivially copyable targets fit in its internal buffer on libstdc++; the rules are implementation-defined.
- ❌ "Calling an empty `std::function` is UB." ✅ It throws `std::bad_function_call` (but calling an empty `std::move_only_function` is UB).
- ❌ "A moved-from `std::function` is empty." ✅ The standard says valid but unspecified; libstdc++ happens to leave it empty.
- ❌ "Copies of a `std::function` share state." ✅ Each copy owns its own copy of the callable.
- ❌ "`std::function` works for move-only lambdas since C++17." ✅ It never did; use `std::move_only_function` (C++23).
- ❌ "`std::bind` is the modern way to adapt functions." ✅ Lambdas (and `bind_front`) are clearer and optimize better.
- ❌ "Member function pointers are just addresses." ✅ They may encode a vtable offset and a `this` adjustment (16 bytes on Itanium ABI).
- ❌ "Templates and `std::function` cost the same." ✅ Templates allow inlining; `std::function` is an indirect call plus possible allocation on construction.

### EDGE_CASES: Traps and Misconceptions

#### Edge Case 1: Calling an empty std::function
- `std::function<void()> f; f();` throws `std::bad_function_call` ("bad_function_call" from `what()` in libstdc++).
- Same after `f = nullptr;` and after constructing from a null function pointer.
- Guard with `if (f) f();`, or make the empty state impossible (require a callback in the constructor).
- Contrast: `std::move_only_function` has the same `operator bool`, but calling it empty is UB.

#### Edge Case 2: Copies do not share state
- `std::function<int()> f = [n = 0]() mutable { return ++n; }; auto g = f;` gives `f()` 1, `g()` 1, `f()` 2.
- Anything that stores the callback (a vector of callbacks, an event bus) holds its own copy; the original lambda variable keeps counting separately.
- To share state, capture a `std::shared_ptr` or a reference to an object that outlives all copies.

#### Edge Case 3: Move-only callables are rejected
```cpp
auto task = [p = std::make_unique<int>(1)] { return *p; };
std::function<int()> f = std::move(task);
// error (libstdc++): static assertion failed:
//   std::function target must be copy-constructible
```
- Rejected even when you only move the closure in: `std::function` itself is copyable, so it requires a copyable target.
- Fixes: C++23 `std::move_only_function<int()>`; capture a `shared_ptr` instead; or keep the closure's concrete type (template, `auto`).

#### Edge Case 4: The moved-from std::function
- `auto g = std::move(f);` leaves `f` "valid but unspecified". libstdc++ (GCC 11) leaves it empty, so `f()` throws `bad_function_call`.
- Portable code should either not use `f` again, or reassign it before use (`f = nullptr;` gives a defined empty state).

#### Edge Case 5: Overloaded functions and templates
```cpp
void log(int);
void log(const std::string&);

template <class F> void each(F f);
each(log);                              // error: couldn't deduce 'F'
each([](const auto& v) { log(v); });    // OK: overload chosen per call
each(static_cast<void (*)(int)>(log));       // OK: picks one overload explicitly
```
- `std::function<void(int)> f = log;` also fails on GCC 11 ("conversion from '<unresolved overloaded function type>' to non-scalar type"): the constructor is a template too, so it cannot pick an overload.
- Standard library functions are not designed to have their address taken (most are not "addressable functions"); always wrap them in a lambda.

#### Edge Case 6: std::bind copies arguments and ignores extras
- `auto b = std::bind(addOne, counter); b();` increments a **copy** of `counter` stored inside the bind object; `counter` is unchanged.
- `std::bind(addOne, std::ref(counter))` binds by reference.
- `b(1, 2, 3)` with no placeholders compiles and silently drops the arguments.

#### Edge Case 7: The const std::function that mutates
- `const std::function<int()> f = [n = 0]() mutable { return ++n; };` then `f()` returns 1, 2, 3.
- `operator()` of `std::function` is `const`, but it calls the target through a non-const path.
- Consequence: a `const` callback member is not thread-safe just because it is `const`; two threads calling it race on the closure's state.
- `std::move_only_function<int() const>` rejects a `mutable` lambda at compile time.

#### Edge Case 8: Calling through a member function pointer: precedence
- `(obj.*pmf)(arg)` is required; `obj.*pmf(arg)` tries to call `pmf` first: "must use '.*' or '->*' to call pointer-to-member function".
- The object must match: `(ptr->*pmf)()` for a pointer, `(obj.*pmf)()` for an object or reference; `std::invoke(pmf, obj_or_ptr)` handles both.
- `std::invoke(pmf, uniquePtr)` works too: `std::invoke` dereferences smart pointers.

### CODE_EXAMPLES: Practical Demonstrations

#### Example 1: Function pointers and a dispatch table
- An alias makes the pointer type readable; the table maps an enum to handlers.
```cpp
#include <iostream>

enum class Cmd { Start, Stop, Status };

void onStart(int id)  { std::cout << "start " << id << '\n'; }
void onStop(int id)   { std::cout << "stop " << id << '\n'; }
void onStatus(int id) { std::cout << "status " << id << '\n'; }

using Handler = void (*)(int);

constexpr Handler kTable[] = {onStart, onStop, onStatus};   // indexed by Cmd

void dispatch(Cmd c, int id) {
    kTable[static_cast<int>(c)](id);
}

int main() {
    dispatch(Cmd::Stop, 7);
    dispatch(Cmd::Status, 7);

    Handler h = [](int id) { std::cout << "lambda " << id << '\n'; };  // captureless
    h(8);
    std::cout << sizeof(Handler) << '\n';
}
```
- Output:
```
stop 7
status 7
lambda 8
8
```
- `sizeof` is 8 on x86-64. Every call through the table is indirect; it is still a common, fast pattern for command dispatch.

#### Example 2: Pointers to members, std::mem_fn and std::invoke
```cpp
#include <functional>
#include <iostream>
#include <memory>
#include <string>

struct Logger {
    std::string prefix = "[log] ";
    int lines = 0;
    void write(const std::string& m) { std::cout << prefix << m << '\n'; ++lines; }
    virtual void flush() { std::cout << "Logger::flush\n"; }
    virtual ~Logger() = default;
};

struct FileLogger : Logger {
    void flush() override { std::cout << "FileLogger::flush\n"; }
};

int main() {
    void (Logger::*pmf)(const std::string&) = &Logger::write;
    int Logger::*pmLines = &Logger::lines;

    Logger log;
    (log.*pmf)("direct");                       // parentheses required
    auto up = std::make_unique<Logger>();
    std::invoke(pmf, up, "through unique_ptr");  // invoke dereferences

    auto writer = std::mem_fn(&Logger::write);
    writer(log, "via mem_fn");
    std::cout << "lines = " << std::invoke(pmLines, log) << '\n';

    void (Logger::*vf)() = &Logger::flush;
    FileLogger fl;
    Logger& base = fl;
    (base.*vf)();                                // still virtual dispatch

    std::cout << sizeof(pmf) << ' ' << sizeof(pmLines) << '\n';
}
```
- Output:
```
[log] direct
[log] through unique_ptr
[log] via mem_fn
lines = 2
FileLogger::flush
16 8
```
- `sizeof` values: GCC 11, x86-64 / Itanium ABI. A member function pointer stores either an address or a vtable offset, plus a `this` adjustment.

#### Example 3: std::function basics: empty, copy, target
```cpp
#include <functional>
#include <iostream>

int square(int x) { return x * x; }

int main() {
    std::function<int(int)> f;
    std::cout << std::boolalpha << "empty: " << !f << '\n';
    try {
        f(3);
    } catch (const std::bad_function_call& e) {
        std::cout << "caught: " << e.what() << '\n';
    }

    f = square;
    std::cout << f(4) << ' ' << (f.target<int (*)(int)>() != nullptr) << '\n';

    std::function<int()> counter = [n = 0]() mutable { return ++n; };
    auto copy = counter;                       // copies the lambda and its n
    std::cout << counter() << counter() << copy() << '\n';
}
```
- Output:
```
empty: true
caught: bad_function_call
16 true
121
```
- `what()` text is libstdc++'s; other libraries print a different message.

#### Example 4: Measuring std::function allocations (SBO)
- Replace global `operator new` to count allocations while constructing `std::function` objects.
```cpp
#include <cstdio>
#include <cstdlib>
#include <functional>
#include <memory>
#include <new>

static int g_allocs = 0;
void* operator new(std::size_t n) {
    ++g_allocs;
    if (void* p = std::malloc(n)) return p;
    throw std::bad_alloc{};
}
void operator delete(void* p) noexcept { std::free(p); }
void operator delete(void* p, std::size_t) noexcept { std::free(p); }

template <class F>
void measure(const char* label, F f) {
    int before = g_allocs;
    std::function<long()> fn = f;
    std::printf("%-26s %d\n", label, g_allocs - before);
}

long plain() { return 1; }

int main() {
    long a = 1, b = 2, c = 3;
    auto sp = std::make_shared<long>(4);
    std::printf("sizeof(std::function) = %zu\n", sizeof(std::function<long()>));
    measure("function pointer", &plain);
    measure("captureless lambda", [] { return 0L; });
    measure("2 longs (16 B)", [a, b] { return a + b; });
    measure("3 longs (24 B)", [a, b, c] { return a + b + c; });
    measure("shared_ptr (16 B)", [sp] { return *sp; });
}
```
- Output (GCC 11, libstdc++, x86-64):
```
sizeof(std::function) = 32
function pointer           0
captureless lambda         0
2 longs (16 B)             0
3 longs (24 B)             1
shared_ptr (16 B)          1
```
- The `shared_ptr` case shows that SBO in libstdc++ is not only a size test: the target must also be trivially copyable.
- These numbers are implementation-specific; libc++ and MSVC differ.

#### Example 5: A callback registry: store std::function, call templates inline
- Stored callbacks use `std::function` (type erasure is required for storage).
- The immediate visitor takes a template parameter (no erasure, inlinable).
```cpp
#include <functional>
#include <iostream>
#include <string>
#include <utility>
#include <vector>

class EventBus {
    std::vector<std::function<void(const std::string&)>> handlers_;
public:
    void subscribe(std::function<void(const std::string&)> h) {
        handlers_.push_back(std::move(h));      // by value + move: one copy at most
    }
    void publish(const std::string& ev) const {
        for (const auto& h : handlers_) h(ev);
    }
    template <class F>
    void forEachHandlerIndex(F&& f) const {     // not stored: template is fine
        for (std::size_t i = 0; i < handlers_.size(); ++i) f(i);
    }
};

struct Audit {
    int seen = 0;
    void record(const std::string& ev) { ++seen; std::cout << "audit " << ev << '\n'; }
};

int main() {
    EventBus bus;
    Audit audit;
    bus.subscribe([](const std::string& ev) { std::cout << "print " << ev << '\n'; });
    bus.subscribe([&audit](const std::string& ev) { audit.record(ev); });
    bus.subscribe(std::bind_front(&Audit::record, &audit));   // C++20
    bus.publish("saved");
    std::size_t n = 0;
    bus.forEachHandlerIndex([&n](std::size_t) { ++n; });
    std::cout << "handlers " << n << ", audit saw " << audit.seen << '\n';
}
```
- Output:
```
print saved
audit saved
audit saved
handlers 3, audit saw 2
```
- `audit` is captured by reference/pointer: the bus must not outlive it. Unsubscribe needs IDs, because `std::function` has no `operator==`.

#### Example 6: std::bind pitfalls vs lambda and std::ref
```cpp
#include <functional>
#include <iostream>

void addOne(int& x) { ++x; }
int addThree(int a, int b, int c) { return a + b + c; }

int main() {
    int counter = 0;
    auto byCopy = std::bind(addOne, counter);          // stores a copy of counter
    byCopy();
    byCopy();
    std::cout << "after bind copy: " << counter << '\n';

    auto byRef = std::bind(addOne, std::ref(counter));
    byRef();
    std::cout << "after std::ref: " << counter << '\n';

    auto lam = [&counter] { addOne(counter); };          // explicit and clear
    lam();
    std::cout << "after lambda: " << counter << '\n';

    using namespace std::placeholders;
    auto partial = std::bind(addThree, 100, _1, _2);
    std::cout << partial(20, 3) << ' '
              << partial(20, 3, 999) << '\n';  // extra arg ignored

    auto front = std::bind_front(addThree, 100);         // C++20
    std::cout << front(20, 3) << '\n';
}
```
- Output:
```
after bind copy: 0
after std::ref: 1
after lambda: 2
123 123
123
```
- `partial(20, 3, 999)` compiles and silently drops `999`; a lambda with two parameters would reject it.

#### Example 7: move_only_function and std::apply (C++23)
- `std::move_only_function` accepts a closure that owns a `unique_ptr`; `std::apply` spreads a tuple into a call.
```cpp
#include <functional>
#include <iostream>
#include <memory>
#include <tuple>
#include <vector>

int main() {
    std::vector<std::move_only_function<void()>> tasks;   // C++23
    auto buffer = std::make_unique<int>(42);
    tasks.push_back([b = std::move(buffer)] { std::cout << "task sees " << *b << '\n'; });
    tasks.push_back([] { std::cout << "plain task\n"; });
    for (auto& t : tasks) t();

    auto area = [](int w, int h) { return w * h; };
    std::tuple<int, int> dims{6, 7};
    std::cout << std::apply(area, dims) << '\n';
    std::cout << std::invoke_r<long>(area, 2, 3) << '\n';   // C++23: result converted
}
```
- Output (GCC 14, `-std=c++23`):
```
task sees 42
plain task
42
6
```
- The same vector of `std::function<void()>` does not compile with the first task.

### QUICK_REFERENCE: Cheat Sheet

#### Syntax
| What | Spelling |
|---|---|
| Function pointer | `using Fp = int (*)(int); Fp p = &f;` |
| Member function pointer | `using Mfp = void (Logger::*)(int); (obj.*m)(1); (ptr->*m)(1);` |
| Const member function pointer | `int (Shape::*)() const` |
| Data member pointer | `int Point::* pm = &Point::x; p.*pm` |
| Uniform call | `std::invoke(callable, args...)` |
| Tuple to arguments | `std::apply(callable, tuple)` |
| Wrap member pointer | `std::mem_fn(&Logger::write)` |
| Bind first arguments | `std::bind_front(f, a)` (C++20) or a lambda |
| Pass by reference to bind/thread | `std::ref(x)`, `std::cref(x)` |

#### std::function behaviour
| Situation | Result |
|---|---|
| Call when empty | Throws `std::bad_function_call` |
| Copy | Copies the target and its state |
| Move | Source is valid but unspecified (libstdc++: empty) |
| Move-only target | Compile error; use `std::move_only_function` (C++23) |
| Compare two functions | Not possible (only `== nullptr`) |
| `const` object, `mutable` target | Target state still changes |
| SBO (libstdc++ GCC 11) | Local if <= 16 bytes and trivially copyable; `sizeof` 32 |

#### Choosing a callable parameter
| Need | Choose |
|---|---|
| Hot path, called immediately | Template `F&&` (or concept-constrained) |
| Stored callback | `std::function` by value, then move |
| Stored, move-only resources | `std::move_only_function` (C++23) |
| Non-owning, non-template, immediate | `std::function_ref` (C++26) |
| C API | Function pointer + `void*` context |

#### Interview one-liners
| Question | Answer |
|---|---|
| What is `std::function`? | A type-erased, owning, copyable wrapper for any callable with a given signature |
| Does it allocate? | Implementation-defined; small trivially-copyable targets usually not |
| Empty call? | Throws `bad_function_call` |
| Template vs `std::function` for callbacks? | Template inlines; `std::function` is storable and uniform, costs indirection and maybe allocation |
| Why not `void*` + function pointer? | Need type-specific copy, move, destroy and invoke operations |
| Move-only lambda into `std::function`? | Compile error; `std::move_only_function` |
| What is `std::invoke` for? | One call syntax for functions, functors and member pointers |
| `std::bind` vs lambda? | Prefer lambdas: explicit captures, no silent copies or ignored arguments, better inlining |
| Pointer to member function size? | Implementation-specific; 16 bytes on Itanium ABI |
| Overloaded function to a template? | Wrap in a lambda |
