## TOPIC: Lambdas, Captures and Closures

### THEORY_SECTION: Core Concepts

#### 1. Mental model
- A **lambda expression** is a short way to write a class plus one object of it:
  - The compiler invents a unique, unnamed class: the **closure type**.
  - Evaluating the lambda expression creates one object of that class: the **closure object**.
  - The body becomes the class's `operator()`.
  - Every capture becomes a data member (by value: a copy; by reference: a reference, in practice a pointer).
- Hand-written equivalent of `[x, &y](int a) { return a + x + y; }`:
```cpp
class __lambda_1 {          // name invented by the compiler, you cannot spell it
    int x;                  // captured by value: a copy taken when the lambda is created
    int& y;                 // captured by reference
public:
    __lambda_1(int x_, int& y_) : x(x_), y(y_) {}
    int operator()(int a) const { return a + x + y; }   // const by default
};
```
- Consequences that interviews probe:
  - Captures are taken **once, when the lambda expression is evaluated**, not when it is called.
  - Two lambdas with identical text have **different types**: `decltype(l1)` is never `decltype(l2)`.
  - `operator()` is `const` by default, so by-value members cannot be modified unless the lambda is `mutable`.
  - A closure is an ordinary object: it can be copied, moved, stored, returned and can **outlive** the variables it refers to.
- Version map:

| Feature | Since |
|---|---|
| Lambdas, `[=]`, `[&]`, `mutable`, conversion of captureless lambdas to function pointers | C++11 |
| Generic lambdas (`auto` parameters), init-capture (`[p = std::move(x)]`) | C++14 |
| `[*this]`, implicitly `constexpr` lambdas, `constexpr` specifier | C++17 |
| Template lambdas `[]<class T>`, `[=, this]`, pack init-capture, capturing structured bindings, default-constructible captureless lambdas, lambdas in unevaluated contexts, `consteval` lambdas | C++20 |
| Implicit `this` capture by `[=]` | Deprecated in C++20 |
| Deducing `this` (recursive lambdas), `static operator()`, attributes on lambdas, `()` optional before `mutable` | C++23 |

#### 2. Capture modes
| Syntax | Meaning |
|---|---|
| `[]` | Capture nothing |
| `[x]` | Copy `x` into the closure |
| `[&x]` | Refer to `x` (no copy) |
| `[=]` | Copy every automatic variable the body **odr-uses** (and, in a member function, `this`: see section 3) |
| `[&]` | Refer to every automatic variable the body uses |
| `[=, &x]` | Default copy, but `x` by reference |
| `[&, x]` | Default reference, but `x` by copy |
| `[p = expr]` | Init-capture: a new member named `p`, initialized from `expr` (C++14) |
| `[&r = expr]` | Init-capture by reference |
| `[this]` / `[*this]` | Capture the object pointer / a copy of the whole object (C++17) |

- Only variables with **automatic storage duration** are captured:
  - Globals, namespace-scope variables and `static` locals are **not captured**; the body uses them directly, so it sees their current value at call time.
  - A `const int` (or `constexpr`) local initialized with a constant can be used without capture when only its value is read (not odr-used).
- Capturing a reference variable by value copies the **referred-to object**: `int& r = x; [r]{}` stores an `int`, not a reference.
- Default captures only capture what the body actually uses; `[=]` does not copy the whole stack frame.
- Data members cannot be named in a capture list (`[count_]` is an error): they are reached through `this`. To copy one member use an init-capture: `[c = count_]`.
- Style guidance commonly given in reviews: prefer explicit captures for lambdas that are stored or escape the scope; `[&]` is fine for lambdas that run immediately (algorithms, IIFE).

#### 3. Capturing `this`
- Inside a member function, a lambda that uses a member (`value_`) actually uses `this->value_`. It therefore needs `this`.
- `[=]` captures `this` **implicitly** (the pointer, not a copy of the object):
  - Members are then accessed through the pointer, i.e. effectively **by reference**.
  - If the closure outlives the object, every member access is a use-after-free/after-scope (UB).
  - C++20 deprecates this implicit capture: GCC warns "implicit capture of 'this' via '[=]' is deprecated in C++20". Write `[=, this]` (C++20) or `[this]` to make it visible.
- `[&]` also captures `this` (always allowed, not deprecated).
- `[*this]` (C++17) copies the whole object into the closure: safe if the closure outlives the object, but the lambda then works on a **snapshot**, and modifications do not reach the original (and need `mutable`).
- `[self = shared_from_this()]` keeps a shared-owned object alive; `[weak = weak_from_this()]` lets the callback check first (see Memory & Ownership, topic 09).

