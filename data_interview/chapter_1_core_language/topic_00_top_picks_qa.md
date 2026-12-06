## TOPIC: Top 50: Must-Know Core Language and Object Model Interview Questions

### INTERVIEW_QA: The Must-Know Interview Questions

#### Q1: What exactly does `auto` deduce for `auto a = cx;` (with `const int cx`), `auto b = r;` (with `int& r`) and `auto c = arr;` (with `int arr[3]`)?
**Difficulty:** #beginner
**Category:** #type_deduction #auto
**Concepts:** #top_level_const #decay #template_deduction

**Answer:**
`int`, `int` and `int*`. Plain `auto` uses by-value template deduction: it drops the reference and top-level `const`, and decays arrays and functions to pointers.

**Explanation:**
- `auto x = e;` deduces like `template<class T> void f(T); f(e);`. A by-value parameter is a new object, so the source's constness and reference-ness are irrelevant to it.
- Low-level `const` is kept: `const int* p; auto q = p;` gives `const int*`; `const char s[] = "hi"; auto t = s;` gives `const char*`.
- `auto& r2 = arr;` does not decay: `int(&)[3]`, so `sizeof(r2)` is 12 on x86-64 while `sizeof(c)` is 8.
- ❌ Common wrong answer: "`auto` takes the exact type of the initializer, so `a` is `const int`." That is what `decltype(cx)` gives, not `auto`.
- ✅ What a strong answer adds: the array and function decay rules, which are where the surprises happen, and that `const auto p = &x;` makes the pointer const (`int* const`), not the pointee.
- Deep dive: Topic 1, auto, decltype and Type Deduction

**Key takeaway:** Plain `auto` = "type of a fresh copy": no reference, no top-level const, decayed.

---

#### Q2: How do the two `decltype` rules work, and what are `decltype(x)`, `decltype((x))` and `decltype(x + 0)` for `int x`?
**Difficulty:** #intermediate
**Category:** #type_deduction #decltype
**Concepts:** #id_expression #value_category #unevaluated_operand

**Answer:**
`decltype(name)` gives the declared type of the entity; `decltype(expression)` gives `T&` for an lvalue, `T&&` for an xvalue and `T` for a prvalue. So `int`, `int&` and `int`.

**Explanation:**
- `(x)` is no longer an id-expression, it is an lvalue expression, so the second rule applies. Parentheses do not "add a reference": `decltype((10))` is still `int` because `10` is a prvalue.
- `decltype(std::move(x))` is `int&&` (xvalue); `decltype(*p)` and `decltype(v[0])` are references (lvalues).
- The operand is unevaluated: `decltype(f())` does not call `f`.
- The value-category taxonomy behind rule 2 is covered in Memory & Ownership, topic 03.
- ❌ Common wrong answer: "`decltype` and `auto` give the same type." `decltype(cr)` for `const int& cr` is `const int&`; `auto` would give `int`.
- ✅ What a strong answer adds: rule 1 also applies to class member access `decltype(s.m)` (declared type of `m`), and to structured binding names (declared type of the member).
- Deep dive: Topic 1, auto, decltype and Type Deduction

**Key takeaway:** Name: declared type. Expression: type plus value category.

---

#### Q3: What is perfect forwarding, and what problem does it solve?
**Difficulty:** #beginner
**Category:** #forwarding #templates
**Concepts:** #perfect_forwarding #value_category #named_lvalue

**Answer:**
Perfect forwarding passes a wrapper's arguments to another function with the same type and value category the original caller used, so lvalues are copied or bound by reference and rvalues are moved. It needs a forwarding reference (`T&&` with `T` deduced) and `std::forward<T>(x)`.

