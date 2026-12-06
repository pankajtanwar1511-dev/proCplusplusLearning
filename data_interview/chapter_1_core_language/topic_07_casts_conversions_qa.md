## TOPIC: Casts, RTTI and Implicit Conversions

### INTERVIEW_QA: Interview Questions with Detailed Answers

#### Q1: What are the four named C++ casts, and when do you use each?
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

**Key takeaway:** Pick the cast by intent; know what each one checks and how it fails.

---

#### Q2: What is the difference between `static_cast` and `dynamic_cast` for a downcast?
**Difficulty:** #beginner
**Category:** #casts #polymorphism
**Concepts:** #downcast #rtti #undefined_behaviour

**Answer:**
`static_cast<Derived*>(base_ptr)` trusts you: no runtime check, and if the object is not really a `Derived`, using the result is undefined behaviour. `dynamic_cast<Derived*>(base_ptr)` checks the dynamic type at runtime using RTTI and returns `nullptr` (or throws `std::bad_cast` for references) when it is wrong.

**Explanation:**
```cpp
#include <iostream>

struct Base { virtual ~Base() = default; };
struct Derived : Base { int extra = 7; };

int main() {
    Base plain;
    Base* b = &plain;
    Derived* s = static_cast<Derived*>(b);   // compiles; using s is UB
    Derived* d = dynamic_cast<Derived*>(b);  // nullptr
    std::cout << (s != nullptr) << ' ' << (d == nullptr) << '\n';   // 1 1
}
```
- UBSan reports the bad downcast as soon as it is performed: "downcast of address ... which does not point to an object of type 'Derived'".
- `dynamic_cast` requires a polymorphic source type and costs a library call (in one GCC 11 -O2 x86-64 measurement, about 5 to 12 ns depending on the target class, vs under 1 ns for `static_cast`).
- `static_cast` is right when an invariant guarantees the type: CRTP, or a type tag checked just before.
- ❌ Common wrong answer: "`static_cast` returns null if the types do not match." It never checks.
- ✅ What a strong answer adds: a design that needs many downcasts usually wants a virtual function, a visitor, or `std::variant`.

**Key takeaway:** `static_cast` = unchecked promise; `dynamic_cast` = runtime question.

---

#### Q3: How does `dynamic_cast` fail for pointers vs references, and what does `dynamic_cast<void*>` do?
**Difficulty:** #intermediate
**Category:** #casts #rtti
**Concepts:** #bad_cast #nullptr #most_derived_object

**Answer:**
A failed pointer cast returns `nullptr`; a failed reference cast throws `std::bad_cast` because references cannot be null. `dynamic_cast<void*>(p)` returns the address of the most-derived object that `p` points into.

**Explanation:**
- Pointer form when failure is a normal outcome (`if (auto* c = dynamic_cast<Circle*>(s))`), reference form when failure means a bug.
- Casting a null pointer returns null without throwing.
- `dynamic_cast<void*>` is useful with multiple inheritance: two base pointers into the same object give different addresses, but the same `void*` from `dynamic_cast` (topic 06 covers the layout).
- The cast also returns `nullptr` when the target base is ambiguous or non-public in the complete object.
- ❌ Common wrong answer: "A failed reference cast returns a null reference" or "it is UB."
- ✅ What a strong answer adds: `typeid(*p)` on a null polymorphic pointer throws `std::bad_typeid`, the analogous failure for `typeid`.

**Key takeaway:** Pointer: `nullptr`. Reference: `std::bad_cast`. `void*`: the complete object.

---

#### Q4: Why does `dynamic_cast` require a polymorphic type, and what does it cost?
**Difficulty:** #intermediate
**Category:** #casts #rtti
**Concepts:** #vtable #type_info #fno_rtti

**Answer:**
It needs to find the object's dynamic type at runtime, and the only per-object runtime type information is reached through the vptr, which exists only in classes with virtual functions. Cost: a library call that walks the class hierarchy via `type_info` objects; much slower than `static_cast`, and unavailable with `-fno-rtti`.

