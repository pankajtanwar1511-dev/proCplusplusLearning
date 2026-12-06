## TOPIC: auto, decltype and Type Deduction

### INTERVIEW_QA: Interview Questions with Detailed Answers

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

**Key takeaway:** Plain `auto` = "type of a fresh copy": no reference, no top-level const, decayed.

---

#### Q2: When do you use `auto`, `auto&`, `const auto&` and `auto&&` for a local variable?
**Difficulty:** #beginner
**Category:** #type_deduction #auto
**Concepts:** #references #range_for #proxies

**Answer:**
`auto` when you want a copy of a cheap value; `auto&` to modify an existing lvalue in place; `const auto&` to observe without copying; `auto&&` in generic code that must bind to anything, including rvalues and proxy objects.

**Explanation:**
- `auto&` cannot bind to an rvalue: `auto& v = make_vector();` does not compile.
- `const auto&` binds to anything and extends temporaries, but you cannot modify through it.
- `auto&&` is a forwarding reference: `U&` for lvalues, `U&&` for rvalues (topic 02). It binds to the prvalue proxies of `vec_of_bool` (`for (auto& b : vec_of_bool)` does not compile; `for (auto&& b : vec_of_bool)` does) and keeps `const` when the source is const.
- Plain `auto` on a getter that returns `const std::string&` silently copies the string.
- ❌ Common wrong answer: "Always use `auto&&`, it is the most general." It hides whether the code modifies the element and whether it owns a temporary; use the least powerful form that works.
- ✅ What a strong answer adds: in range-for, `auto x` copies each element (fine for `int`, an allocation for `std::string`).

**Key takeaway:** Pick by intent: copy, modify, observe, or bind-anything.

---

#### Q3: What is the type of `auto a = {1};`, `auto b{1};` and `auto c{1, 2};`? Did this change?
**Difficulty:** #intermediate
**Category:** #type_deduction #auto
**Concepts:** #initializer_list #list_initialization #n3922

**Answer:**
`a` is `std::initializer_list<int>`, `b` is `int`, and `c` is a compile error. Before N3922 (adopted for C++17, applied by GCC and Clang as a defect fix to older modes too) `auto b{1};` was also `initializer_list<int>`.

**Explanation:**
- Copy-list-initialization (`auto x = {...}`) deduces `std::initializer_list<E>`; all elements must have the same type, so `auto d = {1, 2.0};` fails.
- Direct-list-initialization (`auto x{...}`) requires exactly one element and deduces its type.
- Templates never deduce `initializer_list` from braces: `template<class T> void f(T); f({1, 2});` is an error. `auto` has a special rule; templates do not.
- `auto f() { return {1, 2}; }` is also an error.
- ❌ Common wrong answer: "`auto b{1}` is an `initializer_list` because braces always mean a list." True only in C++11/14 before N3922.
- ✅ What a strong answer adds: the inconsistency with templates, and a recommendation to write `auto x = 1;` or `auto x = T{1};`.

**Key takeaway:** With `auto`, the `=` before the braces is what makes an `initializer_list`.

---

#### Q4: How do the two `decltype` rules work, and what are `decltype(x)`, `decltype((x))` and `decltype(x + 0)` for `int x`?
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

**Key takeaway:** Name: declared type. Expression: type plus value category.

---

#### Q5: What is `decltype(auto)`, and why can `return (x);` be a bug in a `decltype(auto)` function?
**Difficulty:** #intermediate
**Category:** #type_deduction #decltype
**Concepts:** #decltype_auto #dangling_reference #return_type_deduction

**Answer:**
`decltype(auto)` (C++14) deduces the type by applying `decltype` to the initializer or returned expression. `return x;` returns the declared type of `x`, but `return (x);` is an lvalue expression, so the function returns `T&`; for a local that is a dangling reference.

**Explanation:**
```cpp
#include <iostream>

decltype(auto) by_value() { int y = 3; return y; }    // int
decltype(auto) by_ref()   { int y = 3; return (y); }  // int&: dangling

int main() {
    std::cout << by_value() << '\n';                   // 3
    // std::cout << by_ref() << '\n';                  // UB: reads a dead local
}
```
- GCC warns on `by_ref`: "reference to local variable 'y' returned [-Wreturn-local-addr]".
- The legitimate use is a wrapper that returns exactly what the wrapped call returns: `decltype(auto) get(C& c, size_t i) { return c[i]; }` returns `T&` for `vector<T>` and the proxy for `vector<bool>`.
- ❌ Common wrong answer: showing `int& f() { int x = 10; return x; }` as "the decltype(auto) danger". That function does not use `decltype(auto)`; it is a plain reference-returning function. The real trap is that one pair of parentheses silently changes the return type.
- ✅ What a strong answer adds: the ternary trap (`return b ? x : y;` with two lvalues is also `int&`) and that the same rule turns `decltype(auto) v = (x);` into a reference.

