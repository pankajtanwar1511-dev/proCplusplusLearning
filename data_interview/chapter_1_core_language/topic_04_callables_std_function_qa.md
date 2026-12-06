## TOPIC: std::function, Function Pointers and Invoke

### INTERVIEW_QA: Interview Questions with Detailed Answers

#### Q1: What is `std::function`, and how does it store callables of different types?
**Difficulty:** #beginner
**Category:** #callables #type_erasure
**Concepts:** #std_function #type_erasure #signature

**Answer:**
`std::function<R(Args...)>` is an owning, copyable wrapper that can hold any copy-constructible callable invocable with `Args...` and returning something convertible to `R`. It uses type erasure: the concrete type is hidden behind a fixed interface (invoke, copy, move, destroy) chosen when the target is assigned.

**Explanation:**
- One `std::function<void(int)>` type can hold a function pointer, a lambda with captures, a functor or a `bind_front` result.
- The object stores the target (in an internal buffer or on the heap) plus pointers to type-specific helper functions generated for that target type.
- Why not just `void*` and a function pointer:
  - The wrapper must copy the target when it is copied (needs the target's copy constructor).
  - It must destroy it (needs the destructor) and call it with the right signature.
  - A lambda's state is an object, not a function address.
- ❌ Common wrong answer: "It's a smart function pointer." A function pointer has no state and cannot hold a capturing lambda.
- ✅ What a strong answer adds: the price of uniformity: an indirect call on every invocation, possible heap allocation on construction and copy, and no inlining in most cases.

**Key takeaway:** `std::function` = owning type erasure for "anything callable with this signature".

---

#### Q2: Compare a function pointer, a functor, a lambda, a template parameter and `std::function` as callback mechanisms.
**Difficulty:** #intermediate
**Category:** #callables #performance #design
**Concepts:** #inlining #indirect_call #type_erasure

**Answer:**
Function pointers are stateless and called indirectly. Functors and lambdas carry state and have a concrete type, so through a template parameter the call can be inlined. `std::function` can hold any of them behind one type, which makes it storable and swappable at runtime at the cost of an indirect call and possible allocation.

**Explanation:**
| Mechanism | State | Inlinable | Storable in a non-template member | Allocation |
|---|---|---|---|---|
| Function pointer | No | Only if target is provable | Yes | Never |
| Functor / lambda via template `F` | Yes | Yes | Only as `F` (template class) | Never |
| `std::function` | Yes | Rarely | Yes | Possible |
| `std::function_ref` (C++26) | Refers to caller's | Rarely | Should not be stored | Never |
- Hot loops (comparators, per-element visitors): template parameter.
- Callbacks registered once and called later: `std::function` (or `move_only_function`).
- C interop: function pointer with a `void*` context.
- ❌ Common wrong answer: "`std::function` is always slow and should never be used." Its call overhead is typically a few nanoseconds (an indirect call); the problem is constructing or copying it in hot paths and losing inlining.
- ✅ What a strong answer adds: templates trade compile time and code size (one instantiation per callable type) for speed.

**Key takeaway:** Templates for speed at the call site, `std::function` for storage and runtime flexibility.

---

#### Q3: Does `std::function` always allocate on the heap?
**Difficulty:** #intermediate
**Category:** #callables #performance
**Concepts:** #small_buffer_optimization #allocation #implementation_defined

**Answer:**
No. Implementations use a small buffer optimization: small targets live inside the `std::function` object. What counts as small is implementation-defined. In libstdc++ (GCC 11) the target must be at most 16 bytes and also trivially copyable; otherwise it is heap-allocated.

**Explanation:**
- Measured on GCC 11, x86-64 (counting `operator new` calls), `sizeof(std::function<void()>)` is 32:
  - Function pointer, captureless lambda, lambda capturing two `long`s: 0 allocations.
  - Lambda capturing three `long`s: 1 allocation.
  - Lambda capturing a `std::shared_ptr` (16 bytes): 1 allocation, because it is not trivially copyable.
- libc++ and MSVC use different buffer sizes and rules.
- The standard specifies that constructing from a function pointer or a `reference_wrapper` throws nothing (so no allocation in practice), and only recommends avoiding allocation for other small callables.
- Copying a `std::function` copies the target, which may allocate again.
- ❌ Common wrong answer: "Anything smaller than the buffer is stored inline." On libstdc++ a 16-byte `shared_ptr` capture still allocates.
- ✅ What a strong answer adds: if allocation matters, measure with a counting allocator or a heap profiler, wrap big state in `std::ref`/pointer captures, or avoid `std::function` in that path.

**Key takeaway:** SBO exists, but the size and type rules are implementation-defined; never assume "no allocation".

---

#### Q4: What happens when you call a default-constructed `std::function`?
**Difficulty:** #beginner
**Category:** #callables #error_handling
**Concepts:** #bad_function_call #empty_state

**Answer:**
It throws `std::bad_function_call`. Calling an empty `std::function` is well defined; it is not undefined behaviour. Check `if (f)` before calling when emptiness is possible.

**Explanation:**
- Empty states: default-constructed, assigned `nullptr`, constructed from a null function pointer or null member pointer.
- `std::function` compares equal to `nullptr` when empty: `f == nullptr`.
- In `-fno-exceptions` builds the program still ends: with GCC 11 the out-of-line libstdc++ code throws and nothing can catch it, so `std::terminate` aborts ("terminate called after throwing an instance of 'std::bad_function_call'").
- `std::move_only_function` (C++23) differs: calling an empty one is UB, so the check is mandatory there.
- ❌ Common wrong answer: "It's a null pointer call, so it crashes / UB."
- ✅ What a strong answer adds: design the API so the empty state cannot occur (require the callback in the constructor), or default it to a no-op lambda.

**Key takeaway:** Empty `std::function` call: exception, not UB; empty `move_only_function` call: UB.

---

#### Q5: If you copy a `std::function` that holds a stateful lambda, do the copies share state?
**Difficulty:** #intermediate
**Category:** #callables #value_semantics
**Concepts:** #copy_semantics #mutable_lambda

**Answer:**
No. Copying a `std::function` copies the stored callable, so each copy has its own independent state.

**Explanation:**
```cpp
#include <functional>
#include <iostream>

int main() {
    std::function<int()> f = [n = 10]() mutable { return ++n; };
    std::function<int()> g = f;
    std::cout << f() << ' ';
    std::cout << g() << ' ';
    std::cout << f() << '\n';   // 11 11 12
}
```
- Hidden copies happen when you pass `std::function` by value, push it into a container, or capture it in another lambda.
- To share state, capture a `std::shared_ptr<State>` or a reference to an object that outlives all copies.
- ❌ Common wrong answer: "They share the lambda like `shared_ptr` shares an object."
- ✅ What a strong answer adds: copying is also a cost: a large target means one allocation per copy; pass by `const&` when only calling, or by value plus `std::move` when storing.

**Key takeaway:** `std::function` has value semantics: copy means independent callable.

---

#### Q6: What is the state of a `std::function` after it has been moved from?
**Difficulty:** #intermediate
**Category:** #callables #move_semantics
**Concepts:** #moved_from_state #valid_but_unspecified

**Answer:**
The standard says the source is left in a valid but unspecified state. libstdc++ (GCC 11) leaves it empty, so calling it throws `bad_function_call`, but portable code must not rely on that: assign to it or destroy it before using it again.

**Explanation:**
```cpp
#include <functional>
#include <iostream>
#include <utility>

int main() {
    std::function<int()> f = [] { return 1; };
    auto g = std::move(f);
    std::cout << std::boolalpha << static_cast<bool>(f) << ' ' << g() << '\n';
    // libstdc++: false 1
}
```
- Valid operations on the moved-from object: destroy it, assign to it, test it with `operator bool`.
- `f = nullptr;` puts it into a well-defined empty state.
- ❌ Common wrong answer: "The standard guarantees it is empty." Several popular answers say this; the wording only guarantees validity.
- ✅ What a strong answer adds: the same rule applies to most standard types; exceptions with specified moved-from states include `unique_ptr`, `shared_ptr` (null) and `std::thread` (not joinable).

**Key takeaway:** Moved-from `std::function`: valid but unspecified; reset before reuse.

---

#### Q7: Why can't a lambda that captures a `std::unique_ptr` be stored in `std::function`, and what are the alternatives?
**Difficulty:** #intermediate
**Category:** #callables #move_semantics
**Concepts:** #move_only #move_only_function #copy_constructible

**Answer:**
`std::function` is copyable, so it requires a copy-constructible target, and a closure owning a `unique_ptr` is move-only. It is a hard compile error even in C++20. Use C++23 `std::move_only_function`, keep the concrete closure type via a template or `auto`, or capture a `shared_ptr` instead.

**Explanation:**
- GCC 11 error: "static assertion failed: std::function target must be copy-constructible".
- Moving the lambda in (`std::function<void()> f = std::move(task);`) does not help: the requirement comes from `std::function`'s own copy constructor.
- `std::move_only_function<void()>` (C++23) accepts it; it is the right type for task queues (`std::vector<std::move_only_function<void()>>`).
- Wrapping the resource in a `shared_ptr` works in C++11, at the cost of shared ownership and an atomic reference count.
- ❌ Common wrong answer: "This was fixed in C++17." It was never fixed for `std::function`; a new type was added.
- ✅ What a strong answer adds: `move_only_function` also lets the signature carry `const` and `noexcept`, and calling an empty one is UB.

**Key takeaway:** Move-only callables need `std::move_only_function` (C++23), not `std::function`.

---

#### Q8: What does `std::invoke` do and why do generic libraries use it?
**Difficulty:** #intermediate
**Category:** #callables #generic_programming
**Concepts:** #std_invoke #member_pointers #std_apply

**Answer:**
`std::invoke(f, args...)` (C++17) calls any callable with uniform syntax: normal callables as `f(args...)`, member function pointers as `(obj.*f)(rest...)` (also through pointers, smart pointers and `reference_wrapper`), and data member pointers as `obj.*f`. Generic code uses it so users can pass member pointers as callbacks.

**Explanation:**
```cpp
#include <functional>
#include <iostream>
#include <memory>
#include <tuple>

struct Account {
    int balance = 100;
    int deposit(int amount) { return balance += amount; }
};

int main() {
    Account acc;
    auto ptr = std::make_unique<Account>();
    std::cout << std::invoke(&Account::deposit, acc, 5) << ' '
              << std::invoke(&Account::deposit, ptr, 7) << ' '
              << std::invoke(&Account::balance, acc) << '\n';   // 105 107 105
    std::cout << std::apply([](int a, int b) { return a * b; },
                            std::tuple{6, 7}) << '\n';          // 42
}
```
- `std::apply(f, tuple)` expands a tuple into arguments (built on `std::invoke`).
- Companion traits: `std::is_invocable_v`, `std::invoke_result_t`; C++23 adds `std::invoke_r<R>`.
- `std::thread`, `std::async`, `std::bind`, `std::function` all use INVOKE semantics, which is why `std::thread t(&Worker::run, &w);` works.
- ❌ Common wrong answer: "It's the same as calling `f(args...)`." Not for member pointers.
- ✅ What a strong answer adds: `std::invoke` is `constexpr` since C++20.

**Key takeaway:** `std::invoke` is the one call syntax that works for every callable kind.

---

#### Q9: How do pointers to member functions work, and what is special about them?
**Difficulty:** #advanced
**Category:** #callables #object_model
**Concepts:** #pointer_to_member #virtual_dispatch #abi

**Answer:**
A pointer to member function identifies a member function without an object; it is called with `(obj.*pmf)(args)` or `(ptr->*pmf)(args)`. It is not a plain address: it can refer to a virtual function (and then dispatches virtually) and may carry a `this` adjustment for multiple inheritance, so it is often larger than a normal pointer.

**Explanation:**
- Syntax: `void (Logger::*pmf)(const std::string&) = &Logger::write;`, const members: `int (Shape::*)() const`.
- The parentheses in `(obj.*pmf)(x)` are mandatory; without them GCC reports "must use '.*' or '->*' to call pointer-to-member function".
- Size is implementation-specific: 16 bytes on GCC/Clang (Itanium ABI), typically 8 to 24 bytes on MSVC depending on the inheritance model.
- Pointer to virtual function: calling through a `Base&` that refers to a `Derived` runs `Derived`'s override.
- Cannot be converted to `void*` or a normal function pointer.
- Use cases: command tables (`std::map<std::string, void (Shell::*)()>`), generic "call this member on each object" utilities (`std::mem_fn`, ranges projections `std::ranges::sort(v, {}, &Person::age)`).
- ❌ Common wrong answer: "It's the address of the function's code." Not for virtual functions or with multiple inheritance.
- ✅ What a strong answer adds: pointers to data members are offsets; they are what range projections use.

**Key takeaway:** Member pointers need an object, keep virtual dispatch, and are ABI-specific in size.

---

#### Q10: Why do modern guidelines prefer lambdas over `std::bind`?
**Difficulty:** #intermediate
**Category:** #callables #modern_cpp
**Concepts:** #std_bind #std_ref #bind_front

**Answer:**
`std::bind` copies bound arguments silently, ignores extra call arguments, cannot bind overloaded functions without casts, evaluates nested binds surprisingly, and is harder to read and to optimize. A lambda states captures and parameters explicitly and inlines well.

**Explanation:**
- `std::bind(addOne, counter)()` increments a copy stored in the bind object; `std::ref(counter)` is needed to bind by reference.
- `std::bind(f, _1)(1, 2, 3)` compiles and drops `2` and `3`.
- Before C++14, `std::bind` was the only way to move an object into a callable; init-capture removed that reason.
- `std::bind_front(f, args...)` (C++20) remains useful for "fix the first arguments", including member functions: `std::bind_front(&Audit::record, &audit)`.
- ❌ Common wrong answer: "`std::bind` is faster because it is a library facility."
- ✅ What a strong answer adds: `std::ref` / `std::cref` are still needed with `std::thread` and `std::make_pair`/`std::make_tuple` when you want references.

**Key takeaway:** Write a lambda; reach for `bind_front` for simple partial application.

---

#### Q11: How should a function accept a callable parameter: `F`, `F&&`, `const F&`, or `std::function`?
**Difficulty:** #advanced
**Category:** #callables #api_design
**Concepts:** #forwarding_reference #by_value #storage

**Answer:**
If the callable is called immediately, take a template `F&&` (or `F` by value for cheap stateless callables); this inlines and avoids copies. If it is stored, take `std::function` (or `std::move_only_function`) by value and move it into the member. Avoid `const F&` because it cannot call a non-const `operator()` (mutable lambdas).

**Explanation:**
| Signature | Copies | Mutable lambda | Notes |
|---|---|---|---|
| `template <class F> void run(F f)` | One per call | Works on a copy | Standard algorithm convention |
| `template <class F> void run(F&& f)` | None | Works on the original | Call as `f(x)`; `std::forward<F>(f)(x)` only for the last call |
| `template <class F> void run(const F& f)` | None | Does not compile | Rejects non-const `operator()` |
| `void run(std::function<void()> f)` | Conversion (may allocate) | Works on a copy | Use when storing |
- Constrain templates for readable errors: `template <std::invocable<int> F>`.
- C++26 `std::function_ref` gives a non-template, non-allocating parameter for immediate calls.
- ❌ Common wrong answer: "Always take `const std::function<...>&` to avoid copies." Passing a lambda still constructs a temporary `std::function` (possibly allocating).
- ✅ What a strong answer adds: if you forward an rvalue callable more than once, the first call may consume it; forward only on the final call.

**Key takeaway:** Immediate use: template `F&&`; storage: `std::function` by value plus move.

---

#### Q12: Why does `std::transform(v.begin(), v.end(), v.begin(), std::toupper)` or passing an overloaded function to a template fail or misbehave?
**Difficulty:** #intermediate
**Category:** #callables #templates
**Concepts:** #overload_set #addressable_functions #wrapping_lambda

**Answer:**
An overloaded name is an overload set, not an object, so template argument deduction cannot pick a type for `F` ("couldn't deduce template parameter" / "unresolved overloaded function type"). Wrap the call in a lambda, which selects the overload at the call site with the actual argument type.

**Explanation:**
- `std::toupper` has overloads in `<cctype>` and `<locale>`; with GCC 11 the `std::` version fails even with only `<cctype>`, `<algorithm>` and `<string>` included ("unresolved overloaded function type"); on other libraries it may compile. The global `::toupper` often compiles, which hides the next problem.
- Even when it compiles, `std::toupper(int)` has UB for negative `char` values: the lambda fixes that too:
  `[](unsigned char c) { return static_cast<char>(std::toupper(c)); }`.
- Taking the address of most standard library functions is unspecified (they are not "addressable functions"), another reason to wrap.
- For your own overloads: `static_cast<void (*)(int)>(log)` picks one explicitly.
- ❌ Common wrong answer: "Add the template argument: `transform<..., int(*)(int)>`." That works for the overload but still takes the address of a library function.
- ✅ What a strong answer adds: a generic lambda `[](auto&&... a) { return f(std::forward<decltype(a)>(a)...); }` lifts any overload set into an object.

**Key takeaway:** Pass objects, not overload sets: wrap names in lambdas.

---

#### Q13: Your event system stores callbacks as `std::function`. How do you implement unsubscribe?
**Difficulty:** #intermediate
**Category:** #callables #design
**Concepts:** #subscription_token #no_equality #lifetime

**Answer:**
`std::function` has no `operator==` (only comparison with `nullptr`), so you cannot find a callback by value. Return a token (an ID or an RAII subscription object) from `subscribe`, store callbacks in a map keyed by that ID, and erase by ID.

**Explanation:**
- Token design: `using SubId = std::uint64_t; std::unordered_map<SubId, std::function<void(Event)>>`.
- RAII variant: `subscribe` returns a `Subscription` whose destructor unsubscribes; the subscriber holds it as a member, so lifetime and registration match.
- `target<T>()` can recover a stored type, but two lambdas from different expressions have different types and identical lambdas from one expression cannot be distinguished.
- Re-entrancy: unsubscribing from inside a callback while iterating the map invalidates iterators; defer removals or iterate over a snapshot.
- ❌ Common wrong answer: "Compare `target_type()`." It only says what type is stored, not which instance.
- ✅ What a strong answer adds: callbacks capturing `this` must be unsubscribed before the object dies; the RAII token makes that automatic.

**Key takeaway:** Identify callbacks by token, not by comparing functions.

---

#### Q14: Sketch how you would implement a minimal `std::function`.
**Difficulty:** #advanced
**Category:** #callables #type_erasure #implementation
**Concepts:** #concept_model #virtual_dispatch #clone

**Answer:**
Use the concept/model pattern: an abstract base with virtual `call` and `clone`, a templated derived class that stores the concrete callable, and an owning pointer to the base in the wrapper. Copying the wrapper calls `clone`, which copies the concrete callable.

**Explanation:**
```cpp
#include <iostream>
#include <memory>
#include <utility>

template <class> class Function;

template <class R, class... A>
class Function<R(A...)> {
    struct Concept {
        virtual ~Concept() = default;
        virtual R call(A... a) = 0;
        virtual std::unique_ptr<Concept> clone() const = 0;
    };
    template <class F>
    struct Model : Concept {
        F f;
        explicit Model(F fn) : f(std::move(fn)) {}
        R call(A... a) override { return f(std::forward<A>(a)...); }
        std::unique_ptr<Concept> clone() const override {
            return std::make_unique<Model>(f);
        }
    };
    std::unique_ptr<Concept> p_;
public:
    Function() = default;
    template <class F>
    Function(F f) : p_(std::make_unique<Model<F>>(std::move(f))) {}
    Function(const Function& o) : p_(o.p_ ? o.p_->clone() : nullptr) {}
    Function(Function&&) noexcept = default;
    Function& operator=(Function o) noexcept { p_ = std::move(o.p_); return *this; }
    explicit operator bool() const { return p_ != nullptr; }
    R operator()(A... a) const { return p_->call(std::forward<A>(a)...); }
};

int main() {
    int base = 5;
    Function<int(int)> add = [base](int x) { return x + base; };
    Function<int(int)> copy = add;
    std::cout << add(1) << ' ' << copy(2) << ' ' << static_cast<bool>(Function<void()>{})
              << '\n';   // 6 7 0
}
```
- Real implementations avoid the virtual table (two function pointers instead) and add a small buffer to avoid the allocation for small targets.
- This sketch has the same const hole as `std::function`: `operator()` is `const` but calls a non-const `call`.
- A real version also throws `bad_function_call` on an empty call and constrains the constructor with `std::is_invocable_r_v`.
- ❌ Common wrong answer: storing a `void*` and a function pointer, with no way to copy or destroy the target.
- ✅ What a strong answer adds: the same concept/model pattern gives value-semantic polymorphism for your own interfaces (`any_shape`, `any_logger`).

**Key takeaway:** Type erasure = templated model behind a non-template interface, plus clone for copies.

---

#### Q15: A class has a `const std::function<int()>` member holding a `mutable` lambda, and two threads call it. Is that safe?
**Difficulty:** #advanced
**Category:** #callables #const_correctness #concurrency
**Concepts:** #const_hole #data_race #move_only_function

**Answer:**
No. `std::function::operator()` is `const`, but it invokes the stored target as non-const, so a `mutable` lambda's state changes on every call. Two threads calling it race on that state: undefined behaviour, even though everything looks `const`.

**Explanation:**
- `const std::function<int()> f = [n = 0]() mutable { return ++n; };` gives 1, 2, 3 on three calls.
- The library convention "const member functions are safe to call concurrently" does not hold here because the target is not const.
- Fixes:
  - Make the lambda stateless, or protect its state (atomic, mutex).
  - Use `std::move_only_function<int() const>` (C++23) or `std::copyable_function<int() const>` (C++26), which reject a `mutable` target at compile time.
- ❌ Common wrong answer: "It's const, so it's thread-safe."
- ✅ What a strong answer adds: data races and their tooling are covered in Concurrency, topic 02.

**Key takeaway:** `std::function`'s `const` call is shallow; constness of the target is not enforced.

---
