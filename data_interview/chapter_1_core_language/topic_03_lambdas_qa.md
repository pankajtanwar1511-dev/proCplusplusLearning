## TOPIC: Lambdas, Captures and Closures

### INTERVIEW_QA: Interview Questions with Detailed Answers

#### Q1: What is a lambda in C++? What are the closure type and the closure object?
**Difficulty:** #beginner
**Category:** #lambdas #language
**Concepts:** #closure_type #closure_object #operator_call

**Answer:**
A lambda expression makes the compiler generate a unique unnamed class (the closure type) whose `operator()` is the lambda body, and evaluating the expression creates one object of that class (the closure object). Captured variables become data members of that object.

**Explanation:**
- `[x](int a) { return a + x; }` is roughly `struct Unnamed { int x; int operator()(int a) const { return a + x; } };` plus an object constructed with the current `x`.
- `operator()` is `const` unless the lambda is `mutable`.
- Each lambda expression has its own type; you can only name it via `auto`, `decltype` or a template parameter.
- The closure is a normal object: it lives on the stack (or wherever you store it), can be copied, moved and returned.
- ❌ Common wrong answer: "A lambda is an anonymous function." Only a captureless lambda behaves like a function (it converts to a function pointer); in general it is an object with state.
- ✅ What a strong answer adds: because the type is unique and the body visible, passing a lambda to a template (e.g. `std::sort`) lets the compiler inline the call; that is why lambdas often beat function pointers.

**Key takeaway:** Lambda = compiler-written functor class + one object of it.

---

#### Q2: What is the difference between capturing by value and by reference, and when are captures taken?
**Difficulty:** #beginner
**Category:** #lambdas
**Concepts:** #capture_by_value #capture_by_reference #dangling

**Answer:**
By value copies the variable into the closure when the lambda expression is evaluated; later changes to the original are not seen. By reference stores a reference to the original, so the lambda sees later changes and becomes dangling if the variable dies first.

**Explanation:**
```cpp
#include <iostream>

int main() {
    int threshold = 5;
    auto byValue = [threshold](int v) { return v > threshold; };
    auto byRef   = [&threshold](int v) { return v > threshold; };
    threshold = 100;
    std::cout << byValue(50) << ' ' << byRef(50) << '\n';   // 1 0
}
```
- Choose by value for small data and for any lambda that is stored, returned or sent to another thread.
- Choose by reference for large objects when the lambda is used immediately within the variable's scope (algorithms).
- `[=]` and `[&]` capture only the variables the body actually uses.
- ❌ Common wrong answer: "By value reads the variable when the lambda runs." The copy is made once, at creation.
- ✅ What a strong answer adds: the risk with references is lifetime, not performance; a copied `int` is as cheap as a pointer and cannot dangle.

**Key takeaway:** Capture time is creation time; reference captures must not outlive their variables.

---

#### Q3: Why is a lambda's `operator()` const by default, and what exactly does `mutable` change?
**Difficulty:** #beginner
**Category:** #lambdas
**Concepts:** #mutable #const_call_operator #closure_state

**Answer:**
Calling a function object normally should not change it, so by-value captures are read-only inside the body. `mutable` makes `operator()` non-const, which lets the body modify the closure's own copies; the original variables are never affected.

**Explanation:**
- `[x] { ++x; }` fails: "increment of read-only variable 'x'".
- `[x]() mutable { return ++x; }` returns 11, 12, 13 on successive calls of the same closure (starting from 10); the outer `x` stays 10.
- By-reference captures can be modified without `mutable`; the reference member itself is not changed, only the referred-to object.
- A `const` variable captured by value stays `const` even in a `mutable` lambda; an init-capture `[c = c]` deduces a non-const copy.
- A `mutable` lambda cannot be invoked through a const reference to it (non-const `operator()`).
- ❌ Common wrong answer: "`mutable` lets the lambda change the captured variable." It changes the closure's copy.
- ✅ What a strong answer adds: moving a by-value capture out (`std::move(buf)`) also needs `mutable`; otherwise it silently copies (see Memory & Ownership, topic 03).

**Key takeaway:** `mutable` removes `const` from the call operator, not from the captured variables' declared types.

---

#### Q4: Inside a member function, what does `[=]` capture? Why was this deprecated in C++20?
**Difficulty:** #intermediate
**Category:** #lambdas #object_lifetime
**Concepts:** #this_capture #star_this #dangling