**Explanation:**
- The problem: inside `template<class T> void wrap(T&& x)`, the expression `x` is always an lvalue because it has a name. Passing `x` on would turn every rvalue argument into an lvalue, so a callee that can move ends up copying.
- `T` remembers the original category (`U&` for lvalues, `U` for rvalues); `std::forward<T>(x)` restores it.
- Real uses: `std::make_unique`, `std::make_shared`, `emplace_back`, `std::invoke`, factories, logging and timing wrappers.
- ❌ Common wrong answer: "Perfect forwarding means passing by reference so nothing is copied." Passing by `const T&` avoids copies too, but cannot move rvalues on.
- ✅ What a strong answer adds: it is "perfect" only for arguments that can be deduced; braced lists, `0`/`NULL`, overload sets and bit-fields fail.
- Deep dive: Topic 2, Forwarding References and Perfect Forwarding

**Key takeaway:** Forwarding reference keeps the category in `T`; `std::forward<T>` puts it back.

---

#### Q4: What is the difference between `std::move` and `std::forward`?
**Difficulty:** #beginner
**Category:** #forwarding #move_semantics
**Concepts:** #std_move #std_forward #conditional_cast

**Answer:**
`std::move(x)` unconditionally casts `x` to an rvalue (xvalue). `std::forward<T>(x)` casts to `T&&`, which is an rvalue only if the original argument was an rvalue (`T = U`) and stays an lvalue if it was an lvalue (`T = U&`). Neither moves anything by itself.

**Explanation:**
- Simplified `forward`: `template<class T> T&& forward(std::remove_reference_t<T>& x) noexcept { return static_cast<T&&>(x); }`.
- Use `std::move` on rvalue references and objects you own and are finished with; use `std::forward` on forwarding references.
- `std::move` on a forwarding reference moves from the caller's lvalues: `std::string s = "data"; store(s);` leaves `s` empty.
- ❌ Common wrong answer: "`std::forward` converts its argument to an rvalue." Only conditionally.
- ✅ What a strong answer adds: `std::forward<U>` produces an xvalue (not a prvalue), so the callee binds a reference to the same object; nothing is copied by the cast.
- Deep dive: Topic 2, Forwarding References and Perfect Forwarding

**Key takeaway:** `move` = always rvalue; `forward` = rvalue only if it came in as one.

---

#### Q5: What is the difference between capturing by value and by reference, and when are captures taken?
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
- Deep dive: Topic 3, Lambdas, Captures and Closures

**Key takeaway:** Capture time is creation time; reference captures must not outlive their variables.

---

#### Q6: A class registers `[this] { handle(); }` with a timer. What can go wrong, and how do you fix it?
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
- Deep dive: Topic 3, Lambdas, Captures and Closures

**Key takeaway:** A stored `[this]` is a raw pointer; pair it with cancellation or a weak/strong owner.

---

#### Q7: Does `std::function` always allocate on the heap?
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
- Deep dive: Topic 4, std::function, Function Pointers and Invoke

**Key takeaway:** SBO exists, but the size and type rules are implementation-defined; never assume "no allocation".

---

#### Q8: How should a function accept a callable parameter: `F`, `F&&`, `const F&`, or `std::function`?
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
- Deep dive: Topic 4, std::function, Function Pointers and Invoke

**Key takeaway:** Immediate use: template `F&&`; storage: `std::function` by value plus move.

---

#### Q9: What exactly happens when `Base* p = new Derived; delete p;` runs and `~Base` is not virtual?
**Difficulty:** #beginner
**Category:** #oop #undefined_behavior
**Concepts:** #virtual_destructor #delete #ub

**Answer:**
Undefined behaviour. Deleting an object through a pointer to a base class whose destructor is not virtual is UB when the dynamic type differs. Typically `~Derived` and the destructors of `Derived`'s members are skipped and `operator delete` gets the wrong size, so resources owned by the derived part leak.