#### 4. `mutable` and constness
- `operator()` is `const` unless the lambda is declared `mutable`:
  - By-value captures are members of a `const` object inside the body, so `[x]{ ++x; }` does not compile: "increment of read-only variable 'x'".
  - `[x]() mutable { ++x; }` compiles; it modifies the **closure's copy**, never the original variable.
  - The state persists across calls of the **same closure object**: three calls return 11, 12, 13.
- By-reference captures can be modified without `mutable`: constness of `operator()` applies to the closure's members, and changing the referred-to object is not a change of the reference member.
- A by-value capture of a `const` variable keeps its `const`: `const int c = 5; [c]() mutable { ++c; }` still fails. `mutable` removes the `const` of the call operator, not the `const` of the member's type.
- Init-captures behave like `auto` declarations: `[c = c]` deduces `int` (top-level `const` dropped), so that copy is modifiable with `mutable`.
- A `mutable` lambda cannot be called through a `const` reference to the closure (its `operator()` is non-const).
- Moving out of a by-value capture needs `mutable`: `std::move(captured)` in a const `operator()` yields a `const T&&`, which silently copies (see Memory & Ownership, topic 03).

#### 5. Init-capture (C++14) and pack capture (C++20)
- `[name = expr]` creates a member with the type deduced as for `auto name = expr;`.
- Main uses:
  - **Move into the closure**: `[p = std::move(ptr)]` (unique_ptr, big buffers). After it, `ptr` is empty (guaranteed for `unique_ptr`).
  - **Copy a member**: `[limit = limit_]` instead of capturing `this`.
  - **Compute once**: `[n = items.size()]`.
  - **Rename / add const**: `[&cfg = std::as_const(config)]` gives a const reference.
- C++20 allows pack expansion in init-capture: `[...args = std::forward<Args>(args)]` (perfect forwarding into a closure; see topic 02).
- The move or copy happens when the closure member is **constructed**, i.e. when the lambda expression is evaluated, not when it is called.
- Capturing a move-only object makes the closure **move-only**; such a closure cannot be stored in `std::function` (see topic 04).

#### 6. Properties of the closure type
- **Copy and move**: the closure is copyable if every captured member is copyable, and movable if every member is movable.
- **Assignment**: closures with captures have a **deleted copy assignment** operator; captureless closures are assignable since C++20.
- **Default construction**: captureless closures are default-constructible since C++20 (so `std::set<int, decltype(cmp)> s;` works without passing `cmp`); capturing closures never are.
- **Function pointer conversion**: a captureless, non-generic lambda has an implicit conversion to a pointer to function with the same signature (a generic one converts to a pointer to any matching instantiation).
  - Unary `+` forces the conversion: `+[](int x){ return x; }` is an `int(*)(int)`.
  - Capturing lambdas have no such conversion: they need state, and a plain function pointer has nowhere to store it. Use `std::function` or a template parameter.
- **Size** (implementation-specific, GCC 11 x86-64): a captureless closure is an empty class, `sizeof` 1; a closure capturing one `int` by value has `sizeof` 4. Reference captures are typically stored as pointers (8 bytes each), but the standard does not specify it.
- **Unique type**: each lambda expression has its own type, even inside a template instantiated twice; two capturing lambdas in the branches of `?:` do not compile (no common type); captureless ones decay to a common function pointer type.
- **Inlining**: because the type is unique and the body is visible, a lambda passed to a template (`std::sort(v.begin(), v.end(), cmp)`) is typically inlined; this is why lambdas often beat function pointers and `std::function`.

#### 7. Generic and template lambdas
- C++14 **generic lambda**: `[](auto x) { return x * 2; }`. `operator()` becomes a member **template**; each distinct argument type instantiates a separate call operator.
- `auto&&` parameters are forwarding references: `[](auto&& x) { use(std::forward<decltype(x)>(x)); }`.
- C++20 **template lambda**: `[]<class T>(const std::vector<T>& v) { ... }`:
  - Names the type (`T`) so it can be used in the body.
  - Constrains the parameter shape (only vectors accepted).
  - Allows `requires` clauses and concepts: `[]<std::integral T>(T x) {}`.
- Calling a template lambda with an explicit argument is awkward: `f.template operator()<int>()`.
- C++20 lambdas may appear in **unevaluated contexts**: `using Cmp = decltype([](int a, int b) { return a > b; });`. Each such `decltype` in a header is a distinct type; avoid in headers used across TUs if the type must match.