**Answer:**
It captures the `this` pointer, not copies of the members. Member accesses go through the pointer, so a stored lambda that outlives the object reads a dead object. C++20 deprecates the implicit `this` capture by `[=]` because it looks like "copy everything" but behaves like "reference the object".

**Explanation:**
- `[=] { return value_; }` means `[this] { return this->value_; }`.
- GCC 11 with `-std=c++20` warns: "implicit capture of 'this' via '[=]' is deprecated in C++20".
- Alternatives:
  - `[=, this]` (C++20): same behaviour, but visible.
  - `[*this]` (C++17): copies the whole object; safe after the original dies but sees a snapshot.
  - `[v = value_]`: copy only what you need (usually the best choice).
- ❌ Common wrong answer: "`[=]` copies all members, so it's safe." That is exactly the misconception the deprecation targets.
- ✅ What a strong answer adds: ASan reports such bugs as `stack-use-after-scope` or `heap-use-after-free`; for shared-owned objects use `weak_from_this()` and `lock()` in callbacks.

**Key takeaway:** `[=]` in a member function captures `this` by value, which means the object by reference.

---

#### Q5: How do you move a `std::unique_ptr` (or any move-only object) into a lambda?
**Difficulty:** #intermediate
**Category:** #lambdas #move_semantics
**Concepts:** #init_capture #move_only_closure

**Answer:**
Use a C++14 init-capture: `[p = std::move(ptr)] { use(*p); }`. The closure member `p` is move-constructed from `ptr` when the lambda is created, and the closure itself becomes move-only.

**Explanation:**
```cpp
#include <iostream>
#include <memory>
#include <utility>

int main() {
    auto data = std::make_unique<int>(7);
    auto job = [d = std::move(data)] { return ++*d; };   // no mutable needed
    std::cout << job() << ' ' << (data == nullptr) << '\n';   // 8 1
}
```
- The move happens at closure construction, not at the call.
- The closure is not copyable: `auto copy = job;` fails; `auto moved = std::move(job);` works.
- It cannot be stored in `std::function` (requires copyable targets); use C++23 `std::move_only_function` or a template parameter (see topic 04).
- In C++11, the workarounds were `std::bind` with a moved argument or wrapping the resource in a `shared_ptr`.
- ❌ Common wrong answer: "`[std::move(ptr)]`" is not valid syntax; or "`[&ptr]` and move later", which moves from a possibly dead variable.
- ✅ What a strong answer adds: `++*d` modifies the pointee, not the member `d`, so no `mutable` is needed; `d.reset()` or `std::move(d)` inside the body would need `mutable`.

**Key takeaway:** Init-capture is how ownership enters a closure; the closure inherits the move-only property.

---

#### Q6: Can a lambda be converted to a plain function pointer?
**Difficulty:** #intermediate
**Category:** #lambdas #interop
**Concepts:** #function_pointer_conversion #captureless #c_callbacks

**Answer:**
Only if it captures nothing. A captureless lambda has an implicit conversion to a pointer to a function with the same signature; a capturing lambda has no such conversion because a function pointer has nowhere to store the captured state.

**Explanation:**
- `int (*fp)(int) = [](int a) { return a * 2; };` compiles.
- `int (*fp)(int) = [k](int a) { return a * k; };` fails: "cannot convert ... in initialization".
- Unary `+` forces the conversion: `auto fp = +[](int a) { return a; };` gives `int(*)(int)`.
- C APIs that need context usually take a `void* user_data`: pass a captureless lambda as the callback and the state through `user_data`.
- Generic captureless lambdas convert to pointers to any matching instantiation: `int (*g)(int) = [](auto x) { return x; };`.
- ❌ Common wrong answer: "All lambdas are function pointers under the hood."
- ✅ What a strong answer adds: the conversion function is `constexpr` (C++17) and `noexcept`; the pointer is `noexcept`-qualified if the lambda is (C++17 type system).

**Key takeaway:** No captures, function pointer allowed; any capture, use a template or a type-erasing wrapper.

---

#### Q7: What is a generic lambda, and what does a C++20 template lambda add?
**Difficulty:** #intermediate
**Category:** #lambdas #templates
**Concepts:** #generic_lambda #template_lambda #auto_parameters

**Answer:**
A generic lambda (C++14) has `auto` parameters, which makes its `operator()` a member function template; each argument type instantiates a new call operator. A template lambda (C++20) uses an explicit template parameter list `[]<class T>(...)`, so the body can name `T`, constrain the parameter shape, and use concepts.