**Key takeaway:** In `decltype(auto)`, parentheses around a returned name change a value into a reference.

---

#### Q6: Does `auto&& e = 20;` create an object? What are the real lifetime extension rules?
**Difficulty:** #intermediate
**Category:** #type_deduction #lifetime
**Concepts:** #temporary_materialization #lifetime_extension #forwarding_reference

**Answer:**
Yes. `20` is a prvalue; binding a reference to it materializes a temporary `int`, and `e` (type `int&&`) names that temporary, which lives as long as `e`. Any reference that binds **directly** to a prvalue extends it, whether `const T&`, `T&&` or `auto&&`.

**Explanation:**
- `&e` is a real address, different from any other variable's.
- Extension does not pass through function calls: `const auto& r = std::max(a, 1);` dangles if `1` was chosen; `const T& r = make().get_ref();` dangles at the semicolon.
- Binding to a member of a temporary (`auto&& m = make().field;`) extends the whole temporary.
- A range-for over `make().items()` (where `items()` returns a reference) dangles before C++23.
- ❌ Common wrong answer: "`auto&& e = 20` creates no new object, it just names the literal." Literals of non-class type are not objects; materialization creates one.
- ❌ Common wrong answer: "Only `const&` extends lifetime." `auto&&` and `T&&` extend it too.
- ✅ What a strong answer adds: extension is decided at the binding site, statically; the compiler does not track references at runtime.

**Key takeaway:** Direct binding to a prvalue extends it; anything routed through a function return does not.

---

#### Q7: What are the rules for C++14 return type deduction (`auto f()`)?
**Difficulty:** #intermediate
**Category:** #type_deduction #functions
**Concepts:** #return_type_deduction #recursion #virtual

**Answer:**
The return type is deduced from the `return` statements using plain `auto` rules (so it is always a value). All returns must deduce the same type, a recursive call is allowed only after a `return` has fixed the type, virtual functions cannot use it, and the definition must be visible wherever the function is called.

**Explanation:**
- `if (b) return 1; return 2.0;`: "inconsistent deduction for auto return type: 'int' and then 'double'".
- `return n <= 0 ? 0 : f(n - 1) + 1;` as the only return: "use of 'auto f(int)' before deduction of 'auto'". Put `if (n <= 0) return 0;` first.
- `return {1, 2};` cannot deduce.
- A function declared `auto f();` in a header and defined in a `.cpp` cannot be called from other translation units: the caller needs the type.
- `auto&` or `const auto&` returns force a reference; `decltype(auto)` preserves the expression's type.
- ❌ Common wrong answer: "`auto` returns a reference when the expression is a reference." Never; plain `auto` decays.
- ✅ What a strong answer adds: deduced return types cost compile-time coupling (the body is part of the interface), so stable public APIs usually spell their types.

**Key takeaway:** `auto` return: one consistent value type, body visible, not virtual.

---

#### Q8: Why do trailing return types exist, and are they still useful after C++14?
**Difficulty:** #intermediate
**Category:** #type_deduction #functions
**Concepts:** #trailing_return_type #sfinae #lambdas

**Answer:**
In C++11 `template<class A, class B> auto add(A a, B b) -> decltype(a + b)` was needed because the parameters are not in scope before the function name. After C++14 the main uses are SFINAE on an expression, explicit lambda return types, and avoiding class-qualified nested type names.

**Explanation:**
- `-> decltype(a + b)` makes `a + b` part of the signature: if it is ill-formed for some types, the overload is removed (SFINAE). A C++14 `auto` return would instead be a hard error inside the body.
- Lambdas: `[](int x) -> long { return x; }` forces a return type when returns would disagree.
- `auto Widget::begin() -> Iterator` avoids writing `Widget::Iterator Widget::begin()`.
- Some style guides use `auto f() -> T` everywhere for alignment of function names.
- ❌ Common wrong answer: "`decltype(auto)` replaced trailing return types completely." It does not participate in SFINAE.
- ✅ What a strong answer adds: in C++20, constraints (`requires`) are the cleaner replacement for expression SFINAE.