**Explanation:**
- Virtuality is per function: other virtual functions in `Base` do not make the destructor virtual.
- Evidence (GCC 11 + ASan): `new-delete-type-mismatch`, "size of the allocated type: 40 bytes; size of the deallocated type: 8 bytes".
- With multiple inheritance, `delete` through a non-first base can pass a pointer that is not the start of the allocation; glibc aborted with `free(): invalid pointer` (topic 06).
- GCC warns with `-Wall`: "deleting object of polymorphic class type 'Message' which has non-virtual destructor might cause undefined behavior". No warning when the `delete` happens inside a library template such as `std::unique_ptr`.
- ❌ Common wrong answer: "Only the base destructor runs, so the derived part leaks." That is the typical symptom, not the rule; once it is UB, nothing is guaranteed.
- ✅ What a strong answer adds: "RAII members of `Derived` cannot help, because their destructors are only run by `~Derived`, which is never entered."
- Deep dive: Topic 5, Inheritance and Virtual Dispatch

**Key takeaway:** Polymorphic deletion needs a public virtual destructor; anything else is UB, not "a leak".

---

#### Q10: What happens if you call a virtual function from a constructor or destructor?
**Difficulty:** #intermediate
**Category:** #oop #object_lifetime
**Concepts:** #construction_order #virtual_call #vptr

**Answer:**
The call is dispatched as if the dynamic type were the class whose constructor or destructor is running. From `Base::Base()` or `Base::~Base()`, `f()` calls `Base::f`, never `Derived::f`, because the derived part is not yet constructed or already destroyed.

**Explanation:**
- `Derived d;` with `hello()` in all four: output `Base`, `Derived`, `Derived`, `Base`.
- Implementation (Itanium ABI): each constructor sets the vptr to its own class's vtable before its body runs; each destructor sets it again on entry.
- Pure virtual in that position is UB: GCC turns a direct call into a link error, and an indirect call aborts with "pure virtual method called".
- Design consequence: a base constructor cannot use derived customization. Use a factory (`create()` constructs, then calls `init()`), or pass the customization into the base constructor as data or a callable.
- ❌ Common wrong answer: "The vtable does not exist yet." All vtables exist from program start; the object's vptr simply points to the base's table during that phase.
- ✅ What a strong answer adds: the same rule applies to `typeid(*this)` and `dynamic_cast` inside constructors and destructors.
- Deep dive: Topic 5, Inheritance and Virtual Dispatch

**Key takeaway:** Inside `X`'s constructor or destructor, the object is an `X`.

---

#### Q11: With `struct C : A, B`, why does converting `C*` to `B*` change the pointer value?
**Difficulty:** #intermediate
**Category:** #multiple_inheritance #layout
**Concepts:** #pointer_adjustment #subobject

**Answer:**
Because `C` contains an `A` subobject and a `B` subobject at different offsets, and a `B*` must point at a `B`. On x86-64 with `A` and `B` each holding a vptr and an `int`, `A` is at +0 and `B` at +16, so the compiler adds 16 to convert `C*` to `B*` and subtracts 16 for `static_cast<C*>(b_ptr)`.

**Explanation:**
- The offset is a compile-time constant for non-virtual bases, so the conversion is an add plus a null check (null must stay null).
- Comparisons convert to a common type first: `pb == pc` is `true`; the raw addresses (as `void*`) differ.
- `B` has its own vptr pointing into a secondary vtable of `C`; calls through `pb` dispatch through it.
- ❌ Common wrong answer: "The compiler stores all bases at the start of the object." Two non-empty bases cannot both be at offset 0.
- ✅ What a strong answer adds: "This is why `void*` round trips through a different type than the original pick the wrong subobject."
- Deep dive: Topic 6, Object Layout, Multiple and Virtual Inheritance

**Key takeaway:** A base pointer points to the base subobject; for secondary bases that is inside the object.

---

#### Q12: With virtual inheritance, who constructs the shared base?
**Difficulty:** #intermediate
**Category:** #multiple_inheritance #construction
**Concepts:** #most_derived_class #mem_initializer

**Answer:**
The most-derived class, always, and before any non-virtual base. Initializers of the virtual base in intermediate classes are ignored when those classes are bases of something else; they are used only when the intermediate class is itself the complete object.