**Explanation:**
- `[](auto x) { return x + x; }` works for `int`, `double`, `std::string`.
- `[]<class T>(const std::vector<T>& v)` accepts only vectors and knows the element type without `typename std::decay_t<decltype(v)>::value_type` noise.
- `[]<std::integral T>(T x)` rejects `double` with a constraint error.
- `auto&&` parameters are forwarding references; forward with `std::forward<decltype(x)>(x)` (see topic 02).
- Explicit template arguments are awkward: `f.template operator()<int>()`.
- ❌ Common wrong answer: "A generic lambda uses type erasure / `std::any`." It is an ordinary template, resolved at compile time.
- ✅ What a strong answer adds: a generic captureless lambda still converts to a function pointer, e.g. `int(*)(int)`, by instantiating for that signature.

**Key takeaway:** `auto` parameter means templated call operator; `[]<class T>` gives you the name and the constraints.

---

#### Q8: Is a lambda passed to `std::sort` slower than a function pointer or a `std::function`?
**Difficulty:** #intermediate
**Category:** #lambdas #performance
**Concepts:** #inlining #type_erasure #function_pointer

**Answer:**
No, usually faster. `std::sort` is a template; with a lambda the comparator type is a unique class whose body is visible, so the compiler can inline the comparison. A function pointer or a `std::function` is called indirectly and is rarely inlined unless the optimizer can prove the target.

**Explanation:**
| Comparator | Call | Typical inlining |
|---|---|---|
| Lambda / functor | Direct call to a known `operator()` | Yes |
| Function pointer | Indirect call through a pointer | Only if constant-propagated |
| `std::function` | Indirect call through type-erased invoker | Rarely |
- The difference matters in hot loops (millions of comparisons), not for a one-off call.
- The lambda's closure object is passed by value; for captureless lambdas it is an empty object.
- ❌ Common wrong answer: "Lambdas allocate on the heap, so they are slower." A closure is a plain object; only wrappers like `std::function` may allocate.
- ✅ What a strong answer adds: the same reasoning explains why `template<class F> void run(F f)` beats `void run(std::function<void()>)` in hot paths (see topic 04).

**Key takeaway:** Unique type plus visible body equals inlinable call.

---

#### Q9: How do you write a recursive lambda?
**Difficulty:** #advanced
**Category:** #lambdas
**Concepts:** #recursion #deducing_this #std_function

**Answer:**
A lambda cannot refer to its own variable while it is being initialized (`auto` is not deduced yet). Options: store it in a `std::function` and capture that by reference, pass the lambda to itself as an `auto&&` parameter (C++14), or use C++23 deducing this: `[](this auto&& self, int n) { ... self(n - 1); }`.

**Explanation:**
- `auto f = [&f](int n) { ... f(n - 1); };` fails: "use of 'f' before deduction of 'auto'".
- `std::function` version: works, but every recursive call goes through type erasure; copying the `std::function` and destroying the original leaves the copy with a dangling self-reference.
- Self-passing version: `fib(fib, 20)`; fully inlinable, but the call site is ugly.
- Deducing this (C++23, GCC 14): `self` is the closure itself, so `self(n - 1)` reads naturally.
- ❌ Common wrong answer: "Capture it by reference in `[&]`." Same error: the name is not usable yet.
- ✅ What a strong answer adds: for deep recursion, a named function or an explicit stack may be clearer than any lambda trick.

**Key takeaway:** `std::function` (simple, slower), `auto&& self` (fast, ugly), `this auto&& self` (C++23, best).

---

#### Q10: Is a closure copyable, assignable and default-constructible?
**Difficulty:** #advanced
**Category:** #lambdas #type_traits
**Concepts:** #closure_properties #default_constructible #copy_assignment

**Answer:**
A closure is copyable and movable if all its captures are. Closures with captures have a deleted copy assignment and no default constructor. Since C++20 captureless closures are default-constructible and assignable.