**Key takeaway:** Trailing return types: parameters in scope, SFINAE-friendly, still handy for lambdas.

---

#### Q9: Why is `auto b = flags[0];` with `std::vector<bool> flags` a trap, and how do you fix it while keeping `auto`?
**Difficulty:** #intermediate
**Category:** #type_deduction #proxies
**Concepts:** #vector_bool #expression_templates #explicitly_typed_initializer

**Answer:**
`vector<bool>::operator[]` returns a proxy (`std::vector<bool>::reference`), so `b` is that proxy: writing `b = false` changes the vector, and it dangles if the vector dies. Fix: `auto b = static_cast<bool>(flags[0]);` or just `bool b = flags[0];`.

**Explanation:**
- The same happens with expression-template libraries: `auto r = a * b + c;` stores a lazy expression referencing operands, which may be temporaries already destroyed.
- `for (auto& b : flags)` does not compile (prvalue proxy), `for (auto&& b : flags)` does.
- C++23 `auto(flags[0])` copies the proxy; it does not convert to `bool`, so it is not a fix.
- ❌ Common wrong answer: "`auto` always gives the element type of the container." It gives the return type of `operator[]` after decay.
- ✅ What a strong answer adds: the "explicitly typed initializer idiom" (`auto x = static_cast<T>(expr);`) keeps the AAA style while documenting the intended conversion.

**Key takeaway:** `auto` deduces what the expression returns, which for proxies is not the value type.

---

#### Q10: In `auto [a, b] = p;` (with `std::pair<int, std::string> p`), what are `a` and `b`, and what is `decltype(a)`?
**Difficulty:** #intermediate
**Category:** #type_deduction #structured_bindings
**Concepts:** #structured_bindings #hidden_object #decltype

**Answer:**
The declaration creates one hidden object `e` copied from `p`; `a` and `b` are names that refer to `e.first` and `e.second`. `decltype(a)` is `int`, the member's declared type.

**Explanation:**
- `auto& [a, b] = p;` makes the hidden object a reference to `p`, so assignments through `a` modify `p`. `decltype(a)` is still `int`.
- `const auto& [k, v] = make_pair_value();` extends the returned temporary.
- In `for (auto& [key, value] : map)`, `key` is `const` because the map's `value_type` is `pair<const K, V>`.
- C++20 allows capturing structured bindings in lambdas (topic 03); C++17 did not.
- ❌ Common wrong answer: "`auto [a, b] = p;` declares two variables, each a copy." There is one copy of the whole object; for a struct with five members you copy all five even if you bind them all and use one.
- ✅ What a strong answer adds: tuple-like types (`get<i>`) bind through `std::tuple_size` / `get`, and then the names can be real reference variables internally; `decltype` still reports `tuple_element_t<i, E>`.

**Key takeaway:** Structured bindings alias one hidden object; qualifiers apply to that object.

---

#### Q11: Why does `for (const std::pair<std::string, int>& kv : m)` over a `std::map<std::string, int>` copy every element?
**Difficulty:** #intermediate
**Category:** #type_deduction #range_for
**Concepts:** #value_type #temporaries #range_loop_construct

**Answer:**
The map's element type is `std::pair<const std::string, int>`. The written type does not match, so each element is converted into a temporary `pair<std::string, int>` (copying the string) and the reference binds to that temporary.

**Explanation:**
- `const auto& kv` deduces the exact `value_type` and copies nothing.
- GCC warns with `-Wall`: "loop variable 'kv' ... binds to a temporary constructed from type 'std::pair<const std::string, int>' [-Wrange-loop-construct]".
- A pointer taken to `kv.second` points into the temporary, not into the map.
- ❌ Common wrong answer: "Spelling the type out is more precise than `auto`." Here the spelled type was wrong and caused a copy per iteration.
- ✅ What a strong answer adds: this is a strong argument for `auto` in range-for: the compiler cannot get the element type wrong.

**Key takeaway:** In range-for, `const auto&` is both shorter and more correct than a hand-written element type.

---

#### Q12: How do you find out what type the compiler deduced? Why not `typeid(x).name()`?
**Difficulty:** #beginner
**Category:** #type_deduction #tooling
**Concepts:** #static_assert #typeid #is_same

**Answer:**
Use `static_assert(std::is_same_v<decltype(x), Expected>)`, or force a compile error with an undefined template (`template<class T> struct TD; TD<decltype(x)> t;`) whose message prints the type. `typeid` discards references and top-level cv-qualifiers, and `name()` is implementation-defined.