**Explanation:**
- `Input() : Device(1)`, `Output() : Device(2)`, `Terminal() {}`: constructing a `Terminal` calls `Device()` (default), so `id == 0`.
- If `Device` has no default constructor, `Terminal` must name it: otherwise "no matching function for call to 'Device::Device()'".
- With `IoStream() : Stream("io")`, the output was `Stream(io)`, `InStream`, `OutStream`, `IoStream`: one `Stream`, constructed first.
- The rule exists because two intermediate classes could pass conflicting arguments to the one shared object.
- ❌ Common wrong answer: "The first base in the list constructs it." No intermediate class constructs a virtual base in a larger object.
- ✅ What a strong answer adds: "Every new most-derived class must know how to initialize all virtual bases deep in the hierarchy, which leaks implementation details downward."
- Deep dive: Topic 6, Object Layout, Multiple and Virtual Inheritance

**Key takeaway:** Virtual bases are initialized once, by the most-derived class.

---

#### Q13: What are the four named C++ casts, and when do you use each?
**Difficulty:** #beginner
**Category:** #casts #type_system
**Concepts:** #static_cast #dynamic_cast #const_cast #reinterpret_cast

**Answer:**
`static_cast` for conversions checkable from static types (numeric, enum, upcast, known-safe downcast, `void*` back to its type); `dynamic_cast` for runtime-checked navigation in a polymorphic hierarchy; `const_cast` to add or remove `const`/`volatile`; `reinterpret_cast` for low-level reinterpretation of addresses (pointer to integer, unrelated pointer types).

**Explanation:**
- Each cast does one job and refuses the others: `static_cast` cannot remove `const`; `const_cast` cannot change the type.
- Check time: `static_cast` and `const_cast` at compile time, `dynamic_cast` at runtime, `reinterpret_cast` never.
- Failure modes: wrong `static_cast` downcast is UB; failed `dynamic_cast` gives `nullptr` or throws `std::bad_cast`; writing through `const_cast` to a const object is UB; dereferencing a `reinterpret_cast` pointer usually violates strict aliasing.
- ❌ Common wrong answer: "`reinterpret_cast` is the cast for type punning." Reading an object through an unrelated type is UB; use `std::bit_cast` or `std::memcpy`.
- ✅ What a strong answer adds: named casts are greppable and document intent, which is why `-Wold-style-cast` and the Core Guidelines push away from `(T)x`.
- Deep dive: Topic 7, Casts, RTTI and Implicit Conversions

**Key takeaway:** Pick the cast by intent; know what each one checks and how it fails.

---

#### Q14: Why is `-1 < 1u` false, but `-1 < (unsigned short)1` true?
**Difficulty:** #intermediate
**Category:** #conversions #integers
**Concepts:** #usual_arithmetic_conversions #integral_promotion #sign_compare

**Answer:**
For `int` vs `unsigned int`, the usual arithmetic conversions convert the `int` to `unsigned`, so `-1` becomes `4294967295`. `unsigned short` is first promoted to `int` (it fits), so the second comparison is a plain signed `-1 < 1`.

**Explanation:**
- Integral promotion applies first to types smaller than `int` (`bool`, `char`, `short`, their unsigned forms).
- Then, if the unsigned operand's rank is at least the signed one's, the signed operand converts to unsigned.
- GCC `-Wall` warns `-Wsign-compare` for the first comparison.
- C++20 `std::cmp_less(-1, 1u)` gives the mathematically correct `true`; `std::ssize(v)` avoids unsigned sizes.
- ❌ Common wrong answer: "Comparisons convert to the larger type, so both are true."
- ✅ What a strong answer adds: `v.size() - 1` on an empty vector is `SIZE_MAX`; the same rule breaks `for (int i = 0; i < v.size() - 1; ++i)`.
- Deep dive: Topic 7, Casts, RTTI and Implicit Conversions