**Explanation:**
```cpp
#include <iostream>
#include <type_traits>

int main() {
    int k = 1;
    auto none = [] {};
    auto some = [k] { return k; };
    std::cout << std::is_default_constructible_v<decltype(none)>
              << std::is_copy_assignable_v<decltype(none)>
              << std::is_default_constructible_v<decltype(some)>
              << std::is_copy_assignable_v<decltype(some)> << '\n';   // 1100 in C++20
}
```
- Capturing a `unique_ptr` makes the closure move-only.
- Practical consequence of default construction: `std::set<int, decltype(cmp)> s;` or `std::unique_ptr<FILE, decltype(closer)> p(fopen(...));` work in C++20 without passing the lambda object.
- Practical consequence of deleted assignment: a class holding a capturing lambda as a member loses its copy assignment.
- ❌ Common wrong answer: "Closures behave like any struct with those members." Close, but copy assignment is deleted even when every member is assignable.
- ✅ What a strong answer adds: to store a reassignable callback member, use `std::function` (or a function pointer for captureless).

**Key takeaway:** Copy follows the captures; assignment and default construction exist only for captureless closures (C++20).

---

#### Q11: A class registers `[this] { handle(); }` with a timer. What can go wrong, and how do you fix it?
**Difficulty:** #advanced
**Category:** #lambdas #object_lifetime #design
**Concepts:** #async_callback #weak_from_this #cancellation

**Answer:**
If the object is destroyed before the timer fires, the callback calls `handle()` on a dead object (use-after-free, UB). Fix it by cancelling pending callbacks in the destructor, or, for `shared_ptr`-owned objects, capture `weak_from_this()` and check `lock()`, or capture `shared_from_this()` to keep the object alive.

**Explanation:**
- `[this]` captures a raw pointer: no ownership, no liveness check.
- Fix options:
  - **Cancellation**: the destructor unregisters callbacks (and waits for any in-flight call on other threads).
  - **Weak capture**: `[w = weak_from_this()] { if (auto self = w.lock()) self->handle(); }`; the callback becomes a no-op after destruction.
  - **Strong capture**: `[self = shared_from_this()] { self->handle(); }`; lifetime extends until the callback runs, but a callback stored in the object itself forms a cycle (see Memory & Ownership, topic 09).
- `shared_from_this()` in the constructor throws `bad_weak_ptr` (C++17): no owner exists yet.
- ❌ Common wrong answer: "Use `[*this]`." It copies the object, so `handle()` runs on a stale copy, which is often not what the timer should do.
- ✅ What a strong answer adds: in multi-threaded code, cancellation needs synchronization with a callback that might be running right now (see Concurrency, topic 01).

**Key takeaway:** A stored `[this]` is a raw pointer; pair it with cancellation or a weak/strong owner.

---

#### Q12: Are global and `static` variables captured by `[=]`?
**Difficulty:** #intermediate
**Category:** #lambdas
**Concepts:** #static_storage #capture_rules #odr_use

**Answer:**
No. Only variables with automatic storage duration are captured. Globals, namespace-scope variables and static locals are used directly, so the lambda sees their value at call time, and an empty `[]` can use them too.

**Explanation:**
```cpp
#include <iostream>

int counter = 0;

int main() {
    static int base = 10;
    auto f = [=] { return base + counter; };
    base = 20;
    counter = 5;
    std::cout << f() << '\n';   // 25, not 10
}
```
- To freeze the value, use an init-capture: `[b = base] { return b; }`.
- A thread-safety consequence: two threads calling such a lambda share the global, so "captured by value" offers no isolation.
- Constant locals (`const int n = 3;`) can be read without capture when they are not odr-used.
- ❌ Common wrong answer: "`[=]` copies everything the lambda uses."
- ✅ What a strong answer adds: `[&]` with no automatic variables used captures nothing as well, and such a lambda still converts to a function pointer.

**Key takeaway:** Captures are only for locals; statics and globals are always live references.

---

#### Q13: What is an IIFE and why is it used in C++?
**Difficulty:** #intermediate
**Category:** #lambdas #idioms
**Concepts:** #iife #const_initialization

**Answer:**
An immediately invoked function expression: a lambda defined and called in one expression, `const auto x = [&] { ... }();`. It lets you initialize a `const` (or a reference) with logic that needs statements, such as branches, loops or try/catch.

**Explanation:**
- Without it: declare a mutable variable, assign in branches, and hope nobody modifies it later.
- With it: the variable is `const`, initialized exactly once, and the logic is scoped.
- `[&]` is fine here: the lambda runs immediately, nothing can dangle.
- Useful in constructors' member initializer lists to compute complex initial values.
- Cost: the compiler typically inlines it; usually no runtime overhead at `-O2`.
- ❌ Common wrong answer: forgetting the trailing `()`, which makes `x` the closure instead of the result (`auto` deduces the closure type).
- ✅ What a strong answer adds: `std::invoke([&] { ... })` is a more visible spelling some codebases prefer.