**Explanation:**
- Without a virtual function: "cannot 'dynamic_cast' ... (source type is not polymorphic)". A virtual destructor is enough to make the class polymorphic.
- Itanium ABI (GCC, Clang): vptr, then vtable, then `type_info` of the dynamic type; libstdc++'s `__dynamic_cast` searches the inheritance graph for the target.
- Cost grows with depth and with multiple or virtual inheritance. One measurement (GCC 11, -O2, x86-64, machine-specific): about 5 ns to the exact dynamic type, about 12 ns to an intermediate class or for a failed cast, vs under 1 ns for `static_cast`.
- `-fno-rtti` gives "'dynamic_cast' not permitted with '-fno-rtti'" and "cannot use 'typeid' with '-fno-rtti'".
- ❌ Common wrong answer: "`dynamic_cast` compares class names as strings." Implementations compare `type_info` objects (sometimes falling back to name comparison across shared libraries), but the real cost is the graph walk.
- ✅ What a strong answer adds: in hot paths, replace repeated `dynamic_cast`s with a virtual call, a stored type tag, or `std::variant`.

**Key takeaway:** Runtime type queries need the vptr; that is why non-polymorphic types cannot be `dynamic_cast` from.

---

#### Q5: When is `const_cast` legal, and what happens here?
**Difficulty:** #intermediate
**Category:** #casts #const
**Concepts:** #const_cast #undefined_behaviour #constant_folding

```cpp
#include <iostream>

int main() {
    const int ci = 10;
    int* q = const_cast<int*>(&ci);
    *q = 20;
    std::cout << ci << ' ' << *q << '\n';
}
```

**Answer:**
Removing `const` is always allowed; **writing** through the result is UB if the object was defined `const`. Here `ci` was defined const, so the write is UB. GCC 11 at -O0 printed `10 20`: the compiler assumed `ci` never changes and used the constant `10`.

**Explanation:**
- No exception, no compile error. Other possible outcomes: a crash (if the object is in read-only memory, typical for `static const` or namespace-scope const), or `20 20`.
- Legal uses: passing a pointer to a non-modifying legacy API that forgot `const`; implementing the non-const overload in terms of the const one (`const_cast<T&>(std::as_const(*this).get())`), safe because `*this` is non-const there.
- For caches or mutexes in const member functions, use `mutable`.
- ❌ Common wrong answer: "`const_cast` throws if the object is really const."
- ❌ Common wrong answer: "It prints `20 20` because both refer to the same memory." The compiler is entitled to assume a const object never changes.
- ✅ What a strong answer adds: what matters is the const-ness of the **object** (how it was defined), not of the pointer or reference you hold.

**Key takeaway:** `const_cast` is safe only when the underlying object is not const.

---

#### Q6: Why is `*reinterpret_cast<std::uint32_t*>(&f)` (for a `float f`) wrong, and what should you write instead?
**Difficulty:** #intermediate
**Category:** #casts #strict_aliasing
**Concepts:** #reinterpret_cast #bit_cast #memcpy

**Answer:**
It reads a `float` object through a `uint32_t` glvalue, which violates the strict aliasing rule: undefined behaviour that the optimizer exploits. Use `std::bit_cast<std::uint32_t>(f)` (C++20) or `std::memcpy` into a `uint32_t`.

**Explanation:**
- Allowed aliases: the object's own type (cv-qualified, signed/unsigned variant), and `char`, `unsigned char`, `std::byte`. A `float` is not accessible as `uint32_t`.
- GCC 11 `-O2 -Wall` warns "dereferencing type-punned pointer will break strict-aliasing rules"; in one test it also warned that `f` was "used uninitialized", showing that the optimizer separated the store from the load.
- `std::memcpy` and `std::bit_cast` compile to the same single register move; `bit_cast` is also `constexpr` and checks that sizes match.
- Union punning is UB in C++ (allowed in C; GCC supports it as an extension).
- ❌ Common wrong answer: "It works on my machine, so it is fine." It typically works at -O0 and breaks at -O2.
- ✅ What a strong answer adds: for network buffers and `start_lifetime_as`, see Memory & Ownership, topic 10.