#### 8. constexpr, IIFE and other uses
- Since C++17 a lambda's `operator()` is **implicitly constexpr** when it satisfies the constexpr rules; `constexpr` can also be written explicitly, and `consteval` (C++20) forces compile-time evaluation.
  - `constexpr auto sq = [](int x) { return x * x; }; static_assert(sq(4) == 16);` compiles.
- **IIFE** (immediately invoked function expression) initializes a `const` variable with complex logic:
```cpp
const auto mode = [&] {
    if (argc > 2) return Mode::Verbose;
    if (argc > 1) return Mode::Normal;
    return Mode::Quiet;
}();   // note the trailing ()
```
- C++23 adds `static operator()` (`[](int x) static { ... }`) for captureless lambdas: no `this` parameter is passed.
- Lambdas are the standard way to adapt a call: wrap an overload set (`[](auto x) { return std::abs(x); }`), bind arguments (replaces `std::bind`, see topic 04), or delay work (callbacks, tasks).

#### 9. Recursive lambdas
- A lambda cannot name itself inside its own body: `auto f = [&f](int n) { ... };` fails ("use of 'f' before deduction of 'auto'").
- Three workable options:

| Technique | Since | Cost |
|---|---|---|
| Store in `std::function<int(int)> f = [&f](int n) {...};` | C++11 | Type-erased indirect call per level, possible allocation |
| Pass itself: `auto f = [](auto&& self, int n) -> int { ... self(self, n - 1); }; f(f, 5);` | C++14 | Inlinable, awkward call syntax |
| Deducing this: `auto f = [](this auto&& self, int n) -> int { ... self(n - 1); };` | C++23 | Inlinable, natural syntax (GCC 14, Clang 18, MSVC 17.2) |

- The `std::function` version captures `f` by reference: copying that `std::function` and destroying the original leaves the copy with a dangling self-reference.

#### 10. Misconceptions to unlearn
- ❌ "A lambda is a function." ✅ It is an object of a unique class with an `operator()`; only captureless lambdas convert to function pointers.
- ❌ "Captured values are read when the lambda is called." ✅ By-value captures are copied when the lambda is created.
- ❌ "`[=]` copies the object's members." ✅ It captures the `this` pointer; members are then reached by reference (deprecated implicitly in C++20). Use `[*this]` or init-captures for copies.
- ❌ "`mutable` changes the original variable." ✅ It lets the closure modify its own copy.
- ❌ "`mutable` makes every captured member writable." ✅ A by-value capture of a `const` variable stays `const`.
- ❌ "Statics and globals are captured by `[=]`." ✅ They are never captured; the body reads their current value.
- ❌ "Two identical lambdas have the same type." ✅ Every lambda expression has a distinct closure type.
- ❌ "A lambda costs a heap allocation." ✅ A closure is a plain object (often on the stack); allocation only happens if you put it into a type-erasing wrapper that decides to allocate (`std::function`).
- ❌ "Capturing by reference is always faster." ✅ Small values copied into the closure avoid an indirection and cannot dangle.
- ❌ "`[&]` in a returned lambda is fine if I only read." ✅ Reading through a dangling reference is UB too.

### EDGE_CASES: Traps and Misconceptions

#### Edge Case 1: `[=]` in a member function captures `this`, not the members
- People expect `[=]` to copy `value_`. It copies the pointer `this`; `value_` is read as `this->value_` at call time.
- If the closure is stored (callback, task queue) and the object dies first, the call reads freed memory.
```cpp
#include <functional>
#include <iostream>

struct Widget {
    int value_ = 42;
    std::function<int()> getter() const {
        return [=] { return value_; };   // captures this (GCC: deprecated in C++20)
    }
};

int main() {
    std::function<int()> f;
    {
        Widget w;
        f = w.getter();
    }                                  // w destroyed
    std::cout << f() << '\n';           // UB: reads a dead object
}
```
- With `-fsanitize=address` GCC 11 reports `stack-use-after-scope`. Without it the program may print 42 or garbage: one possible result.
- Fix: `[v = value_] { return v; }` or `[*this] { return value_; }`.

#### Edge Case 2: Returning a lambda that captures a local by reference
- `auto make() { int count = 0; return [&] { return ++count; }; }` compiles without a warning on GCC 11.
- The closure holds a reference to `count`, which dies when `make` returns: every call is UB.
- Wrapping it in `std::function` does not help: the wrapper owns the closure, not the variables the closure refers to.
- Fix: capture by value (`[count]() mutable`) or `[count = 0]() mutable { return ++count; }`.