**Key takeaway:** Promotions first, then signed-to-unsigned if the unsigned type is as wide.

---

#### Q15: What is the difference between `throw;` and `throw e;` inside a catch block?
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
- Deep dive: Topic 8, Exceptions and noexcept

**Key takeaway:** Rethrow with `throw;`; `throw e;` copies and slices.

---

#### Q16: When should you mark a function `noexcept`, and when not?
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
- Deep dive: Topic 8, Exceptions and noexcept

**Key takeaway:** `noexcept` where failure is impossible and someone benefits; never as a blanket performance switch.

---

#### Q17: What is the One Definition Rule?
**Difficulty:** #intermediate
**Category:** #odr
**Concepts:** #odr #ifndr #odr_use

**Answer:**
Three parts: no TU may define an entity twice; every non-inline function or variable that is odr-used must have exactly one definition in the whole program; and entities that may be defined in several TUs (classes, enums, inline functions and variables, templates) must have identical definitions everywhere, token for token and with the same meaning. Breaking the third part is "ill-formed, no diagnostic required".

**Explanation:**
- Part 1 is a compile error; part 2 usually a link error ("undefined reference", "multiple definition").
- Part 3 is the dangerous one: weak symbols are merged without comparison, so the program links and misbehaves.
- "Same meaning" includes name lookup: a header inline function that calls an overload visible in one TU but not another, or uses a `static` / unnamed-namespace variable, violates the ODR even with identical tokens.
- Odr-use: needing the entity's address or definition (calling a function, binding a reference, taking `&`), not just using a compile-time value.
- ❌ Common wrong answer: "ODR means each function can only be defined once." Inline functions, classes and templates are defined many times legally.
- ✅ What a strong answer adds: "IFNDR means the toolchain is allowed to stay silent, and in practice it does."
- Deep dive: Topic 9, Linkage, ODR and inline

**Key takeaway:** One definition, or several identical ones for inline entities; mismatches are silent UB.

---

#### Q18: What does the `inline` keyword mean on a function today?
**Difficulty:** #beginner
**Category:** #inline #odr
**Concepts:** #inline_function #weak_symbol #comdat

**Answer:**
It means the function may be defined in multiple TUs (typically in a header), and all those definitions are one entity with one address. The "please inline the call" meaning survives only as a weak hint; compilers inline non-`inline` functions and may refuse `inline` ones.

**Explanation:**
- Implicitly inline: member functions defined in the class body, `constexpr`/`consteval` functions.
- GCC emits each copy as a weak symbol (`W` in `nm`) in a COMDAT group; the linker keeps one.
- A function-local `static` in an inline function is one object program-wide (`u` in `nm`).
- To force or forbid inlining, compilers have their own attributes (`[[gnu::always_inline]]`, `[[gnu::noinline]]`), not `inline`.
- ❌ Common wrong answer: "`inline` makes the code faster because calls are replaced by the body." The optimizer makes that decision.
- ✅ What a strong answer adds: "`inline` is an ODR feature: it is what makes header-only functions legal."
- Deep dive: Topic 9, Linkage, ODR and inline

**Key takeaway:** `inline` = "multiple identical definitions allowed", not "inline this".

---

#### Q19: What is undefined behaviour, and why is it more dangerous than "the program might crash"?
**Difficulty:** #beginner
**Category:** #undefined_behaviour #language
**Concepts:** #abstract_machine #optimizer #time_travel

**Answer:**
UB is an operation on which the standard places no requirements at all, for the whole execution that contains it. The danger is that optimizers assume UB never happens and transform the program based on that assumption, so the effect is usually silent wrong behaviour that appears only at some optimization levels or compiler versions.