**Key takeaway:** Pun with `bit_cast` or `memcpy`, never with a dereferenced `reinterpret_cast`.

---

#### Q7: What does a C-style cast `(T)x` actually do, and why avoid it?
**Difficulty:** #intermediate
**Category:** #casts #style
**Concepts:** #c_style_cast #cast_order #reinterpret_cast

**Answer:**
It tries `const_cast`, then `static_cast`, then `static_cast` plus `const_cast`, then `reinterpret_cast`, then `reinterpret_cast` plus `const_cast`, and uses the first that compiles. So it can silently remove `const` or reinterpret memory where you meant a value conversion.

**Explanation:**
- `(char*)s.c_str()` silently casts away `const`.
- `(Derived*)base_ptr` is an unchecked `static_cast` downcast; if `Derived` is only forward-declared at that point, it may compile as a `reinterpret_cast` (unspecified by the standard, what GCC and Clang do) with no pointer adjustment (wrong address under multiple inheritance).
- It also ignores access control: `(Base*)&obj` converts to a **private** base, which `static_cast` refuses ("'Base' is an inaccessible base of 'Derived'").
- Functional notation `int(x)` is the same cast. `int{x}` is list-initialization (no narrowing allowed), not a cast.
- ❌ Common wrong answer: "A C-style cast is just a `static_cast` with shorter syntax."
- ✅ What a strong answer adds: `-Wold-style-cast` finds them; named casts can be searched for in reviews.

**Key takeaway:** A C-style cast is "whatever compiles", including the dangerous casts.

---

#### Q8: What is the difference between `typeid(*p) == typeid(Derived)` and `dynamic_cast<Derived*>(p) != nullptr`?
**Difficulty:** #intermediate
**Category:** #rtti #polymorphism
**Concepts:** #typeid #exact_type #is_a

**Answer:**
`typeid` compares the exact dynamic type: it is false for a `MoreDerived` object. `dynamic_cast` asks "is-a": it succeeds for `Derived` and anything derived from it. Also, `typeid` gives the dynamic type only for polymorphic types; for non-polymorphic types it gives the static type.

**Explanation:**
- `typeid(*p)` with a null polymorphic `p` throws `std::bad_typeid`.
- `typeid` ignores references and top-level cv: `typeid(const Derived&) == typeid(Derived)`.
- `name()` is implementation-defined; GCC returns mangled names like `7Derived`.
- `std::type_index` lets you use types as keys in `std::unordered_map`.
- ❌ Common wrong answer: "`typeid` always reports the runtime type." Not without a virtual function.
- ✅ What a strong answer adds: exact-type checks break the Liskov substitution principle; prefer `dynamic_cast`, or better, virtual dispatch (topic 13).

**Key takeaway:** `typeid ==` is "exactly this class"; `dynamic_cast` is "this class or a subclass".

---

#### Q9: What is a converting constructor, and why mark constructors `explicit`?
**Difficulty:** #beginner
**Category:** #conversions #class_design
**Concepts:** #converting_constructor #explicit #implicit_conversion

**Answer:**
A non-`explicit` constructor callable with one argument is a converting constructor: the compiler can use it implicitly to turn an argument into the class type. `explicit` limits it to direct initialization and casts, preventing silent conversions like `wait_for(5000)` turning an `int` into `Seconds`.

**Explanation:**
- With `explicit Seconds(double)`: `Seconds s(1.5);`, `Seconds s{1.5};`, `static_cast<Seconds>(1.5)` work; `Seconds s = 1.5;` and `wait_for(1.5)` fail ("conversion from 'double' to non-scalar type 'Seconds' requested").
- `std::unique_ptr<R> p = new R;` fails for exactly this reason: the raw-pointer constructor is `explicit`.
- Since C++11, `explicit` also applies to multi-argument constructors: it blocks `return {1, 2};` and `f({1, 2})`.
- Keep implicit only for lossless, natural conversions: `std::string` from `const char*`, `std::string` to `std::string_view`, `std::function` from a callable.
- ❌ Common wrong answer: "`explicit` prevents the constructor from being called with one argument."
- ✅ What a strong answer adds: C++ Core Guidelines C.46: "By default, declare single-argument constructors explicit."