#### Edge Case 3: `mutable` cannot unlock a captured `const`
```cpp
const int limit = 5;
auto f = [limit]() mutable { return ++limit; };  // error: increment of read-only variable
auto g = [l = limit]() mutable { return ++l; };   // OK: init-capture deduces int
```
- The by-value capture keeps the declared type of the variable, `const int`.
- Init-capture uses `auto` deduction, which drops top-level `const`.

#### Edge Case 4: Statics and globals are not captured
```cpp
static int level = 1;
auto f = [=] { return level; };   // nothing is captured
level = 2;
f();                              // returns 2, not 1
```
- `[=]` does not copy `level`: it has static storage duration, so the body refers to it directly.
- Same for `[]` (an empty capture list can still read globals and statics).
- To snapshot, use an init-capture: `[lv = level] { return lv; }`.

#### Edge Case 5: Copies of a mutable lambda carry independent state
- Algorithms and wrappers take callables **by value**. A stateful `mutable` lambda passed to them is copied, and the original's state is not updated.
- `std::for_each` returns its function object, so the final state can be recovered from the return value.
- `std::function<int()> g = f;` copies the closure: `f` and `g` count independently.
- If shared state is intended, capture a reference (or a `shared_ptr`) instead of relying on the closure's own members.

#### Edge Case 6: Different lambdas have different types
```cpp
int k = 1;
auto a = [k](int x) { return x + k; };
auto b = [k](int x) { return x + k; };
auto c = flag ? a : b;     // error: operands to '?:' have different types
auto f = [](int x) { return x + 1; };
auto g = [](int x) { return x + 1; };
auto h = flag ? f : g;     // OK: both convert to int(*)(int), h is a function pointer
```
- `std::is_same_v<decltype(a), decltype(b)>` is `false`, even for identical text.
- Captureless lambdas survive `?:` only because overload resolution finds the common function pointer type (`+f : +g` makes it explicit). Capturing lambdas have no such conversion.
- Store them in a `std::function` (or a `std::variant`) when one variable must hold either.

#### Edge Case 7: Capturing a data member by name
- `[count_] { }` inside a member function is an error: "capture of non-variable 'Widget::count_'" (members are not variables in scope; they are reached through `this`).
- `[count_ = count_] {}` is legal: the left name is a new member of the closure, the right side is `this->count_`.
- Same name on both sides is a common idiom, but can confuse readers; `[c = count_]` is clearer.

#### Edge Case 8: Structured bindings and captures
- Before C++20, structured bindings could not be captured (they are not variables). C++20 allows it, for both `[x]` and `[&x]`.
- GCC 11 accepts `[a] { return a; }` for a structured binding even with `-std=c++17 -pedantic` (no diagnostic); Clang 14 rejects it even in C++20 mode ("does not name a variable"; Clang implemented it in version 16). Portable pre-C++20 code uses an init-capture: `[a = a]`.
- Bit-field structured bindings cannot be captured by reference.

#### Edge Case 9: A stored lambda capturing `this` in an async callback
- `timer.on_expire([this] { refresh(); });` is safe only if the object outlives every possible call.
- Destructors that do not cancel pending callbacks are the classic crash: the callback fires after `delete`.
- Fixes, in order of preference:
  - Cancel/unregister in the destructor (and join any worker that might call).
  - Capture `weak_from_this()` and `lock()` before use (object must be owned by a `shared_ptr`).
  - Capture `shared_from_this()` to keep it alive (watch for reference cycles).

### CODE_EXAMPLES: Practical Demonstrations

#### Example 1: What a capture really stores
- By-value captures freeze the value at creation; by-reference captures observe later changes.
- `sizeof` shows that captures are data members (GCC 11 x86-64 values).
```cpp
#include <iostream>

int main() {
    int x = 1;
    int y = 1;
    auto byValue = [x] { return x; };
    auto byRef   = [&y] { return y; };
    x = 10;
    y = 10;
    std::cout << byValue() << ' ' << byRef() << '\n';

    auto none   = [] { return 0; };
    auto oneInt = [x] { return x; };
    auto twoRef = [&x, &y] { return x + y; };
    std::cout << sizeof(none) << ' ' << sizeof(oneInt) << ' '
              << sizeof(twoRef) << '\n';
}
```
- Output:
```
1 10
1 4 16
```
- `sizeof` values are GCC 11, x86-64: references stored as pointers. The standard only says reference capture layout is unspecified.