**Explanation:**
- `const int& r = x; typeid(r) == typeid(int)` is `true`, so `typeid` cannot distinguish `auto` from `auto&` or `const auto&`.
- GCC's `name()` returns mangled names (`i`, `PKc`); demangle with `c++filt -t` or `abi::__cxa_demangle`.
- IDE hover and `__PRETTY_FUNCTION__` inside a template also work, but are compiler-specific.
- ❌ Common wrong answer: "Print `typeid(x).name()`." It gives the wrong answer for exactly the cases interviews ask about.
- ✅ What a strong answer adds: `static_assert` checks in unit tests lock down deduction behaviour of generic code.

**Key takeaway:** Test deduced types at compile time; `typeid` erases what you want to see.

---

#### Q13: What does C++23 `auto(x)` do, and why was it added?
**Difficulty:** #advanced
**Category:** #type_deduction #cpp23
**Concepts:** #decay_copy #prvalue #aliasing

**Answer:**
`auto(x)` (and `auto{x}`) creates a prvalue copy of `x` with its decayed type: a portable "decay-copy" expression. It replaces `std::decay_t<decltype(x)>(x)` when you need a temporary copy, for example to break aliasing.

**Explanation:**
- Aliasing example: `v.erase(std::remove(v.begin(), v.end(), v.front()), v.end());` passes `v.front()` by `const T&`, and that reference refers into the range being rearranged. `auto(v.front())` passes a copy instead (practice Q4 shows the wrong result).
- Passing a copy to a function that only takes `T&&`: `sink(auto(s));` keeps `s` intact.
- Arrays decay: `auto(arr)` is `int*`; `const int c` gives `int`.
- Available in GCC 12+ and Clang 15+ (checked with GCC 14 in C++23 mode).
- ❌ Common wrong answer: "`auto(x)` converts a proxy to its value type." It copies the proxy; `auto(flags[0])` is still a `vector<bool>::reference`.
- ✅ What a strong answer adds: the library spec used an exposition-only `decay-copy` for years; `auto(x)` makes it a language feature.

**Key takeaway:** `auto(x)` is a one-token way to say "a fresh copy of this".

---

#### Q14: What are the pros and cons of "almost always auto"?
**Difficulty:** #intermediate
**Category:** #type_deduction #style
**Concepts:** #aaa #readability #conversions

**Answer:**
Pros: no uninitialized variables, no accidental narrowing or conversion, exact types for iterators and lambdas, easier refactoring. Cons: the reader loses type information, and `auto` deduces proxies, `initializer_list`s, unsigned types and copies that the author did not intend.

**Explanation:**
- `int n = v.size();` silently narrows; `auto n = v.size();` keeps `size_t`, but then `auto last = v.size() - 1;` wraps to `SIZE_MAX` for an empty vector.
- `auto i = 0;` is `int`; comparing it with `v.size()` mixes signed and unsigned.
- `auto price = compute();` hides whether the result is a `double`, a fixed-point type or an `optional`.
- Common middle ground: use `auto` when the type is visible on the right side (`make_unique<T>()`, `static_cast<T>()`, `begin()`), when it is unpronounceable (lambdas), or in range-for; spell domain types and sizes.
- ❌ Common wrong answer: "`auto` has a runtime cost" or "`auto` is dynamic typing." It is resolved entirely at compile time.
- ✅ What a strong answer adds: `auto x = T{...};` gives both the type on the page and the "must be initialized" guarantee.

**Key takeaway:** `auto` removes conversion bugs but can add deduction bugs; use it where the type is obvious or irrelevant.

---

#### Q15: What does `auto` mean in a parameter list: `[](auto x)`, `template<auto N>`, `void f(auto x)`?
**Difficulty:** #intermediate
**Category:** #type_deduction #templates
**Concepts:** #generic_lambda #abbreviated_template #auto_nttp

**Answer:**
All three are templates. `[](auto x)` (C++14) is a generic lambda whose `operator()` is a template; `template<auto N>` (C++17) is a non-type template parameter whose type is deduced from the argument; `void f(auto x)` (C++20) is an abbreviated function template, equivalent to `template<class T> void f(T x)`.