**Key takeaway:** IIFE turns multi-statement initialization into a single `const` initialization.

---

#### Q14: Can lambdas be used at compile time?
**Difficulty:** #intermediate
**Category:** #lambdas #constexpr
**Concepts:** #constexpr_lambda #consteval #static_assert

**Answer:**
Yes. Since C++17 a lambda's call operator is implicitly `constexpr` when its body meets the `constexpr` rules, and you may mark it `constexpr` explicitly. C++20 adds `consteval` lambdas, which can only be called at compile time.

**Explanation:**
- `constexpr auto sq = [](int x) { return x * x; }; static_assert(sq(4) == 16);` compiles in C++17.
- An implicit-constexpr lambda whose body is not eligible is simply a runtime lambda. Before C++23, an explicit `constexpr` one that can never be constant-evaluated is ill-formed, no diagnostic required (C++23 P2448 lifted that rule; GCC 11 accepts `[](int x) constexpr { std::printf("%d", x); return x; }` silently); calling it inside `static_assert` is what fails.
- Captures of constant values are allowed: `constexpr int k = 3; constexpr auto f = [k](int x) { return x * k; };`.
- The conversion of a captureless lambda to a function pointer is `constexpr` too.
- ❌ Common wrong answer: "Lambdas are runtime-only objects."
- ✅ What a strong answer adds: constexpr rules themselves (what is allowed in a constant expression) are covered in STL & Templates, topic 12.

**Key takeaway:** Lambdas are implicitly constexpr since C++17; `consteval` lambdas exist since C++20.

---

#### Q15: What is `sizeof` a lambda?
**Difficulty:** #intermediate
**Category:** #lambdas #object_model
**Concepts:** #closure_size #empty_class

**Answer:**
It is the size of the closure class: a captureless lambda is an empty class (size 1), and a capturing lambda is the size of its captured members plus padding. The layout is unspecified; reference captures are usually stored as pointers.

**Explanation:**
- GCC 11, x86-64: `sizeof([]{})` is 1, `[x]` with an `int` is 4, `[&x, &y]` is 16 (two pointers).
- Capturing a big object by value copies it into the closure: `[bigArray]` can make a closure kilobytes large, which matters when it is copied or stored in `std::function` (beyond the small buffer, it allocates).
- Empty closures passed as template arguments cost nothing at runtime; `[[no_unique_address]]` or empty-base optimization can make stored empty closures take zero bytes in a class.
- ❌ Common wrong answer: "A lambda is always the size of a pointer."
- ✅ What a strong answer adds: capturing many references is not "free": each is typically 8 bytes, and capturing one reference to a struct can be smaller than capturing its members.

**Key takeaway:** A closure is as big as what it captures; layout is implementation-specific.

---

#### Q16: How can a lambda be used as the comparator type of a `std::set` without passing it to the constructor?
**Difficulty:** #advanced
**Category:** #lambdas #cpp20
**Concepts:** #unevaluated_lambda #default_constructible #decltype

**Answer:**
In C++20 captureless lambdas are default-constructible and may appear in unevaluated contexts, so `std::set<int, decltype([](int a, int b) { return a > b; })> s;` works: the set default-constructs its comparator. In C++17 you had to write `std::set<int, decltype(cmp)> s(cmp);`.

**Explanation:**
```cpp
#include <iostream>
#include <set>

int main() {
    std::set<int, decltype([](int a, int b) { return a > b; })> s{4, 9, 1};  // C++20
    for (int v : s) std::cout << v << ' ';
    std::cout << '\n';   // 9 4 1
}
```
- The same trick gives zero-size deleters: `std::unique_ptr<FILE, decltype([](FILE* f) { std::fclose(f); })>`.
- Capturing lambdas still need the object passed in (they are not default-constructible).
- Caution: each `decltype([]{})` is a new type. In a header included by two TUs, the type is the same only under special ODR rules; avoid it in public interfaces where two spellings must match.
- ❌ Common wrong answer: "Use `decltype(lambda)` in C++17 and it works the same." It compiles, but constructing the set without the comparator object fails before C++20.
- ✅ What a strong answer adds: `std::greater<>` is often simpler; the lambda form shines for custom keys.

**Key takeaway:** C++20 made captureless lambdas usable as plain policy types.

---