**Explanation:**
- The standard's wording: no requirements "not even with regard to operations preceding the first undefined operation". Code before the bug can change too.
- Typical consequences: deleted null checks, loops that never end or end early, functions that return a constant, values that differ between `-O0` and `-O2`.
- "Works on my machine" proves nothing: the next compiler upgrade, a new inlining decision or an unrelated edit can change the outcome.
- ❌ Common wrong answer: "UB means a random value or a crash." Crashes are the lucky case; the common case is a program that keeps running with wrong results.
- ✅ What a strong answer adds: the mechanism (the optimizer reasons from "this cannot happen"), one concrete example (null check after dereference, `x + 1 > x`), and the defence in depth (warnings, sanitizers in CI, hardened library modes).
- Deep dive: Topic 10, Undefined Behaviour and Debugging Tools

**Key takeaway:** UB is a broken contract with the optimizer, not a runtime error.

---

#### Q20: Why can the compiler remove `if (p == nullptr)` from my function?
**Difficulty:** #intermediate
**Category:** #undefined_behaviour #optimization
**Concepts:** #null_check #delete_null_pointer_checks

```cpp
struct Widget { int id; };

int get_id(Widget* w) {
    int id = w->id;          // dereference first
    if (w == nullptr)        // check afterwards
        return -1;
    return id;
}
```

**Answer:**
Because `w->id` already executed: if `w` were null, that dereference would be UB, so in every valid execution `w` is non-null and the check is dead code. GCC 11 at `-O2` compiles the whole function to a single load and `ret`.

**Explanation:**
- GCC calls this `-fdelete-null-pointer-checks`, enabled by default on most targets.
- In user space the dereference usually crashes anyway, but in kernels or firmware where address 0 is mapped, the program keeps running with the "safety" check gone.
- Inlining makes this non-local: a callee that dereferences can remove a caller's later check.
- ❌ Common wrong answer: "That's a compiler bug." It is a legal transformation; the source has the bug.
- ✅ What a strong answer adds: the fix is ordering (check before first use), and `-fno-delete-null-pointer-checks` exists for environments where address 0 is valid.
- Deep dive: Topic 10, Undefined Behaviour and Debugging Tools

**Key takeaway:** A dereference is a promise that the pointer is valid; the optimizer believes promises.

---

#### Q21: What problem does the three-way comparison operator `<=>` solve?
**Difficulty:** #intermediate
**Category:** #comparisons #cpp20
**Concepts:** #spaceship #rewritten_candidates #ordering_categories

**Answer:**
Before C++20 a fully comparable type needed six operators, written consistently and usually as non-members for symmetry. In C++20 you write (or default) `operator<=>` and `operator==`; the compiler rewrites `<`, `>`, `<=`, `>=` in terms of `<=>` and `!=` in terms of `==`, including reversed argument order. `= default` generates a memberwise lexicographic comparison.

**Explanation:**
- `auto operator<=>(const Version&) const = default;` makes `{1, 2, 5} < {1, 10, 0}` true (numeric per member, declaration order), which string comparison of versions would get wrong.
- Result categories: `strong_ordering` (equal means substitutable), `weak_ordering` (equivalent but distinguishable), `partial_ordering` (some pairs unordered, e.g. NaN). The defaulted return type is the weakest of the members.
- Reversed candidates: with only `bool operator==(int) const`, C++20 accepts `42 == id`; C++17 rejected it ("no match for 'operator==' (operand types are 'int' and 'Id')").
- `std::tie(a.x, a.y) < std::tie(b.x, b.y)` was the pre-C++20 workaround.
- ❌ Common wrong answer: "`<=>` returns -1, 0 or 1." It returns an ordering object compared against the literal `0`.
- ✅ What a strong answer adds: declaration order of members now defines sort order; reordering fields for padding changes behaviour.
- Deep dive: Topic 11, Modern C++ Language Features (C++11 to C++23)

**Key takeaway:** Default `<=>` (and `==`) instead of hand-writing six operators.

---

#### Q22: Views are lazy. What surprises does that cause?
**Difficulty:** #advanced
**Category:** #ranges #cpp20
**Concepts:** #lazy_evaluation #filter_view #caching #const_iteration

