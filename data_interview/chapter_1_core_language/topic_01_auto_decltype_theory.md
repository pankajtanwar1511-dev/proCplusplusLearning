## TOPIC: auto, decltype and Type Deduction

### THEORY_SECTION: Core Concepts

#### 1. Mental model
- `auto` asks: "what type would a **new object** initialized from this expression have?" It answers with **template argument deduction** rules (`template<class T> void f(T)` called with the initializer).
- `decltype` asks a different question: "what is the **declared type** of this name?" or "what is the type **and value category** of this expression?" It never creates an object and never strips anything.
- `decltype(auto)` (C++14) means: "deduce like `auto`, but use the `decltype` rules on the initializer". It is the tool for "return exactly what this expression is".
- Three consequences that drive most interview questions:
  - Plain `auto` always produces a **value** (a copy or a move), never a reference, and never top-level `const`.
  - `auto&`, `const auto&` and `auto&&` produce references; only these can alias an existing object.
  - `decltype` keeps references and `const`, and for parenthesized expressions it reports the value category (`T&` for lvalues).
- Version map:

| Feature | Standard |
|---|---|
| `auto` variables, `decltype`, trailing return types | C++11 |
| Return type deduction (`auto f()`), `decltype(auto)`, generic lambdas (`[](auto x)`) | C++14 |
| `auto x{1}` deduces `int` (N3922), structured bindings, `template<auto V>` | C++17 |
| `auto` function parameters (abbreviated templates), `std::remove_cvref_t` | C++20 |
| `auto(x)` / `auto{x}` decay-copy, deducing `this` | C++23 |

#### 2. Plain auto: the by-value rules
- `auto x = expr;` behaves like `template<class T> void f(T); f(expr);` and `x` gets type `T`.
- What plain `auto` removes:
  - References: `int& r = i; auto a = r;` gives `int` (a copy).
  - **Top-level** `const` / `volatile`: `const int c = 1; auto a = c;` gives `int`.
  - Arrays decay to pointers: `int arr[3]; auto a = arr;` gives `int*`.
  - Functions decay to function pointers: `auto fp = std::puts;` gives `int(*)(const char*)`.
- What plain `auto` keeps:
  - **Low-level** `const` (the pointee): `const int* p = &c; auto a = p;` gives `const int*`.
  - `const char s[] = "hi"; auto p = s;` gives `const char*` (the elements were const).
- Adding qualifiers yourself:
  - `const auto x = expr;` makes `x` itself const.
  - `auto* p = &x;` documents "this is a pointer" and fails to compile if the initializer is not a pointer.
  - `const auto p = &x;` makes the **pointer** const (`int* const`), not the pointee. For a const pointee write `const auto* p` or `auto const* p`.
- Why "copy" matters: `auto name = widget.name();` where `name()` returns `const std::string&` **copies the string**. Use `const auto&` when you want to observe.

#### 3. auto&, const auto& and auto&&
| Declaration | Binds to lvalue | Binds to rvalue | Keeps `const` of the referent | Typical use |
|---|---|---|---|---|
| `auto& r = e;` | ✅ | ❌ (compile error) | ✅ (`const int` gives `const int&`) | Modify elements in place |
| `const auto& r = e;` | ✅ | ✅ (extends a temporary) | Always const | Read-only observation |
| `auto&& r = e;` | ✅ (becomes `U&`) | ✅ (becomes `U&&`) | ✅ | Generic code, proxies, "bind to anything" |

- `auto&` deduction is like `template<class T> void f(T&)`: the `const` of the argument becomes part of `T`, so `auto& r = c;` with `const int c` gives `const int&`. Nothing is dropped except the reference you already wrote.
- `auto&&` is a **forwarding reference**: for an lvalue `auto` deduces `U&` and `U& &&` collapses to `U&`; for an rvalue `auto` deduces `U` and the result is `U&&`. Details and collapsing rules: see topic 02.
- `auto&& e = 20;` **does** create an object: the prvalue `20` is materialized into a temporary `int`, and `e` (type `int&&`) binds to it. The temporary lives as long as `e`.
- Lifetime extension rules (the real rule, not the folklore):
  - A temporary is extended when a reference binds **directly** to it: `const T&`, `T&&` and `auto&&` all qualify. It is not about `const`.
  - Binding to a member of a temporary (`auto&& m = make().member;`) extends the **whole** temporary.
  - Not extended through a function call: `const auto& r = std::max(1, 2);` (returns a reference to a parameter) or `const auto& s = make().get_ref();` dangle at the end of the statement.
  - Not extended through a member function returning a reference into `*this`.