**Key takeaway:** Implicit conversions are an API decision; default to `explicit`.

---

#### Q10: Given a non-explicit `Price(double)` and `void process(Price)`, does `process(10.5)` need a copy or move constructor?
**Difficulty:** #advanced
**Category:** #conversions #copy_elision
**Concepts:** #copy_initialization #guaranteed_elision #cpp17

**Answer:**
Since C++17, no: the parameter is copy-initialized from `10.5`, and the converting constructor initializes the parameter directly (guaranteed copy elision). Before C++17, the rule was "create a temporary `Price`, then copy or move it into the parameter", so an accessible copy or move constructor was required even though compilers elided the call.

**Explanation:**
- Verified: a `Price` with deleted copy and move constructors fails `Price p = 10.5;` and `process(10.5)` with `-std=c++14` ("use of deleted function 'Price::Price(Price&&)'") and compiles with `-std=c++17`.
- The same C++17 rule allows returning non-movable types by value from factories.
- Copy elision rules in general are covered in Memory & Ownership, topic 04.
- ❌ Common wrong answer: "No copy constructor is involved, ever." True only from C++17.
- ✅ What a strong answer adds: `explicit` would make `process(10.5)` fail regardless of the standard version; `process(Price{10.5})` is then required.

**Key takeaway:** Converting copy-initialization needs no copy/move constructor only since C++17.

---

#### Q11: Why does `greet("bob")` fail when `greet` takes a `Name` constructible from `std::string`?
**Difficulty:** #intermediate
**Category:** #conversions #overload_resolution
**Concepts:** #user_defined_conversion #one_conversion_rule #list_initialization

**Answer:**
An implicit conversion sequence may contain at most one user-defined conversion. `"bob"` needs two: `const char*` to `std::string`, then `std::string` to `Name`. `greet(std::string("bob"))` and `greet({"bob"})` compile.

**Explanation:**
- GCC 11: "could not convert '(const char*)"bob"' from 'const char*' to 'Name'".
- `greet({"bob"})` works because list-initialization of the parameter calls `Name(std::string)` directly, and converting `"bob"` to that constructor's `std::string` parameter is a separate, single conversion.
- Standard conversions may surround the one user-defined conversion: `int` to `double` then `Seconds(double)` is fine.
- `Name n = "bob";` fails for the same reason; `Name n("bob");` works (direct initialization calls the constructor, which then converts its argument).
- ❌ Common wrong answer: "The compiler chains conversions until it finds a path."
- ✅ What a strong answer adds: the rule keeps overload resolution tractable and stops surprising multi-hop conversions.

**Key takeaway:** One user-defined conversion per implicit conversion, no more.

---

#### Q12: What is `explicit operator bool`, and where does it still convert?
**Difficulty:** #intermediate
**Category:** #conversions #class_design
**Concepts:** #explicit_operator_bool #contextual_conversion #safe_bool

**Answer:**
An explicit conversion operator to `bool` (C++11) converts only in contextual-bool positions: `if`, `while`, `for` conditions, `!`, `&&`, `||`, the `?:` condition, `static_assert` and `noexcept(...)`. Ordinary implicit uses such as `bool b = h;`, `h + 1` or `h == other` do not compile.

**Explanation:**
- With an implicit `operator bool`, `Handle h{3}; int n = h + 1;` compiles and gives 2, `std::cout << h` prints 1, and two handles compare as bools.
- Smart pointers, `std::optional`, streams (since C++11) and `std::function` all use `explicit operator bool`.
- Before C++11 the "safe bool idiom" (converting to a pointer-to-member) approximated this.
- ❌ Common wrong answer: "`explicit` means you must write `static_cast<bool>(h)` even in `if`."
- ✅ What a strong answer adds: `return h;` in a function returning `bool` does not compile with an explicit operator; write `return static_cast<bool>(h);` or `return !!h;`.

**Key takeaway:** `explicit operator bool` = usable as a condition, unusable as a number.