**Answer:**
Work happens on each iteration, not at construction: `transform` re-runs its function on every traversal, views read the live underlying container, and some views (`filter`, `drop_while`) cache `begin()` after the first call. That caching makes them non-iterable through `const&` and can return stale elements if the data changes after the first iteration.

**Explanation:**
- Verified counts: a filter+transform pipeline over 3 matching elements made 3 calls on the first pass and 6 after the second pass.
- `void print(const auto& r)` with a filter view: GCC error "passing 'const std::ranges::filter_view<...>' as 'this' argument discards qualifiers". Take views by value (they are cheap to copy) or `auto&&`.
- Stale cache: filtering `{1, 2, 3, 4}` for evens printed `2 4`; after `v[1] = 5` the same view printed `5 4`.
- A view over a vector dangles after reallocation, just like an iterator (see STL and Templates, topic 06).
- Temporaries: GCC 11 rejected `std::vector{...} | views::filter(p)`; GCC 13/14 accept it thanks to `owning_view` (P2415, applied to C++20 as a defect fix).
- ❌ Common wrong answer: "Views are always faster because there is no intermediate container." Re-computation and adaptor overhead can make them slower; materialize with `ranges::to` (C++23) when reused.
- ✅ What a strong answer adds: the caching exists because the standard requires `begin()` to be amortized O(1).
- Deep dive: Topic 11, Modern C++ Language Features (C++11 to C++23)

**Key takeaway:** A view is a recipe, not a result: it is re-run on every iteration against live data.

---

#### Q23: Why should a factory return `std::unique_ptr` and not `std::shared_ptr` or a raw pointer?
**Difficulty:** #beginner
**Category:** #design_patterns #ownership
**Concepts:** #unique_ptr #shared_ptr #factory

**Answer:**
`unique_ptr` states exactly what happens: the caller becomes the sole owner, with no reference counting cost, and it converts implicitly to `shared_ptr` if the caller needs shared ownership. The opposite conversion does not exist, so returning `shared_ptr` takes the choice away; a raw owning pointer leaks if the caller forgets `delete` or an exception intervenes.

**Explanation:**
```cpp
#include <iostream>
#include <memory>

struct Widget {
    virtual ~Widget() = default;
    virtual int id() const { return 1; }
};

std::unique_ptr<Widget> make_widget() { return std::make_unique<Widget>(); }

int main() {
    auto u = make_widget();                          // sole owner
    std::shared_ptr<Widget> s = make_widget();       // caller chose sharing
    // std::unique_ptr<Widget> back = s;             // does not compile
    std::cout << u->id() << ' ' << s.use_count() << '\n';
}
```
- Output: `1 1`.
- Converting a `unique_ptr` to `shared_ptr` allocates a separate control block (no `make_shared` single allocation); acceptable in almost every case.
- The base class needs a virtual destructor because the `unique_ptr<Base>` deletes through the base (topic 05).
- ❌ Common wrong answer: "`shared_ptr` is more flexible." It is more restrictive: the caller cannot get unique ownership back.
- ✅ What a strong answer adds: if the factory must keep a reference too (cache, registry), then shared ownership is real and `shared_ptr` is correct.
- Deep dive: Topic 12, Design Patterns in Modern C++

**Key takeaway:** Return the weakest ownership that is true: `unique_ptr`, upgrade on demand.

---

#### Q24: Is the Meyers singleton thread-safe?
**Difficulty:** #intermediate
**Category:** #design_patterns #singleton
**Concepts:** #magic_statics #static_local #data_race

**Answer:**
Its initialization is: since C++11 a block-scope static is initialized exactly once, and concurrent callers wait for it. Its use is not: any member function that modifies shared state still needs a mutex or atomics, exactly like any other shared object.