- Low-latency code style:
  - `const auto&` for reading big objects, `auto&` for modifying, plain `auto` for cheap values (ints, pointers, iterators, `string_view`).
  - `auto&&` in range-for when the element type may be a proxy (see section 7).

#### 4. Braced initializers with auto
- The rules changed in C++17 (N3922, applied retroactively by GCC and Clang to C++11/14 modes as a defect report):

| Declaration | C++17 result |
|---|---|
| `auto a = {1, 2, 3};` | `std::initializer_list<int>` |
| `auto b = {5};` | `std::initializer_list<int>` |
| `auto c{5};` | `int` (before N3922 it was `initializer_list<int>`) |
| `auto d{1, 2};` | Compile error: direct-list-init of `auto` needs exactly one element |
| `auto e = {1, 2.0};` | Compile error: conflicting element types (`int` vs `double`) |

- The `=` is what decides: **copy-list-initialization** (`auto x = {...}`) deduces `std::initializer_list`; **direct-list-initialization** (`auto x{...}`) with one element deduces that element's type.
- Templates are stricter: `template<class T> void f(T); f({1, 2});` does **not** deduce `initializer_list`; a braced list is a non-deduced context (topic 02). `auto` is the one place with the special rule.
- Return type deduction also refuses braces: `auto f() { return {1, 2}; }` is an error.
- The safe habit: `auto x = 5;` or `auto x = T{5};` (spell the type on the right when it matters). Avoid `auto x{...}` in code that must also compile on very old compilers.

#### 5. decltype: name versus expression
- Two different rules, chosen by the syntax of the operand:
  - **Unparenthesized id-expression or member access** (`decltype(x)`, `decltype(s.m)`): the **declared type** of the entity, exactly as written, references and `const` included.
  - **Any other expression** (including `(x)`): `T&` for lvalues, `T&&` for xvalues, `T` for prvalues.

| Expression | Result | Why |
|---|---|---|
| `int x; decltype(x)` | `int` | Declared type |
| `decltype((x))` | `int&` | `(x)` is an lvalue expression |
| `const int& cr = x; decltype(cr)` | `const int&` | Declared type, reference kept |
| `decltype(x + 1)` | `int` | prvalue |
| `decltype(std::move(x))` | `int&&` | xvalue |
| `decltype(10)` / `decltype((10))` | `int` / `int` | prvalue, parentheses change nothing here |
| `decltype(*p)` (`int* p`) | `int&` | `*p` is an lvalue |
| `decltype(arr[0])` | `int&` | Subscript is an lvalue |

- `decltype` is an **unevaluated operand**: `decltype(f())` does not call `f`; `decltype(i++)` does not increment.
- The value-category taxonomy and `decltype((expr))` as a category test are covered in Memory & Ownership, topic 03. Here `decltype` is the **deduction tool**: to declare a variable "of the same type as", to write return types, and to feed `std::forward<decltype(x)>(x)` in generic lambdas.
- `std::declval<T>()` produces an expression of type `T&&` for use inside `decltype` when you have no object: `decltype(std::declval<A>() + std::declval<B>())`. Usable only in unevaluated contexts.

#### 6. Return type deduction, trailing return types, decltype(auto)
- C++11 trailing return type: `auto add(A a, B b) -> decltype(a + b)`. The parameters are in scope after `->`, which is why the return type had to trail.
- Still useful in C++14+:
  - Return types that mention parameters for SFINAE (the expression is checked in the immediate context).
  - Lambdas with an explicit return type: `[](int x) -> long { ... }`.
  - Member functions returning nested types: `auto Widget::find() -> Iter` avoids `Widget::Iter` before the name.
- C++14 `auto f()` deduces the return type from `return` statements using **plain `auto` rules**: it returns a value, never a reference.
- Rules for deduced return types:
  - All `return` statements must deduce the **same** type: `if (b) return 1; return 2.0;` is an error ("inconsistent deduction for auto return type: 'int' and then 'double'").
  - Recursion works only after a `return` has fixed the type: `if (n <= 0) return 0; return f(n - 1) + 1;` compiles; a single `return n <= 0 ? 0 : f(n - 1) + 1;` does not ("use of 'auto f(int)' before deduction of 'auto'").
  - Virtual functions cannot have a deduced return type.
  - The definition must be visible at the call site, so deduced return types belong in headers or in the same TU.
  - `return {1, 2};` cannot deduce.