**Explanation:**
- Each distinct argument type produces a separate instantiation, so the definition must be visible (header) and code size can grow.
- `void f(const auto& x)` is `template<class T> void f(const T&)`; `void f(auto&& x)` is a forwarding reference (topic 02).
- Constrained form: `void f(std::integral auto x)` (C++20 concepts).
- Inside a generic lambda you have no name for the type; use `decltype(x)` (for example `std::forward<decltype(x)>(x)`).
- ❌ Common wrong answer: "`auto` parameters accept any type at runtime, like a variant." Nothing is decided at runtime.
- ✅ What a strong answer adds: C++20 template lambdas `[]<class T>(T x)` give the type a name when you need it.

**Key takeaway:** `auto` in a parameter is shorthand for a template parameter.

---

#### Q16: What do `std::declval` and `std::invoke_result_t` do, and when do you need them with `decltype`?
**Difficulty:** #advanced
**Category:** #type_deduction #type_traits
**Concepts:** #declval #invoke_result #unevaluated_context

**Answer:**
`std::declval<T>()` produces an expression of type `T&&` without constructing anything, so you can ask `decltype` about operations on types that have no default constructor. `std::invoke_result_t<F, Args...>` names the type returned by calling `F` with `Args`.

**Explanation:**
- `using R = decltype(std::declval<A>() + std::declval<B>());` works even if `A` cannot be default-constructed.
- `declval` may only appear in unevaluated operands (`decltype`, `sizeof`, `noexcept`); odr-using it is a compile error.
- `invoke_result_t` handles member pointers and function objects uniformly (it is defined in terms of `std::invoke`). It replaced `std::result_of` (deprecated C++17, removed C++20).
- ❌ Common wrong answer: "`decltype(A() + B())` is the same." It requires default constructors and is wrong for abstract types and references.
- ✅ What a strong answer adds: `declval<T>()` returns `T&&`, so `declval<T&>()` gives an lvalue; that matters when asking about overloads on value category.

**Key takeaway:** `declval` lets `decltype` reason about expressions on types, not objects.

---

#### Q17: Why is `const auto p = &x;` not a pointer to const, and how do you write each combination with `auto`?
**Difficulty:** #beginner
**Category:** #type_deduction #pointers
**Concepts:** #const_pointer #pointer_to_const #auto_star

**Answer:**
`auto` deduces `int*`, and `const` applies to the deduced type as a whole, giving `int* const` (a const pointer to mutable `int`). For a pointer to const write `const auto* p = &x;`.

**Explanation:**
- `auto p = &x;` gives `int*`; `auto* p = &x;` gives the same but documents and enforces "pointer".
- `const auto* p = &x;` gives `const int*`: `*p = 1` is an error, `p = nullptr` is fine.
- `const auto p = &x;` gives `int* const`: `*p = 1` is fine, `p = nullptr` is an error.
- If `x` is `const int`, `auto p = &x;` is already `const int*` (low-level const is kept).
- ❌ Common wrong answer: "`const auto p` protects the pointee." It is the same rule as `const` on a typedef: `typedef int* P; const P p;` is also `int* const`.
- ✅ What a strong answer adds: with `auto*`, a later change of the initializer to a non-pointer (say, a smart pointer) becomes a compile error instead of a silent change of meaning.

**Key takeaway:** `const auto` constifies the deduced type itself; put `*` after `auto` to reach the pointee.

---

#### Q18: Why can't `auto x;` compile, and what other things can `auto` not do?
**Difficulty:** #beginner
**Category:** #type_deduction #auto
**Concepts:** #initialization #non_static_members #arrays

**Answer:**
`auto` deduces from an initializer, so a declaration without one has nothing to deduce from. `auto` is also not allowed for non-static data members, for arrays (`auto a[] = {1, 2};`), or for function parameters before C++20 (except lambdas from C++14).

**Explanation:**
- Non-static data members: `struct S { auto x = 1; };` is an error; `static inline auto x = 1;` (C++17) is fine because a static member has a single definition with an initializer.
- `auto a[] = {1, 2};` is an error: use `std::array` or `auto a = std::to_array({1, 2});` (C++20).
- Multiple declarators must agree: `auto i = 1, d = 2.0;` is an error ("inconsistent deduction for 'auto': 'int' and then 'double'").
- ❌ Common wrong answer: "`auto` members would make classes generic." Class layout must be known before member initializers are processed; use a template instead.
- ✅ What a strong answer adds: the "must be initialized" rule is one of the main safety arguments for `auto`.

**Key takeaway:** No initializer, no deduction; members and raw arrays cannot be `auto`.

---