---

#### Q13: What is `explicit(bool)` in C++20?
**Difficulty:** #advanced
**Category:** #conversions #cpp20
**Concepts:** #conditional_explicit #wrapper_types #is_convertible

**Answer:**
A conditional `explicit` specifier: the constructor or conversion function is explicit when the constant expression is `true`. It lets a wrapper template be implicitly constructible exactly when the wrapped type is implicitly convertible, without writing two constrained overloads.

**Explanation:**
```cpp
template <class T>
struct Box {
    T value;
    template <class U>
    explicit(!std::is_convertible_v<U, T>) Box(U&& u) : value(std::forward<U>(u)) {}
};
```
- `Box<std::string> a = "text";` compiles (`const char*` converts implicitly to `std::string`); `Box<std::string> b = 42;` does not.
- `std::pair`, `std::tuple` and `std::optional` constructors are specified this way; before C++20 implementations needed pairs of `enable_if`-constrained constructors.
- ❌ Common wrong answer: "`explicit(true)` means the constructor is deleted."
- ✅ What a strong answer adds: it composes with forwarding constructors, which also need constraints against hijacking copies (topic 02).

**Key takeaway:** `explicit(cond)` makes a wrapper exactly as implicit as what it wraps.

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

**Key takeaway:** Promotions first, then signed-to-unsigned if the unsigned type is as wide.

---

#### Q15: What is the type and value of `a + b` for `std::uint8_t a = 200, b = 100`?
**Difficulty:** #beginner
**Category:** #conversions #integers
**Concepts:** #integral_promotion #uint8_t #truncation

**Answer:**
`int` with value 300: both operands are promoted to `int` before the addition. Storing it back into a `std::uint8_t` keeps 300 mod 256 = 44.

**Explanation:**
- No overflow happens in `a + b` itself; the narrowing happens only on assignment, silently (`-Wconversion` warns).
- `std::cout << std::uint8_t(65)` prints `A` because `uint8_t` is `unsigned char`; `+x` or `int(x)` prints the number.
- `auto c = a + b;` is `int`, which can surprise code expecting byte arithmetic to wrap.
- ❌ Common wrong answer: "`uint8_t` arithmetic wraps at 256, so the result is 44."
- ✅ What a strong answer adds: `std::uint8_t x{a + b};` is ill-formed (narrowing from a non-constant `int`); GCC 11 only warns, so build with `-Werror=narrowing`.

**Key takeaway:** Small integer types are promoted to `int` before any arithmetic.

---

#### Q16: What is a narrowing conversion, and where does C++ reject it?
**Difficulty:** #beginner
**Category:** #conversions #initialization
**Concepts:** #narrowing #brace_initialization #wnarrowing

**Answer:**
A narrowing conversion is an implicit conversion that can lose information: floating to integer, wider floating to narrower floating, integer to floating, or integer to an integer type that cannot hold all values. Brace (list) initialization rejects it; `=` and `()` initialization accept it silently.

**Explanation:**
- `int a = 3.9;` gives 3; `int b{3.9};` is an error: "narrowing conversion of '3.8999999999999999e+0' from 'double' to 'int'".
- Constants that fit are allowed: `const long k = 1; int d{k};` compiles; `char c{300};` does not.
- Non-constant narrowing (`long big; int c{big};`) is ill-formed, but GCC 11 only warns by default; `-Werror=narrowing` makes it an error.
- Applies to aggregates too: `Point p{1.5, 2};` with `int` members fails.
- ❌ Common wrong answer: "`int x{3.9}` truncates like `int x = 3.9`."
- ✅ What a strong answer adds: `-Wconversion` catches the non-brace cases; braces plus `-Werror=narrowing` catch the rest at initialization.

**Key takeaway:** Braces turn silent truncation into a compile error.

---

#### Q17: How does overload resolution rank conversions? Why is `f(42)` ambiguous with `f(long)` and `f(double)`?
**Difficulty:** #intermediate
**Category:** #conversions #overload_resolution
**Concepts:** #conversion_rank #promotion #ambiguity