**Explanation:**
- If the constructor throws, the static stays uninitialized and the next call retries.
- Recursive entry into the same initialization (constructor calls `instance()`) is UB; with GCC 11 / glibc 2.35 it throws `__gnu_cxx::recursive_init_error` in a still single-threaded process and deadlocks once any thread has been started.
- Destruction happens at exit in reverse order of construction; a global destructor that uses an already-destroyed singleton is the destruction-order fiasco (Memory and Ownership, topic 01). The leaky singleton `static T& t = *new T;` avoids it.
- `-fno-threadsafe-statics` removes the locking (`__cxa_guard_acquire`/`release`); only a plain "already initialized" flag check remains (sometimes used in embedded builds), so initialization is not thread-safe.
- Delete copy and move: otherwise `auto s = T::instance();` copies the singleton (practice Q5).
- ❌ Common wrong answer: "Use double-checked locking with a static pointer." That was the pre-C++11 workaround and is broken without atomics; a function-local static does it correctly.
- ✅ What a strong answer adds: `std::call_once` is the alternative when initialization needs arguments or the flag must be a member.
- Deep dive: Topic 12, Design Patterns in Modern C++

**Key takeaway:** Construction is thread-safe since C++11; every use still needs its own synchronization.

---

#### Q25: State the Liskov Substitution Principle precisely. Why does `Penguin::fly()` throwing violate it?
**Difficulty:** #intermediate
**Category:** #design #lsp
**Concepts:** #contracts #preconditions #postconditions

**Answer:**
Code that works with a base type must keep working, without changes, with any derived type. Concretely: an override must not strengthen preconditions, must not weaken postconditions, must keep the base invariants, and must not introduce failures callers were not told about. `Bird::fly()` promises that any bird can fly; `Penguin::fly()` throwing adds the precondition "not a penguin", so every caller of `Bird::fly()` must now special-case penguins.

**Explanation:**
- The fix is in the hierarchy, not in the override: `Bird` without `fly()`, `FlyingBird : Bird` with `fly()`. A function that needs flight takes `FlyingBird&`, and passing a penguin becomes a compile error.
- Other violations: an override that silently does nothing, one that loses data (practice Q11), one that changes unrelated state (`Square::set_width` changing the height).
- The source example also deleted a `Penguin` through `Bird*` with no virtual destructor: undefined behaviour (topic 05).
- ❌ Common wrong answer: "LSP means the derived class must override every function." Syntax is not the issue; behaviour is.
- ✅ What a strong answer adds: test every derived class against the base class test suite, so contract violations show up as failing tests.
- Deep dive: Topic 13, SOLID and Class Design

**Key takeaway:** Inheritance is a promise of behavioural compatibility, not a code reuse mechanism.

---

#### Q26: Why should you not publicly inherit from `std::vector` or other standard containers?
**Difficulty:** #intermediate
**Category:** #design #class_design
**Concepts:** #non_virtual_destructor #invariants #standard_containers

**Answer:**
Three reasons: the whole container interface becomes part of your class, so any code can break your invariants (`insert` at the bottom of a stack); the derived object converts implicitly to the container type, so generic helpers can modify it behind your back; and the container's destructor is not virtual, so deleting through a base pointer is undefined behaviour.

**Explanation:**
- Practice Q7: a helper taking `std::vector<int>&` inserts a sentinel at the bottom of a `Stack`, and the pop order becomes `3 2 1 99`.
- Standard containers are designed as value types, not polymorphic bases.
- `std::stack`, `std::queue` and `std::priority_queue` are container adapters: they compose an underlying container (the protected member `c`), exactly the recommended design.
- Private inheritance plus `using std::vector<int>::size;` is an acceptable compact alternative when you want to expose a few members.
- ❌ Common wrong answer: "It's fine as long as you add no data members." The invariant and interface problems remain.
- ✅ What a strong answer adds: free functions operating on a container (`push_unique(std::vector<int>&, int)`) are often better than a wrapper class at all.
- Deep dive: Topic 13, SOLID and Class Design

**Key takeaway:** Standard containers are members, not bases.

---