#### Example 2: `mutable` keeps state per closure object
- Each closure object has its own copy; copying the closure copies the counter.
```cpp
#include <iostream>

int main() {
    int x = 10;
    auto next = [x]() mutable { return ++x; };
    std::cout << next() << ' ' << next() << ' ' << next() << '\n';
    std::cout << "outside x = " << x << '\n';

    auto copy = next;                 // copies current state (x == 13)
    std::cout << copy() << ' ' << next() << '\n';

    auto counter = [n = 0]() mutable { return ++n; };   // C++14 init-capture
    counter();
    counter();
    std::cout << "counter: " << counter() << '\n';
}
```
- Output:
```
11 12 13
outside x = 10
14 14
counter: 3
```
- `copy` and `next` start from the same state (13) and then count independently.

#### Example 3: Move capture and a move-only closure
- Init-capture moves a `unique_ptr` into the closure; the closure becomes move-only.
```cpp
#include <iostream>
#include <memory>
#include <string>
#include <type_traits>
#include <utility>

int main() {
    auto msg = std::make_unique<std::string>("report ready");
    auto task = [m = std::move(msg)] { std::cout << *m << '\n'; };

    std::cout << std::boolalpha;
    std::cout << "msg empty: " << (msg == nullptr) << '\n';
    std::cout << "copyable: " << std::is_copy_constructible_v<decltype(task)> << '\n';
    std::cout << "movable: " << std::is_move_constructible_v<decltype(task)> << '\n';

    auto moved = std::move(task);   // OK: moves the unique_ptr member
    moved();
}
```
- Output:
```
msg empty: true
copyable: false
movable: true
report ready
```
- Storing `task` in `std::function<void()>` fails to compile (target must be copy-constructible); C++23 `std::move_only_function` accepts it (see topic 04).

#### Example 4: `[this]` vs `[*this]` for a callback that outlives the object
- `[*this]` (C++17) stores a copy of the object, so the callback is safe after the original dies.
```cpp
#include <functional>
#include <iostream>
#include <string>

class Sensor {
    std::string name_;
    double reading_;
public:
    Sensor(std::string n, double r) : name_(std::move(n)), reading_(r) {}
    std::function<void()> reportLater() const {
        return [*this] {                       // copy of the whole Sensor
            std::cout << name_ << " = " << reading_ << '\n';
        };
    }
    void set(double r) { reading_ = r; }
};

int main() {
    std::function<void()> cb;
    {
        Sensor s("temp", 21.5);
        cb = s.reportLater();
        s.set(30.0);                           // not seen by the snapshot
    }                                          // s destroyed, cb still safe
    cb();
}
```
- Output: `temp = 21.5`.
- With `[this]` the same program would read a destroyed object (UB); ASan reports `stack-use-after-scope`.
- Trade-off: `[*this]` copies the whole object (cost, and the snapshot is stale); an init-capture of just the needed fields is often better.

#### Example 5: Generic and template lambdas
- Generic lambdas instantiate one call operator per argument type.
- Template lambdas (C++20) name the type and constrain the shape.
```cpp
#include <concepts>
#include <iostream>
#include <string>
#include <vector>

int main() {
    auto twice = [](auto x) { return x + x; };
    std::cout << twice(21) << ' ' << twice(1.5) << ' '
              << twice(std::string("ab")) << '\n';

    auto sum = []<class T>(const std::vector<T>& v) {   // C++20
        T total{};
        for (const T& e : v) total += e;
        return total;
    };
    std::cout << sum(std::vector<int>{1, 2, 3}) << ' '
              << sum(std::vector<double>{0.5, 0.25}) << '\n';

    auto half = []<std::integral T>(T x) { return x / 2; };  // constrained
    std::cout << half(7) << '\n';
    // half(7.0);   // error: constraints not satisfied
}
```
- Output:
```
42 3 abab
6 0.75
3
```

#### Example 6: Captureless lambdas as C callbacks and as default-constructible comparators
- A captureless lambda converts to a function pointer, so it can be passed to C APIs like `qsort`.
- C++20: a captureless closure type is default-constructible, so it can be a container's comparator type.
```cpp
#include <cstdlib>
#include <iostream>
#include <set>
#include <type_traits>

int main() {
    int a[] = {5, 2, 9, 1};
    std::qsort(a, 4, sizeof(int), [](const void* l, const void* r) {
        int x = *static_cast<const int*>(l);
        int y = *static_cast<const int*>(r);
        return (x > y) - (x < y);
    });
    for (int v : a) std::cout << v << ' ';
    std::cout << '\n';

    auto fp = +[](int x) { return x * 3; };        // unary + forces the conversion
    static_assert(std::is_same_v<decltype(fp), int (*)(int)>);
    std::cout << fp(4) << '\n';

    auto desc = [](int l, int r) { return l > r; };
    std::set<int, decltype(desc)> s{3, 1, 2};      // C++20: no need to pass desc
    for (int v : s) std::cout << v << ' ';
    std::cout << '\n';
}
```
- Output:
```
1 2 5 9
12
3 2 1
```