**Answer:**
Ranks from best: exact match (including array-to-pointer and adding `const`), promotion (`char`/`short`/`bool` to `int`, `float` to `double`), conversion (other numeric conversions, pointer conversions, derived-to-base, to `bool`), user-defined conversion, ellipsis. `int` to `long` and `int` to `double` are both "conversion" rank, and the language has no preference between them, so the call is ambiguous.

**Explanation:**
- `void g(int); void g(double);`: `g('a')` and `g(true)` pick `int` (promotion); `g(2.5f)` picks `double` (promotion); `g(3L)` is ambiguous.
- `void show(bool); void show(const std::string&);` then `show("text")` calls `show(bool)`: pointer to `bool` is a standard conversion, which beats the user-defined one to `std::string`.
- `void h(int); void h(char*);` then `h(0)` is `h(int)`, `h(nullptr)` is `h(char*)`, `h(NULL)` is ambiguous with GCC.
- ❌ Common wrong answer: "`int` to `long` is preferred because it is lossless."
- ✅ What a strong answer adds: overloads on several arithmetic types are fragile; a template with a constraint, or overloads for every builtin type, avoids ambiguities.

**Key takeaway:** Promotions beat conversions, but all conversions tie with each other.

---

#### Q18: What does `enum class` change about conversions, and how do you get the integer value?
**Difficulty:** #beginner
**Category:** #conversions #enums
**Concepts:** #enum_class #to_underlying #scoped_enum

**Answer:**
A scoped enum (C++11) has no implicit conversion to or from integers, and its enumerators do not leak into the surrounding scope. Get the value with `static_cast<int>(e)` or, since C++23, `std::to_underlying(e)`, which uses the correct underlying type.

**Explanation:**
- Unscoped enums promote to `int` implicitly, so `if (color == 1)` or `color + 1` compile.
- With a fixed underlying type, C++17 allows `Level l{3};` (list-initialization from an integer, no narrowing).
- `static_cast<Level>(42)` compiles even if 42 is not an enumerator; switches must still handle unexpected values.
- For enums **without** a fixed underlying type, converting a value outside the enum's value range is UB.
- ❌ Common wrong answer: "`enum class` values cannot be converted to integers at all."
- ✅ What a strong answer adds: C++20 `using enum Color;` brings the enumerators into a scope (topic 11).

**Key takeaway:** `enum class` = no implicit integer conversions; use `to_underlying` to cross the line deliberately.

---

#### Q19: Is `static_cast<int>(1e10)` well defined? Does UBSan catch it?
**Difficulty:** #advanced
**Category:** #conversions #undefined_behaviour
**Concepts:** #float_to_int #ubsan #float_cast_overflow

**Answer:**
No: converting a floating value whose truncated value does not fit the integer type is undefined behaviour. With GCC 11 on x86-64 a runtime value yields `-2147483648`, but the constant expression `static_cast<int>(1e10)` is folded to `2147483647`. GCC's `-fsanitize=undefined` does not include the check; add `-fsanitize=float-cast-overflow`.

**Explanation:**
- Verified with GCC 11: `-fsanitize=undefined` printed nothing; with `-fsanitize=float-cast-overflow` it reported "1e+10 is outside the range of representable values of type 'int'".
- The x86 `cvttsd2si` instruction returns `0x80000000` ("integer indefinite") on overflow, which is where the runtime `-2147483648` comes from. GCC's constant folder saturates instead, and other architectures (AArch64) saturate in hardware: the result depends on where the conversion happens.
- Contrast: integer to unsigned is always defined (modulo); integer to a smaller signed type is defined modulo 2^N since C++20 (implementation-defined before).
- Fix: check the range or clamp before converting.
- ❌ Common wrong answer: "It saturates to `INT_MAX`." Some hardware and GCC's constant folding do; C++ does not promise it, and the same program can give different values for constant and runtime inputs.
- ✅ What a strong answer adds: NaN to integer is also UB; validate inputs from files and networks before converting.

**Key takeaway:** Out-of-range float to int is UB, and default UBSan in GCC will not tell you.

---