- `decltype(auto)` return applies `decltype` to the returned expression:
  - `return x;` (unparenthesized name of a local) gives the declared type `int`.
  - `return (x);` gives `int&`: a reference to a local, dangling, UB on use. GCC warns "reference to local variable 'x' returned".
  - `return v[i];` gives `T&` (what `operator[]` returns): correct for a forwarding wrapper.
- When to use which:

| Return spelled as | Returns | Use for |
|---|---|---|
| `auto` | A value (decayed copy) | Default for computed results |
| `auto&` / `const auto&` | Always an lvalue reference | Getters into `*this` |
| `decltype(auto)` | Exactly what the expression is | Forwarding wrappers that must preserve references |
| `-> decltype(expr)` | Same as `decltype(auto)`, spelled out | C++11, SFINAE on the expression |

#### 7. Proxy types: when auto deduces the wrong thing
- Some `operator[]` or arithmetic operators return a **proxy object** instead of the type you think:
  - `std::vector<bool>::operator[]` returns `std::vector<bool>::reference` (a bit reference), not `bool&`.
  - Expression-template libraries (Eigen, Blaze, valarray-style code) return a lazy expression object from `a + b`.
  - `std::bitset::operator[]` returns `bitset::reference`.
- `auto b = flags[0];` stores the proxy:
  - Writing through it (`b = false;`) modifies the vector, which surprises code that thinks it has a copy.
  - If the container dies first, the proxy dangles.
  - With expression templates, `auto sum = a + b;` keeps references to `a` and `b` (or to temporaries that are already gone) and recomputes on every use.
- Fixes:
  - Spell the type: `bool b = flags[0];`.
  - Keep `auto` but force the conversion: `auto b = static_cast<bool>(flags[0]);` (the "explicitly typed initializer idiom").
  - C++23: `auto(flags[0])` does **not** help here: it decay-copies the proxy, it does not convert to `bool`.
- `for (auto& x : vec_of_bool)` does not compile (a prvalue proxy cannot bind to `auto&`); `for (auto&& x : vec_of_bool)` does. That is why generic code uses `auto&&` in range-for.
- `vector<bool>` itself (bit packing, no `data()`, thread-safety) is covered in STL & Templates, topic 05.

#### 8. Structured bindings: what the names really are
- `auto [a, b] = expr;` (C++17) does **not** declare two variables. It declares one hidden object `e` initialized from `expr` (using the `auto` rules), and `a`, `b` are **names for its members** (or tuple elements).
- The qualifiers apply to the hidden object:
  - `auto [a, b] = p;` copies `p`; `a` and `b` refer into the copy.
  - `auto& [a, b] = p;` binds the hidden reference to `p`; `a = 10` modifies `p.first`.
  - `const auto& [a, b] = make_pair_func();` extends the returned temporary.
- `decltype(a)` is the **declared type of the member**, not a reference type, even though `a` refers into the hidden object: for `std::pair<int, std::string>`, `decltype(a)` is `int`.
- Restrictions:
  - No explicit types per name (`auto [int a, b]` is not valid), no nesting.
  - C++17: cannot capture a structured binding in a lambda; C++20 allows it (see topic 03).
  - Cannot be `constexpr` (C++26 relaxes some of this).
- Typical use: `for (const auto& [key, value] : map)`: no copies, and `key` is `const` because the map's `value_type` is `pair<const K, V>`.

#### 9. Type transformation tools and inspecting deduced types
| Tool | Does | Since |
|---|---|---|
| `std::decay_t<T>` | What plain `auto` / pass-by-value would produce: strips ref and cv, array to pointer, function to pointer | C++14 (`decay` C++11) |
| `std::remove_cvref_t<T>` | Strips ref and cv only; arrays stay arrays | C++20 |
| `std::remove_reference_t<T>` | Strips only the reference | C++14 |
| `std::declval<T>()` | Fake expression of type `T&&` for `decltype` | C++11 |
| `std::invoke_result_t<F, Args...>` | Result type of calling `F` with `Args` | C++17 |
| `std::common_type_t<A, B>` | Type of `true ? a : b` after decay | C++14 |
| `auto(x)` | A prvalue copy of `x` with decayed type | C++23 |

- The difference between `decay_t` and `remove_cvref_t` (and when constraints need them) is covered in STL & Templates, topic 11.
- `auto(x)` (C++23) creates a **prvalue copy** of `x`: useful to pass a copy into a function that takes `T&&` or to break aliasing:
  - `v.erase(std::remove(v.begin(), v.end(), auto(v.front())), v.end());` (without the copy, `v.front()` is a reference into the range being modified).
  - Before C++23: `std::decay_t<decltype(x)>(x)`, which is longer and wrong for some types.