#### Example 7: Recursive lambdas and IIFE
- `std::function` works but adds type erasure; passing `self` keeps it inlinable.
- IIFE initializes a `const` from branching logic.
```cpp
#include <functional>
#include <iostream>

int main() {
    std::function<long(int)> fact = [&fact](int n) -> long {
        return n <= 1 ? 1 : n * fact(n - 1);
    };

    auto fib = [](auto&& self, int n) -> long {      // C++14 self-passing
        return n < 2 ? n : self(self, n - 1) + self(self, n - 2);
    };

    const int level = [] {                            // IIFE
        int score = 0;
        for (int i = 1; i <= 4; ++i) score += i;
        return score > 5 ? 2 : 1;
    }();

    constexpr auto sq = [](int x) { return x * x; };  // implicitly constexpr (C++17)
    static_assert(sq(4) == 16);

    std::cout << fact(10) << ' ' << fib(fib, 20) << ' ' << level << '\n';
}
```
- Output: `3628800 6765 2`.
- C++23 deducing this removes the extra argument (verified with GCC 14):
```cpp
#include <iostream>

int main() {
    auto fib = [](this auto&& self, int n) -> long {   // C++23
        return n < 2 ? n : self(n - 1) + self(n - 2);
    };
    std::cout << fib(20) << '\n';
}
```
- Output: `6765`.

### QUICK_REFERENCE: Cheat Sheet

#### Capture decision table
| Situation | Capture |
|---|---|
| Lambda runs immediately (algorithm, IIFE) | `[&]` is fine |
| Lambda is stored, returned or sent to another thread | Explicit by-value captures or init-captures |
| Move-only resource into the closure | `[p = std::move(p)]` (C++14) |
| Need one member, object may die | `[v = member_]` |
| Need the whole object, object may die | `[*this]` (C++17) |
| Object is `shared_ptr`-owned, callback may fire late | `[w = weak_from_this()]`, then `lock()` |
| Forward a pack into the closure | `[...a = std::forward<A>(a)]` (C++20) |

#### Closure type facts
| Property | Captureless | With captures |
|---|---|---|
| Converts to function pointer | ✅ | ❌ |
| Default-constructible | ✅ (C++20) | ❌ |
| Copy-assignable | ✅ (C++20) | ❌ |
| Copy-constructible | ✅ | Only if all captures are |
| `sizeof` (GCC 11 x86-64) | 1 | Sum of members (+ padding) |
| Same type as an identical lambda | ❌ | ❌ |

#### Constness
| Code | Compiles? |
|---|---|
| `[x] { ++x; }` | ❌ (call operator is const) |
| `[x]() mutable { ++x; }` | ✅ (modifies the copy) |
| `[&x] { ++x; }` | ✅ (modifies the original) |
| `const int c; [c]() mutable { ++c; }` | ❌ (member is `const int`) |
| `const int c; [c = c]() mutable { ++c; }` | ✅ (init-capture deduces `int`) |

#### Interview one-liners
| Question | Answer |
|---|---|
| What is a lambda? | An expression that creates an object of a unique unnamed class with `operator()` |
| When are values captured? | When the lambda expression is evaluated |
| Why `mutable`? | `operator()` is const by default; `mutable` lets the closure change its own copies |
| Does `[=]` copy members? | No, it captures `this` (deprecated implicitly in C++20); use `[*this]` or init-capture |
| Are globals captured? | No, never; the body reads the current value |
| Capturing lambda to function pointer? | Not possible; use a template or `std::function` |
| Move into a lambda? | Init-capture `[p = std::move(p)]` (C++14) |
| Is a closure copyable? | Only if all its captures are |
| Recursive lambda? | `std::function`, self-passing `auto&&`, or deducing `this` (C++23) |
| Why are lambdas fast with algorithms? | Unique type and visible body: the call inlines |
| Generic lambda? | `auto` parameter, call operator is a template (C++14); `[]<class T>` in C++20 |