- Seeing what the compiler deduced:
  - `static_assert(std::is_same_v<decltype(x), const int&>);` is the reliable test.
  - The "TD trick": `template<class T> struct TD; TD<decltype(x)> td;` produces a compile error naming the type.
  - **Not** `typeid(x).name()`: `typeid` ignores references and top-level cv-qualifiers, so `const int&` and `int` print the same (and GCC prints mangled names like `i`).

#### 10. auto everywhere? Trade-offs, auto parameters
- Arguments for "almost always auto" (AAA):
  - No uninitialized variables: `auto x;` does not compile.
  - No accidental conversions: `int n = v.size();` silently narrows; `auto n = v.size();` keeps `size_t`.
  - Exact types for iterators, lambdas, and expression results that are unpronounceable (a lambda's closure type has no name).
  - Refactoring: changing a return type does not require editing every caller.
- Arguments against, and the real traps:
  - Hides the type for the reader: `auto r = compute();` is it a `double`, a `Money`, an `optional`?
  - Proxies (section 7) and unexpected `initializer_list` (section 4).
  - Unsigned surprises: `auto n = v.size() - 1;` is `size_t` and wraps to a huge number when `v` is empty.
  - `auto i = 0;` is `int`, so `for (auto i = 0; i < v.size(); ++i)` mixes signed and unsigned (`-Wsign-compare`).
  - Silent copies: `auto s = obj.name();` copies a string returned by reference.
- Guideline: use `auto` when the type is obvious from the right side (`make_unique<T>`, casts, iterators, lambdas) or irrelevant; spell the type when it carries meaning (units, money, sizes).
- `auto` in parameter positions is **template** syntax, not dynamic typing:
  - C++14 generic lambda `[](auto x) { ... }` has a templated `operator()`.
  - C++17 `template<auto V>` deduces a non-type template parameter's type.
  - C++20 abbreviated function template `void log(const auto& x)` is exactly `template<class T> void log(const T& x)`: one instantiation per argument type, definition must be visible (header).

#### 11. Misconceptions to unlearn
- ❌ "`auto` copies the declared type of the initializer." ✅ It applies by-value deduction: references, top-level `const` and array/function types are removed.
- ❌ "`auto&& e = 20;` creates no new object." ✅ A temporary is materialized and lifetime-extended; `e` is `int&&` naming that object.
- ❌ "Only `const&` extends a temporary's lifetime." ✅ Any reference binding directly to a prvalue does (`const T&`, `T&&`, `auto&&`); none extends through a function return.
- ❌ "`auto x{5}` is an `initializer_list`." ✅ Since C++17 (N3922) it is `int`; only `auto x = {5}` gives an `initializer_list`.
- ❌ "Parentheses in `decltype((x))` add a reference." ✅ They turn a name into an lvalue expression, and the expression rule gives `T&` for lvalues; `decltype((10))` is still `int`.
- ❌ "`decltype(auto)` is a safer `auto`." ✅ It is the more dangerous one: `return (local);` returns a dangling reference.
- ❌ "`auto` return type can return a reference if the expression is one." ✅ Plain `auto` always returns a value; use `decltype(auto)` or `auto&`.
- ❌ "`auto b = vec_of_bool[0];` is a `bool`." ✅ It is a proxy referring into the vector.
- ❌ "`auto [a, b] = p;` declares two copies." ✅ It declares one copy of `p`; `a` and `b` are names for its members.
- ❌ "`typeid(x).name()` shows the deduced type." ✅ It drops references and top-level cv; use `static_assert(std::is_same_v<...>)`.
- ❌ "`auto` makes C++ dynamically typed." ✅ Every `auto` is resolved at compile time; `auto` parameters are templates.

### EDGE_CASES: Traps and Misconceptions

#### Edge Case 1: One brace, two meanings
- `auto a = {5};` is `std::initializer_list<int>`, `auto b{5};` is `int`. Same characters, different types.
- `auto c{1, 2};` fails ("direct-list-initialization of 'auto' requires exactly one element"); `auto d = {1, 2.0};` fails (element types conflict).
- Passing `a` to a function expecting `int` fails with a confusing error far from the declaration.
- Rule: write `auto x = 5;` for a value and `std::initializer_list<int> il = {...};` (or a container) when you mean a list.

#### Edge Case 2: auto silently copies what a getter returns by reference
- `const std::string& name() const;` then `auto n = obj.name();` makes a copy (top-level reference dropped). In a loop over a large container this is an allocation per iteration.
- The reverse trap: `auto& n = obj.name();` is fine, but `auto& v = obj.values()` where `values()` returns **by value** does not compile (a prvalue cannot bind to non-const `auto&`), and `const auto& v = obj.values();` silently binds to a temporary copy (extended, but modifications to `obj` are not seen).
- Rule: look at what the function returns before choosing `auto`, `const auto&` or `auto&&`.

#### Edge Case 3: Range-for over a map with the "obvious" element type
- `std::map<std::string, int>::value_type` is `std::pair<const std::string, int>`.
- `for (const std::pair<std::string, int>& kv : m)` compiles, but each element is **converted** into a temporary `pair<std::string, int>` (a string copy per iteration) and `kv` binds to that temporary.
- `&kv.second != &m.begin()->second`: writing through a `const_cast` or keeping a pointer to `kv` gives wrong results.
- GCC (`-Wall`, `-Wrange-loop-construct`) warns: "loop variable 'kv' ... binds to a temporary constructed from type 'std::pair<const ...>'".
- Fix: `for (const auto& kv : m)` or `for (const auto& [key, value] : m)`.

#### Edge Case 4: The bool that writes back
- `std::vector<bool> flags{true, true}; auto f = flags[0]; f = false;` changes `flags[0]` to `false`: `f` is a `vector<bool>::reference` proxy.
- If `flags` is a local of a function that returns `f`, the proxy dangles.
- With expression templates, `auto r = a * b + c;` stores a lazy expression that references operands which may already be destroyed.
- Fix: `bool f = flags[0];` or `auto f = static_cast<bool>(flags[0]);`.

#### Edge Case 5: decltype(auto) and the extra parentheses
- `decltype(auto) f() { int y = 3; return (y); }` returns `int&` to a destroyed local. GCC warns "reference to local variable 'y' returned [-Wreturn-local-addr]"; calling it and reading the result is UB.
- `return y;` returns `int`. The only difference is a pair of parentheses.
- Same trap with a member: `decltype(auto) get() const { return (value_); }` returns `const int&`, which is fine for a member but dangles if called on a temporary object.
- Also with the ternary: `decltype(auto) pick(bool b) { int x = 1, y = 2; return b ? x : y; }` returns `int&` (both operands lvalues of the same type make the conditional an lvalue).

#### Edge Case 6: Deduced return type with mixed returns or early recursion
- `auto f(bool b) { if (b) return 1; return 2.0; }`: error, `int` and then `double`. The fix is to make the returns agree (`return 1.0;`) or to spell the return type.
- `auto g(int n) { return n <= 0 ? 0 : g(n - 1) + 1; }`: error, `g` is used before its return type is known. Put a non-recursive `return` first.
- `struct B { virtual auto v(); };`: error, virtual functions cannot have deduced return types (the vtable slot needs a type before the definition is seen).

#### Edge Case 7: auto and unsigned arithmetic
- `auto last = v.size() - 1;` is `std::size_t`. For an empty vector it wraps to `18446744073709551615` (64-bit `size_t`): a loop `for (std::size_t i = 0; i <= last; ++i)` then reads far out of bounds.
- `for (auto i = 0; i < v.size(); ++i)`: `i` is `int`, the comparison is signed vs unsigned (`-Wsign-compare` in `-Wall` for C++). With more than `INT_MAX` elements `++i` overflows (UB).
- C++20 `std::ssize(v)` returns a signed size; or iterate with range-for.

#### Edge Case 8: Range-for over a temporary's member
- `for (int x : make_holder().items())` where `items()` returns `const std::vector<int>&` into the holder.
- The range-for stores `auto&& __range = make_holder().items();`. Only the reference **returned by `items()`** is bound; the `Holder` temporary dies at the end of that initialization, so the loop iterates a destroyed vector: UB.
- C++23 (P2718) extends all temporaries in the range-initializer to the end of the loop. Not implemented in GCC 14 (verified: still dangles with `-std=c++23`); GCC 11 C++20 dangles too.
- Fix before C++23: `auto holder = make_holder(); for (int x : holder.items())`, or C++20 range-for with init-statement: `for (auto h = make_holder(); int x : h.items())`.

#### Edge Case 9: typeid lies about deduced types
- `const int& r = x; typeid(r) == typeid(int)` is `true`: `typeid` removes references and top-level cv-qualifiers before it looks.
- `typeid(T).name()` is implementation-defined; GCC prints mangled names (`i`, `PKc`).
- To test a deduction, use `static_assert(std::is_same_v<decltype(r), const int&>)` or the incomplete-template trick.

### CODE_EXAMPLES: Practical Demonstrations

#### Example 1: What plain auto, auto& and auto&& deduce
- Every line is checked by the compiler with `static_assert`; the program only prints if all of them hold.
```cpp
#include <iostream>
#include <type_traits>

int value() { return 7; }

int main() {
    int x = 1;
    const int cx = 2;
    const int& rx = x;
    int arr[3] = {1, 2, 3};
    const char text[] = "hi";

    auto a1 = cx;          // top-level const dropped
    auto a2 = rx;          // reference and const dropped
    auto a3 = arr;         // array decays
    auto a4 = text;        // low-level const kept
    auto a5 = value;       // function decays to pointer
    static_assert(std::is_same_v<decltype(a1), int>);
    static_assert(std::is_same_v<decltype(a2), int>);
    static_assert(std::is_same_v<decltype(a3), int*>);
    static_assert(std::is_same_v<decltype(a4), const char*>);
    static_assert(std::is_same_v<decltype(a5), int (*)()>);

    auto& r1 = cx;         // const kept: const int&
    auto& r2 = arr;        // no decay: reference to array
    static_assert(std::is_same_v<decltype(r1), const int&>);
    static_assert(std::is_same_v<decltype(r2), int (&)[3]>);

    auto&& f1 = x;         // lvalue: int&
    auto&& f2 = cx;        // const lvalue: const int&
    auto&& f3 = value();   // prvalue: int&& bound to a temporary
    static_assert(std::is_same_v<decltype(f1), int&>);
    static_assert(std::is_same_v<decltype(f2), const int&>);
    static_assert(std::is_same_v<decltype(f3), int&&>);

    const auto p = &x;     // pointer is const, pointee is not
    *p = 10;
    static_assert(std::is_same_v<decltype(p), int* const>);

    std::cout << "all deductions as expected, x=" << x
              << " sizeof(a3)=" << sizeof(a3) << " sizeof(r2)=" << sizeof(r2) << '\n';
}
```
- Output: `all deductions as expected, x=10 sizeof(a3)=8 sizeof(r2)=12` (x86-64: pointer 8 bytes, `int[3]` 12 bytes).
- `const auto p` made the **pointer** const; `*p = 10` is legal.

#### Example 2: auto&& binds to a temporary and keeps it alive
- Shows that a new object exists, when it is destroyed, and that extension does not pass through a function return.
```cpp
#include <iostream>

struct Tracer {
    int id;
    explicit Tracer(int i) : id(i) { std::cout << "ctor " << id << '\n'; }
    ~Tracer() { std::cout << "dtor " << id << '\n'; }
};

Tracer make(int i) { return Tracer(i); }
const Tracer& pass(const Tracer& t) { return t; }

int main() {
    int x = 5;
    auto&& e = 20;                        // materialized temporary int
    std::cout << "distinct object: " << (&e != &x) << '\n';
    {
        auto&& t = make(1);               // extended to the end of this block
        std::cout << "using " << t.id << '\n';
    }
    std::cout << "--\n";
    const Tracer& bad = pass(make(2));    // NOT extended: dies at the ';'
    std::cout << "after pass, bad refers to a dead object\n";
    (void)bad;                            // reading bad.id would be UB
}
```
- Output:
```
distinct object: 1
ctor 1
using 1
dtor 1
--
ctor 2
dtor 2
after pass, bad refers to a dead object
```
- `make(1)` is extended by `auto&&` exactly like `const auto&` would; `const` is not the reason.
- `pass(make(2))`: the temporary is bound to a **parameter**; the returned reference is not a direct binding to a prvalue, so nothing is extended.

#### Example 3: auto vs decltype(auto) in a forwarding getter
- A wrapper that should return whatever the wrapped container returns: a reference for `std::vector<int>`, a proxy for `std::vector<bool>`.
```cpp
#include <iostream>
#include <type_traits>
#include <vector>

template <class C>
auto at_copy(C& c, std::size_t i) { return c[i]; }            // plain auto: a value

template <class C>
decltype(auto) at_exact(C& c, std::size_t i) { return c[i]; } // exactly what c[i] is

int main() {
    std::vector<int> v{1, 2, 3};
    static_assert(std::is_same_v<decltype(at_copy(v, 0)), int>);
    static_assert(std::is_same_v<decltype(at_exact(v, 0)), int&>);

    at_exact(v, 0) = 100;      // writes into v
    // at_copy(v, 1) = 200;    // error: lvalue required (assigning to a prvalue int)
    std::cout << v[0] << '\n';

    std::vector<bool> b{false, false};
    at_exact(b, 1) = true;     // returns vector<bool>::reference, still writes through
    std::cout << std::boolalpha << b[1] << '\n';
}
```
- Output:
```
100
true
```
- `decltype(auto)` is right here because `c[i]` is an expression whose type is already "a reference when it should be". It becomes dangerous only when the expression is a parenthesized local.

#### Example 4: Return type deduction rules
- Trailing return types, consistent returns, and recursion after the first `return`.
```cpp
#include <iostream>
#include <type_traits>

template <class A, class B>
auto add(A a, B b) -> decltype(a + b) { return a + b; }    // C++11 style

auto ratio(int a, int b) {                                  // C++14
    if (b == 0) return 0.0;                                 // double
    return static_cast<double>(a) / b;                      // double: consistent
}

auto depth(int n) {
    if (n <= 0) return 0;          // fixes the return type as int first
    return depth(n - 1) + 1;       // recursion is fine after that
}

int main() {
    static_assert(std::is_same_v<decltype(add(1, 2.5)), double>);
    static_assert(std::is_same_v<decltype(add('a', 1)), int>);   // char promoted
    std::cout << add(1, 2.5) << ' ' << ratio(1, 4) << ' ' << depth(5) << '\n';
}
```
- Output: `3.5 0.25 5`.
- `add('a', 1)` is `int`: `char + int` undergoes integral promotion (topic 07).
- Writing `if (b == 0) return 0;` in `ratio` would be a compile error (`int` and then `double`).

#### Example 5: The proxy trap and the explicitly typed initializer
- A minimal expression template shows why `auto` and lazy objects do not mix.
```cpp
#include <iostream>
#include <vector>

struct Vec { std::vector<double> d; };

struct Sum {                                  // lazy "a + b": stores references
    const Vec& a;
    const Vec& b;
    double operator[](std::size_t i) const { return a.d[i] + b.d[i]; }
    operator Vec() const {                    // evaluate on conversion
        Vec r;
        for (std::size_t i = 0; i < a.d.size(); ++i) r.d.push_back((*this)[i]);
        return r;
    }
};
Sum operator+(const Vec& a, const Vec& b) { return {a, b}; }

int main() {
    Vec x{{1, 2}}, y{{10, 20}};
    auto lazy = x + y;                        // Sum, not Vec: references x and y
    Vec eager = x + y;                        // converted now
    auto eager2 = static_cast<Vec>(x + y);    // keeps auto, forces evaluation
    x.d[0] = 100;                             // change an operand afterwards
    std::cout << lazy[0] << ' ' << eager.d[0] << ' ' << eager2.d[0] << '\n';

    std::vector<bool> flags{true, true};
    auto f = flags[0];                        // vector<bool>::reference
    f = false;                                // writes into flags
    bool g = flags[1];                        // a real bool
    g = false;                                // changes only the copy
    std::cout << flags[0] << flags[1] << ' ' << g << '\n';
}
```
- Output:
```
110 11 11
01 0
```
- `lazy` recomputed with the changed operand; had `x` been a temporary, it would dangle.
- `static_cast<T>(expr)` keeps the left side as `auto` and documents the intended type.

#### Example 6: Structured bindings alias a hidden object
- The qualifier applies to the hidden object, not to the names.
```cpp
#include <iostream>
#include <map>
#include <string>
#include <type_traits>
#include <utility>

int main() {
    std::pair<int, std::string> p{1, "one"};

    auto [a, s] = p;          // hidden copy of p
    a = 10;
    auto& [ra, rs] = p;       // hidden reference to p
    ra = 20;
    std::cout << p.first << '\n';

    static_assert(std::is_same_v<decltype(a), int>);    // member's declared type
    static_assert(std::is_same_v<decltype(ra), int>);   // still int, not int&

    std::map<std::string, int> counts{{"a", 1}, {"b", 2}};
    for (auto& [key, value] : counts) {
        value *= 10;          // modifies the map
        // key += "x";        // error: key is const (value_type is pair<const K, V>)
    }
    for (const auto& [key, value] : counts) std::cout << key << '=' << value << ' ';
    std::cout << '\n';
}
```
- Output:
```
20
a=10 b=20 
```
- `decltype(ra)` is `int` even though `ra` refers into `p`: a structured binding is a name for a member, and `decltype` reports the member's declared type.

#### Example 7: Counting the hidden copies in range-for over a map
- A string type that counts copies exposes the `pair<std::string, int>` conversion.
```cpp
#include <iostream>
#include <map>
#include <string>
#include <utility>

struct Key {
    std::string s;
    static inline int copies = 0;
    Key(const char* c) : s(c) {}
    Key(const Key& o) : s(o.s) { ++copies; }
    bool operator<(const Key& o) const { return s < o.s; }
};

int main() {
    std::map<Key, int> m{{"x", 1}, {"y", 2}, {"z", 3}};
    Key::copies = 0;

    for (const std::pair<Key, int>& kv : m) (void)kv;      // wrong element type
    std::cout << "pair<Key,int>&:       " << Key::copies << " copies\n";

    Key::copies = 0;
    for (const auto& kv : m) (void)kv;                      // pair<const Key, int>
    std::cout << "const auto&:          " << Key::copies << " copies\n";

    Key::copies = 0;
    for (auto kv : m) (void)kv;                             // copy by design
    std::cout << "auto:                 " << Key::copies << " copies\n";
}
```
- Output:
```
pair<Key,int>&:       3 copies
const auto&:          0 copies
auto:                 3 copies
```
- The "explicit" type was the expensive one. `const auto&` gets the exact `value_type`.
- GCC 11 `-Wall` flags the first loop: "loop variable 'kv' of type 'const std::pair<Key, int>&' binds to a temporary constructed from type 'std::pair<const Key, int>' [-Wrange-loop-construct]". Read that warning as "hidden copy per iteration".

### QUICK_REFERENCE: Cheat Sheet

#### What each spelling deduces
| Initializer | `auto` | `auto&` | `const auto&` | `auto&&` | `decltype(auto)` |
|---|---|---|---|---|---|
| `int x` | `int` | `int&` | `const int&` | `int&` | `int` |
| `const int cx` | `int` | `const int&` | `const int&` | `const int&` | `const int` |
| `const int& r` | `int` | `const int&` | `const int&` | `const int&` | `const int&` |
| `42` (prvalue) | `int` | error | `const int&` | `int&&` | `int` |
| `std::move(x)` | `int` | error | `const int&` | `int&&` | `int&&` |
| `int arr[3]` | `int*` | `int(&)[3]` | `const int(&)[3]` | `int(&)[3]` | `int[3]` (copy-init from an array: error) |
| `(x)` | `int` | `int&` | `const int&` | `int&` | `int&` |

#### Braces
| Declaration | Type |
|---|---|
| `auto a = {1, 2};` | `initializer_list<int>` |
| `auto b = {1};` | `initializer_list<int>` |
| `auto c{1};` | `int` (C++17 / N3922) |
| `auto d{1, 2};` | error |
| `f({1, 2})` with `template<class T> void f(T)` | error, non-deduced |

#### Return types
| Spelling | Result | Trap |
|---|---|---|
| `auto f()` | Value | Mixed return types are an error |
| `decltype(auto) f()` | Exact expression type | `return (local);` dangles |
| `auto f() -> decltype(e)` | Exact expression type | Verbose; SFINAE-friendly |
| `auto& f()` | Lvalue reference | Cannot return a prvalue |

#### Interview one-liners
| Question | Answer |
|---|---|
| What does plain `auto` drop? | Reference, top-level cv; arrays and functions decay |
| `auto` vs `decltype`? | `auto`: type of a new copy; `decltype`: declared type or expression type + category |
| `decltype(x)` vs `decltype((x))`? | Declared type vs `T&` (lvalue expression) |
| `auto x{1}` type? | `int` since C++17; `auto x = {1}` is `initializer_list<int>` |
| Does `auto&& e = 20;` make an object? | Yes, a lifetime-extended temporary |
| What extends a temporary? | Any reference binding directly to it; never through a function return |
| When `decltype(auto)`? | Forwarding wrappers that must return references unchanged |
| Danger of `decltype(auto)`? | `return (local);` returns a dangling reference |
| `auto b = vbool[0];` | A proxy that writes back and can dangle; use `bool` or `static_cast<bool>` |
| `auto [a, b] = p;` | One hidden copy; `a`, `b` name its members |
| Inspect a deduced type? | `static_assert(is_same_v<...>)`, never `typeid` |
| `auto(x)` (C++23)? | Prvalue decay-copy of `x` |
| `void f(auto x)` (C++20)? | An abbreviated function template |
