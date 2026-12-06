## TOPIC: Modern C++ Language Features (C++11 to C++23)

### THEORY_SECTION: Core Concepts

#### 1. Mental model
- "Modern C++" questions test two things: **do you know what each feature is for**, and **do you know its trap**. Every feature below is listed with both.
- Each standard has a theme:
  - C++11: the big one (move semantics, `auto`, lambdas, `nullptr`, `enum class`, brace initialization, `constexpr`, threads).
  - C++14: polish (generic lambdas, relaxed `constexpr` with loops and locals, `make_unique`, `[[deprecated]]`).
  - C++17: convenience (structured bindings, `if` with initializer, `[[nodiscard]]`, `std::optional`/`variant`, inline variables, guaranteed elision, defined evaluation order for some operators).
  - C++20: the second big one (concepts, ranges, coroutines, modules, `<=>`, designated initializers, `std::format`, `consteval`).
  - C++23: completion (deducing `this`, `std::print`, `std::expected`, `std::generator`, `std::unreachable`, `std::to_underlying`).
- Version map for the features owned by this topic (others are cross-referenced):

| Feature | Standard | Covered in |
|---|---|---|
| Brace initialization, `std::initializer_list` | C++11 | here |
| `nullptr`, `enum class` | C++11 | here |
| Delegating and inheriting constructors | C++11 | here |
| `[[noreturn]]` / `[[deprecated]]` | C++11 / C++14 | here |
| Relaxed `constexpr` (loops, locals) | C++14 | STL and Templates, topic 12 |
| Structured bindings, `if`/`switch` initializer | C++17 | here (binding types: topic 01) |
| `[[nodiscard]]`, `[[maybe_unused]]`, `[[fallthrough]]` | C++17 | here |
| `[[nodiscard("reason")]]`, `[[likely]]`, `[[unlikely]]` | C++20 | here |
| `<=>` and defaulted `==` | C++20 | here |
| Designated initializers, `using enum`, range-for initializer | C++20 | here |
| Ranges and views | C++20 (more in C++23) | here |
| `std::format`, `std::source_location` | C++20 | here |
| Coroutines, modules | C++20 | here (overview) |
| Deducing `this`, `std::print`, `std::to_underlying`, `std::unreachable` | C++23 | here (`unreachable`: topic 10) |
| Fold expressions, CTAD, concepts | C++17 / C++20 | STL and Templates, topics 10 and 11 |
| `std::span`, `std::expected` | C++20 / C++23 | STL and Templates, topics 02 and 03 |

- Compiler support matters in interviews: GCC 11 has most of C++20 but no `<format>`; `std::format` arrived in GCC 13, `std::print` and deducing `this` in GCC 14. Examples below say which compiler was used.

#### 2. Brace ("uniform") initialization and its one big trap
- Braces work almost everywhere (C++11): variables, members, temporaries, return values, `new` expressions, aggregates.
- Benefits:
  - No most vexing parse: `Timer t();` declares a **function** (GCC: "empty parentheses were disambiguated as a function declaration"); `Timer t{};` is an object.
  - Narrowing is rejected: `int i{2.5};` is an error. (GCC 11 only warns for non-constant narrowing such as `int i{d};`; Clang errors. Details in topic 07.)
  - `T x{};` value-initializes: zero for scalars, default constructor for classes.
- The trap: if a class has a `std::initializer_list` constructor, **any** non-empty braced list tries it first, even when another constructor fits better.

| Expression | Result |
|---|---|
| `std::vector<int> v(3, 4);` | 3 elements, each 4 |
| `std::vector<int> v{3, 4};` | 2 elements: 3 and 4 |
| `std::vector<int> v(3);` / `v{3}` | 3 zeros / one element 3 |
| `std::vector<std::string> v{3};` | 3 empty strings (an `int` is not a `string`, so the list constructor is not viable and overload resolution falls back) |
| `Widget w{};` | Default constructor, **not** an empty `initializer_list` |
| `Widget w{{}};` or `Widget w({});` | `initializer_list` constructor (one element / zero elements) |

- Rule of thumb: braces by default; parentheses when you mean "call this specific constructor" on a container-like type (`std::vector<int>(n, value)`, `std::string(n, ch)`).
- `auto x{1};` is `int`, `auto x = {1};` is `std::initializer_list<int>` (C++17 rule, see topic 01).
- `std::initializer_list` elements are `const`: you cannot move out of them, so `std::vector<std::unique_ptr<T>> v{std::make_unique<T>()};` does not compile.

#### 3. nullptr and enum class
- `nullptr` (C++11) has its own type `std::nullptr_t`, convertible to any pointer type but **not** to integers.
  - `NULL` is an integer constant (`0`, or GCC's `__null`). With overloads `f(int)` and `f(char*)`, `f(0)` picks `int` and `f(NULL)` is ambiguous on GCC and Clang. `f(nullptr)` picks the pointer.
  - In templates, `0` passed through a forwarding function deduces `int` and stops being a null pointer constant; `nullptr` stays a null pointer.
- `enum class` (C++11): scoped, strongly typed enumerations.
  - Enumerators do not leak into the surrounding scope (`Level::warn`, not `warn`).
  - No implicit conversion to `int` (`int x = Level::warn;` is an error); use `static_cast` or C++23 `std::to_underlying`.
  - The underlying type is always fixed: `int` by default, or chosen explicitly (`enum class Level : unsigned char`). A fixed underlying type is what allows forward declaration (`enum class Level;`); a plain `enum` needs an explicit `: type` for that.
  - `using enum Level;` (C++20) brings the enumerators into a scope, handy inside a `switch`.
  - Conversion rules in detail, including `static_cast` of out-of-range values: topic 07.

#### 4. Structured bindings and initializers in if, switch and range-for
- Structured bindings (C++17): `auto [key, value] = expr;` decomposes:
  - Arrays (element by element).
  - Tuple-like types (`std::pair`, `std::tuple`, `std::array`, or your type with `tuple_size`/`get`).
  - Classes whose non-static data members are all public and all declared in the same class (in declaration order).
- What actually happens: the compiler creates one hidden variable `e` initialized from `expr`, and the names are **aliases** into `e`.
  - `auto [a, b] = p;` copies `p`; modifying `a` does not change `p`.
  - `auto& [a, b] = p;` binds `e` as a reference: the names refer into `p`.
  - `const auto& [a, b] = f();` extends the lifetime of the temporary.
  - `decltype(a)` is the declared type of the member, not a reference type (topic 01 covers the exact types).
- Restrictions: no nesting, no skipping (C++26 adds `_` placeholders and packs), the count must match exactly. Capturing bindings in lambdas works only from C++20 (topic 03).
- Initializer statements (C++17 for `if`/`switch`, C++20 for range-for):
  - `if (auto it = m.find(k); it != m.end()) { ... } else { ... }`: `it` is scoped to the whole `if`, **including the `else` branch**, and destroyed after it.
  - `switch (auto s = read(); s.code) { ... }`.
  - `for (auto data = load(); int x : data.values) { ... }`: also the fix for "range-for over a member of a temporary" before C++23 (see Memory and Ownership, topic 01).
- Combined idiom: `if (auto [it, inserted] = m.try_emplace(k, v); !inserted) { ... }`.

#### 5. Attributes interviewers ask about
| Attribute | Since | Meaning |
|---|---|---|
| `[[noreturn]]` | C++11 | Function never returns (`std::terminate`-like); returning is UB |
| `[[deprecated("msg")]]` | C++14 | Warning on use |
| `[[nodiscard]]` | C++17 | Warning if the return value is ignored; on a **type**, applies to every function returning it |
| `[[nodiscard("reason")]]` | C++20 | Same, with a message shown in the warning |
| `[[maybe_unused]]` | C++17 | Silences unused warnings (variables, parameters, functions, structured bindings) |
| `[[fallthrough]]` | C++17 | Documents a deliberate `case` fall-through; silences `-Wimplicit-fallthrough` (part of `-Wextra`) |
| `[[likely]]` / `[[unlikely]]` | C++20 | Branch probability hints for code layout |
| `[[no_unique_address]]` | C++20 | Empty member may take no space (topic 06) |
| `[[assume(expr)]]` | C++23 | Optimizer may assume `expr`; UB if false (topic 10) |

- Attributes do not change program meaning (except `[[no_unique_address]]` layout and the UB of a false `[[assume]]`): `[[nodiscard]]` produces a **warning** (`-Wunused-result`), not an error, unless you use `-Werror`.
- Unknown attributes are ignored (with a warning), so a misspelled attribute silently does nothing.
- Silencing `[[nodiscard]]` on purpose: `(void)f();` or `std::ignore = f();`.
- `[[likely]]` does not make code faster by itself; it changes block layout and can make things worse if wrong. Profile first; PGO (`-fprofile-use`) usually beats hand-placed hints.
- Version detail: GCC 11 and Clang 14 accept `[[nodiscard("reason")]]` silently in `-std=c++17` mode, but the reason form is C++20.

#### 6. Three-way comparison (<=>) and defaulted equality (C++20)
- One operator `a <=> b` returns an ordering object; the compiler **rewrites** `a < b` as `(a <=> b) < 0`, `a > b`, `a <= b`, `a >= b` likewise, and `a != b` as `!(a == b)`. It also tries reversed arguments (`42 == x` can use `x == 42`).
- Ordering categories (in `<compare>`):

| Category | Meaning | Example |
|---|---|---|
| `std::strong_ordering` | Equal values are interchangeable | `int`, `std::string` |
| `std::weak_ordering` | Equivalent but distinguishable values | Case-insensitive strings |
| `std::partial_ordering` | Some values are unordered | `double` (NaN) |

- `auto operator<=>(const T&) const = default;`:
  - Compares bases, then members, **in declaration order** (lexicographic).
  - The return type is the weakest category of the members (a `double` member makes it `partial_ordering`).
  - Also declares a defaulted `operator==` (memberwise), so all six operators work.
- A **user-written** `operator<=>` does **not** provide `==`: `a < b` compiles, `a == b` is an error. Reason: equality can often be cheaper than ordering (compare sizes first), so it is kept separate. Default it: `bool operator==(const T&) const = default;`.
- Before C++20 you wrote six operators (or used `std::tie(a.x, a.y) < std::tie(b.x, b.y)`); `<=>` removes that boilerplate and the bugs in it.

#### 7. Aggregates, designated initializers and constructor helpers
- Designated initializers (C++20) for aggregates: `Options o{.width = 100, .color = false};`
  - Designators must follow **declaration order** (GCC error "designator order for field ... does not match declaration order"; Clang 14 accepts out of order with a `-Wreorder-init-list` warning, as an extension).
  - All or nothing: mixing designated and positional clauses is an error.
  - Omitted members use their default member initializer, or are value-initialized.
  - No array designators (`[2] = x`) and no nested designators (`.a.b = 1`), unlike C.
  - GCC accepts them in `-std=c++17` as an extension (`-Wpedantic` warns "C++ designated initializers only available with -std=c++20").
- Delegating constructors (C++11): `Connection(std::string h) : Connection(std::move(h), 80, 1000) {}`.
  - The target constructor runs completely first, then the delegating constructor's body.
  - A delegating constructor's initializer list may contain **only** the delegation.
  - If the target completes and the delegating body throws, the destructor **does** run (the object was already fully constructed).
- Inheriting constructors (C++11): `using Base::Base;` makes the base constructors usable for `Derived`.
  - Derived members get their default member initializers; members without one stay uninitialized.
  - Default, copy and move constructors are not inherited (the derived class gets its own implicit ones).
- Default member initializers (C++11, extended to aggregates in C++14) and `= default` / `= delete`: see Memory and Ownership, topic 02.

#### 8. Ranges and views (C++20)
- **Range algorithms**: `std::ranges::sort(v)` instead of `std::sort(v.begin(), v.end())`.
  - Constrained by concepts: a wrong iterator category fails at the call with an error that names the unmet concept (`ranges::sort` on a `std::list`: GCC 11 reports "required for the satisfaction of 'random_access_range<...>'"), though the full message is still long.
  - Projections: `std::ranges::sort(people, {}, &Person::age);` sorts by a member without a custom comparator.
  - Return richer results (`ranges::find` on an rvalue container returns `std::ranges::dangling` instead of a dangling iterator).
- **Views**: lazy, non-owning (or cheaply owning) adaptors composed with `|`:
  - `std::views::filter`, `transform`, `take`, `drop`, `reverse`, `iota`, `keys`, `values`, `split`, `join`; C++23 adds `zip`, `enumerate`, `chunk`, `slide`, and `std::ranges::to<std::vector>()` to materialize.
  - **Nothing runs when the pipeline is built**; elements are computed on iteration.
- Laziness consequences (all verified with GCC 11):
  - `transform` re-runs its function **on every traversal**: iterating a filter+transform pipeline over 3 matching elements twice made 6 calls. Materialize if you traverse repeatedly or the function is expensive.
  - Views see the **live** container: modifying the container changes what the view yields; invalidating its iterators (reallocation) makes the view dangle.
  - `filter_view` (and `drop_while`, `split`) **cache `begin()`** on first use to keep `begin()` amortized O(1). Consequences:
    - Not iterable through `const&`: passing it to `void print(const auto& r)` fails with "passing 'const std::ranges::filter_view<...>' as 'this' argument discards qualifiers". Take views by value or by forwarding reference.
    - After iterating once, changing the first matching element to a non-matching value still yields it: `{1, 2, 3, 4}` filtered for evens printed `2 4`, then after `v[1] = 5` printed `5 4`.
- Temporaries: `std::vector{1, 2, 3} | std::views::filter(p)` is rejected by GCC 11, but compiles with GCC 13/14: P2415 (adopted as a fix to C++20) added `owning_view`, which moves the temporary into the view. Non-owning use of an rvalue (e.g. `ranges::find`) still returns `dangling`.
- Performance: views avoid intermediate containers, but iterator adaptors are not automatically as fast as a hand-written loop. Measure hot paths (Systems chapter).
- `std::span` and borrowed ranges are covered in STL and Templates, topic 02.

#### 9. std::format, std::print and std::source_location
- `std::format` (C++20, `<format>`; GCC 13+, not in GCC 11/12):
  - Python-like replacement fields: `std::format("{:>8}|{:08.3f}|{:#x}", "id", 3.14159, 255)` gives `      id|0003.142|0xff`.
  - Type-safe (no `%d` vs `long` mismatches as in `printf`) and extensible via `std::formatter<T>` specializations.
  - The format string is **checked at compile time** when it is a literal: `std::format("{:d}", "text")` fails to compile. Use `std::vformat` for run-time strings.
  - Positional arguments: `std::format("{1} before {0}", "second", "first")`.
- `std::print` / `std::println` (C++23, `<print>`; GCC 14+): format straight to `stdout` (or a `FILE*`), no `std::cout` state (no sticky `std::hex`), Unicode-aware on terminals.
- `std::source_location` (C++20, `<source_location>`, available in GCC 11):
  - `std::source_location::current()` used as a **default argument** captures the **caller's** file, line and function: a macro-free replacement for `__FILE__`/`__LINE__` in logging and assertions.
  - `function_name()` text is implementation-defined (GCC prints the full signature, e.g. `void connect()`).

#### 10. Deducing this and smaller C++23 additions
- Deducing `this` (C++23, explicit object parameter; GCC 14+):
  - A member function may declare its object parameter explicitly: `void bump(this Counter& self)`. Inside, there is no implicit `this`; use `self.`.
  - As a template, `template <class Self> auto& at(this Self& self, std::size_t i)` deduces `Self` as `Buffer` or `const Buffer`, so **one** function replaces the `const` and non-`const` overloads (and with `Self&&` plus `std::forward_like`, the `&&` overload too; see topic 02).
  - Also enables recursive lambdas (topic 03) and CRTP without the template base parameter (STL and Templates, topic 10).
  - Such functions cannot be `virtual`, `static`, or have cv/ref qualifiers.
- `std::to_underlying(e)` (C++23, `<utility>`): `static_cast<std::underlying_type_t<E>>(e)` without repeating the type.
- `std::unreachable()` and `[[assume]]` (C++23): deliberate UB promises, see topic 10.
- `auto(x)` decay-copy (C++23): topic 01. `if consteval` (C++23): STL and Templates, topic 12.
- Others worth naming: multidimensional `operator[]` (`m[i, j]`), `uz` literal suffix for `size_t`, `std::expected` (STL and Templates, topic 03), `std::mdspan`, `std::flat_map`.

#### 11. Coroutines and modules in one breath each
- **Coroutines** (C++20 language, C++23 `std::generator`):
  - A function is a coroutine if its body uses `co_await`, `co_yield` or `co_return`; the declaration looks ordinary.
  - Stackless: local state lives in a heap-allocated **coroutine frame** (the allocation can be elided); suspension returns to the caller, resumption continues after the suspension point.
  - C++20 shipped only the machinery (promise types, awaitables); usable types came from libraries, then `std::generator<T>` in C++23 (GCC 14 compiled a Fibonacci generator used in a range-for loop).
  - Typical uses: generators, async I/O (asio, executors), state machines. Traps: dangling references captured in a suspended frame, and the frame's lifetime when nobody resumes or destroys it.
- **Modules** (C++20):
  - `export module geometry;` / `import geometry;` replace textual `#include`: a module is compiled once into a binary interface, and macros do not leak in or out.
  - Benefits: faster builds, strong isolation, no include-order bugs. `import std;` (C++23) imports the whole standard library.
  - Reality check: build system support (CMake 3.28+, compiler-specific module files) is still maturing; most codebases still use headers. Linkage and ODR basics stay the same (topic 09).

#### 12. Misconceptions to unlearn
- ❌ "Braces always mean the same as parentheses." ✅ A non-empty braced list prefers the `initializer_list` constructor: `vector<int>{3, 4}` has 2 elements.
- ❌ "`Widget w{}` calls the `initializer_list` constructor with an empty list." ✅ Empty braces value-initialize (default constructor) when a default constructor exists; only a class with an `initializer_list` constructor and **no** default constructor gets the empty list (verified: `list of 0`).
- ❌ "`NULL` and `nullptr` are interchangeable." ✅ `NULL` is an integer; it picks or ambiguates integer overloads.
- ❌ "Structured bindings are references." ✅ They alias a hidden copy unless you write `auto&` or `const auto&`.
- ❌ "`[[nodiscard]]` makes ignoring the result an error." ✅ It is a warning, unless built with `-Werror`.
- ❌ "Writing `operator<=>` gives me `==` too." ✅ Only the defaulted `<=>` declares `==`; a hand-written one does not.
- ❌ "Defaulted `<=>` compares members in some sensible order." ✅ Strictly declaration order: reorder members and you reorder the sort.
- ❌ "Designated initializers work like C." ✅ Order must match the declaration, no mixing, no array or nested designators.
- ❌ "Views compute once." ✅ They recompute on each traversal and see the live container.
- ❌ "A view can always be passed as `const&`." ✅ `filter_view` and friends need a non-const `begin()`.
- ❌ "Relaxed `constexpr` (loops and locals) is C++17." ✅ It is C++14 (`-std=c++11` rejects a loop: "body of constexpr function not a return-statement").
- ❌ "`[[nodiscard(\"reason\")]]` is C++17." ✅ Plain `[[nodiscard]]` is C++17; the reason string is C++20.
- ❌ "`std::format` is just a nicer `printf`." ✅ It is type-safe, extensible, and checks literal format strings at compile time.

### EDGE_CASES: Traps and Misconceptions

#### Edge Case 1: The initializer_list constructor wins, or does not
- `std::vector<int>{3, 4}` has 2 elements; `std::vector<int>(3, 4)` has 3.
- `std::vector<std::string>{3}` has **3** empty strings: `3` cannot convert to `std::string`, so the list constructor is not viable and the size constructor is chosen. `std::vector<std::string>{3, "x"}` similarly gives 3 copies of `"x"`.
- So the same braces mean "elements" for `vector<int>` and "count" for `vector<string>`: a refactor that changes the element type silently changes the meaning.
- Generic code is most exposed: `T{args...}` in a factory behaves differently per `T`. Standard factories such as `make_unique` use parentheses for this reason.

#### Edge Case 2: Empty braces versus braces with an empty element
- With a default constructor and an `initializer_list<int>` constructor:
  - `Widget a{};` calls the **default** constructor.
  - `Widget b{{}};` calls the list constructor with **one** element (a value-initialized `int`).
  - `Widget c({});` calls the list constructor with **zero** elements.
- Verified output: `default`, `list of 1`, `list of 0`.

#### Edge Case 3: Designated initializers are stricter than in C
- `Options b{.height = 10, .width = 5};` with `width` declared first: GCC 11 error "designator order for field 'Options::width' does not match declaration order in 'Options'"; Clang 14 only warns (`-Wreorder-init-list`) as an extension. Portable code must follow declaration order.
- `O a{.w = 1, 2};`: GCC "either all initializer clauses should be designated or none of them should be".
- Only aggregates: adding a user-declared constructor (or a private member) to the struct removes designated initialization everywhere it was used.

#### Edge Case 4: A hand-written <=> does not give you ==
```cpp
#include <compare>
struct Temp {
    int v;
    auto operator<=>(const Temp& o) const { return v <=> o.v; }   // user-written
};
int main() {
    Temp a{1}, b{2};
    bool lt = a < b;      // OK: rewritten to (a <=> b) < 0
    bool eq = a == b;     // error
    return lt + eq;
}
```
- GCC 11: "no match for 'operator==' (operand types are 'Temp' and 'Temp')".
- Only `auto operator<=>(...) const = default;` implicitly declares `operator==`. Fix: add `bool operator==(const Temp&) const = default;`.
- Related C++20 behaviour: with only `bool operator==(int) const` declared, `42 == id` and `id != 7` compile (reversed and rewritten candidates); in C++17 `42 == id` was an error.

#### Edge Case 5: NaN makes defaulted comparisons partial
- A struct with a `double` member gets `std::partial_ordering` from a defaulted `<=>`.
- With a NaN member, `a <=> b` is `partial_ordering::unordered`, and `a < b`, `a > b` and `a == b` are all `false`.
- Sorting such objects with `std::sort` breaks the strict weak ordering requirement (UB); filter NaNs or use `std::strong_order` on doubles (a total order).

#### Edge Case 6: Structured bindings copy unless told otherwise
- `auto [k, v] = p;` binds to a hidden **copy** of `p`; `auto& [k, v] = p;` aliases `p`. The exact rules and `decltype` of the names are in topic 01.
- The trap this topic owns is decomposability: members split between a base and a derived class cannot be bound (practice Q3).

#### Edge Case 7: A filter view remembers its first element
```cpp
#include <iostream>
#include <ranges>
#include <vector>

int main() {
    std::vector<int> v{1, 2, 3, 4};
    auto evens = v | std::views::filter([](int x) { return x % 2 == 0; });

    for (int x : evens) std::cout << x << ' ';    // first begin() is cached
    std::cout << '\n';

    v[1] = 5;                                     // the cached first element is now odd
    for (int x : evens) std::cout << x << ' ';
    std::cout << '\n';
}
```
- Output (GCC 11 and GCC 14): `2 4` then `5 4`. The cached `begin()` still points at index 1.
- The standard makes modifying an element through a filter iterator so that it no longer satisfies the predicate UB; changing it behind the view's back gives stale results like this.
- Rule: build views close to where they are used, iterate them once, and do not mutate the underlying elements in between.

#### Edge Case 8: Pipelines on temporaries depend on the compiler version
- `auto r = std::vector{1, 2, 3, 4} | std::views::filter(even);`
  - GCC 11: error "no match for 'operator|'": a temporary container was not a viewable range in the original C++20 design.
  - GCC 13 and 14: compiles and prints `2 4`; P2415 added `std::ranges::owning_view`, which takes ownership of the moved temporary.
- What is still dangerous: a view over a container that dies (e.g. `auto r = make_vector() ...` stored in a named lvalue that goes out of scope, or reallocation of the underlying vector).

#### Edge Case 9: Attributes that do less than people think
- `[[nodiscard]]` only warns; `(void)f()` or `std::ignore = f()` silence it; a misspelled `[[nodiscrad]]` is an ignored unknown attribute (warning only).
- Missing `[[fallthrough]]`: `-Wextra` warns "this statement may fall through [-Wimplicit-fallthrough=]" on the accidental case; the annotated case stays quiet.
- `[[likely]]` on the wrong branch is legal and silently pessimizes layout.

### CODE_EXAMPLES: Practical Demonstrations

#### Example 1: Initialization forms side by side
- Parentheses call a chosen constructor; braces prefer `initializer_list` when it is viable.
```cpp
#include <initializer_list>
#include <iostream>
#include <string>
#include <vector>

struct Widget {
    Widget() { std::cout << "default\n"; }
    Widget(std::initializer_list<int> il) { std::cout << "list of " << il.size() << '\n'; }
};

int main() {
    std::vector<int> a(3, 4);
    std::vector<int> b{3, 4};
    std::vector<int> c(3);
    std::vector<int> d{3};
    std::vector<std::string> e{3};
    std::vector<std::string> f{3, "x"};
    std::cout << a.size() << ' ' << b.size() << ' ' << c.size() << ' '
              << d.size() << ' ' << e.size() << ' ' << f.size() << '\n';

    Widget w1{};
    Widget w2{{}};
    Widget w3({});
    Widget w4{1, 2};
}
```
- Output:
```
3 2 3 1 3 3
default
list of 1
list of 0
list of 2
```

#### Example 2: Defaulted three-way comparison
- One defaulted line gives all six operators, ordered by members in declaration order.
```cpp
#include <algorithm>
#include <compare>
#include <iostream>
#include <type_traits>
#include <vector>

struct Version {
    int major = 0, minor = 0, patch = 0;
    auto operator<=>(const Version&) const = default;   // also gives ==
};

int main() {
    std::vector<Version> vs{{1, 10, 0}, {1, 2, 5}, {0, 9, 9}};
    std::sort(vs.begin(), vs.end());
    for (const auto& v : vs) std::cout << v.major << '.' << v.minor << '.' << v.patch << ' ';
    std::cout << '\n';

    Version a{1, 2, 3}, b{1, 2, 3};
    std::cout << (a == b) << (a != b) << (a < b) << (a >= b) << '\n';

    auto r = (Version{2, 0, 0} <=> Version{1, 9, 9});
    std::cout << (r > 0) << ' ' << std::is_same_v<decltype(r), std::strong_ordering> << '\n';
}
```
- Output:
```
0.9.9 1.2.5 1.10.0
1001
1 1
```
- Numeric member comparison sorts `1.2.5` before `1.10.0`, which string comparison would get wrong.
- With a `double` member the result type would be `std::partial_ordering` (Edge Case 5).

#### Example 3: if with initializer and structured bindings from try_emplace
- Copy vs reference bindings (`auto` vs `auto&`) are shown in topic 01, Example 6; this example is about scope.
```cpp
#include <iostream>
#include <map>
#include <string>

int main() {
    std::map<std::string, int> m;
    if (auto [it, inserted] = m.try_emplace("disk", 1); inserted)
        std::cout << "inserted " << it->first << '\n';
    else
        std::cout << "exists " << it->second << '\n';
    if (auto [it, inserted] = m.try_emplace("disk", 2); inserted)
        std::cout << "inserted " << it->first << '\n';
    else
        std::cout << "exists " << it->second << '\n';   // it visible in else too
}
```
- Output:
```
inserted disk
exists 1
```
- `it` and `inserted` exist only inside each `if`/`else`, so the same names can be reused in the next statement.
- `try_emplace` does not overwrite: the second call reports the existing value `1`.

#### Example 4: A config struct with designated initializers, enum class and nodiscard
```cpp
#include <iostream>
#include <string>
#include <utility>

enum class Mode : unsigned char { fast, safe, debug };

struct ServerConfig {
    std::string host = "localhost";
    int port = 8080;
    Mode mode = Mode::safe;
    bool tls = false;
};

[[nodiscard("a rejected config must be handled")]]
bool validate(const ServerConfig& c) { return c.port > 0 && c.port < 65536; }

const char* to_string(Mode m) {
    switch (m) {
        using enum Mode;                       // C++20
        case fast:  return "fast";
        case safe:  return "safe";
        case debug: return "debug";
    }
    return "?";
}

int main() {
    ServerConfig a{.port = 443, .tls = true};             // C++20 designated
    ServerConfig b{.host = "db.local", .mode = Mode::debug};
    for (const auto& c : {a, b}) {
        if (!validate(c)) continue;
        std::cout << c.host << ':' << c.port << ' ' << to_string(c.mode)
                  << '(' << +std::to_underlying(c.mode) << ") tls=" << c.tls << '\n';
    }
}
```
- Build: `g++ -std=c++23` (GCC 11 supports `std::to_underlying` in C++23 mode). Output:
```
localhost:443 safe(1) tls=1
db.local:8080 debug(2) tls=0
```
- Omitted members keep their default member initializers, so call sites name only what differs.
- The unary `+` promotes the `unsigned char` to `int` so it prints as a number.
- Calling `validate(a);` without using the result would warn with the reason text.

#### Example 5: Ranges are lazy and recompute
```cpp
#include <iostream>
#include <ranges>
#include <vector>

int calls = 0;

int main() {
    std::vector<int> v{1, 2, 3, 4, 5, 6};
    auto pipeline = v
        | std::views::filter([](int x) { return x % 2 == 0; })
        | std::views::transform([](int x) { ++calls; return x * x; });
    std::cout << "built, calls=" << calls << '\n';     // nothing ran yet

    for (int x : pipeline) std::cout << x << ' ';
    std::cout << "| calls=" << calls << '\n';

    for (int x : pipeline) (void)x;                      // second pass recomputes
    std::cout << "after 2nd pass, calls=" << calls << '\n';

    v[1] = 10;                                           // views see live data
    for (int x : pipeline | std::views::take(1)) std::cout << "first=" << x << '\n';

    for (int i : std::views::iota(1) | std::views::take(3)) std::cout << i << ' ';
    std::cout << '\n';
}
```
- Output (GCC 11):
```
built, calls=0
4 16 36 | calls=3
after 2nd pass, calls=6
first=100
1 2 3
```
- `iota(1)` is infinite; `take(3)` makes it finite. Laziness is what makes infinite ranges usable.
- `first=100` shows the view reading the live vector (the new value 10 is still even, so the cached `begin()` is still valid; Edge Case 7 shows when it is not).

#### Example 6: std::format with a source_location logger
```cpp
#include <format>
#include <iostream>
#include <source_location>
#include <string>
#include <string_view>

void log(std::string_view msg,
         std::source_location loc = std::source_location::current()) {
    std::cout << std::format("[{}:{} {}] {}\n", loc.file_name(), loc.line(),
                             loc.function_name(), msg);
}

void connect() { log("connecting"); }

int main() {
    std::string s = std::format("{:>8}|{:<6}|{:08.3f}|{:#x}|{}",
                                "right", "left", 3.14159, 255, true);
    std::cout << s << '\n';
    std::cout << std::format("{1} before {0}", "second", "first") << '\n';
    connect();
}
```
- Build: GCC 13, `g++ -std=c++20 fmt.cpp` (GCC 11 fails: "format: No such file or directory"). Output:
```
   right|left  |0003.142|0xff|true
first before second
[fmt.cpp:13 void connect()] connecting
```
- The default argument is evaluated at the **call site**, so the location is `connect`, not `log`.
- A wrong literal format string is a compile error: `std::format("{:d}", "text")` failed in GCC 13 inside `basic_format_string`.

#### Example 7: Deducing this and std::print (C++23)
```cpp
#include <print>
#include <string>
#include <type_traits>
#include <vector>

class Buffer {
    std::vector<std::string> lines_{"alpha", "beta"};
public:
    // C++23: one template replaces the const and non-const overloads
    template <class Self>
    auto& at(this Self& self, std::size_t i) { return self.lines_[i]; }
};

struct Counter {
    int n = 0;
    void bump(this Counter& self) { ++self.n; }   // no implicit `this`
};

int main() {
    Buffer b;
    b.at(0) += "!";                                // Self = Buffer: modifiable
    const Buffer& cb = b;
    using R = decltype(cb.at(1));                  // Self = const Buffer
    std::println("{} {} const={}", cb.at(0), cb.at(1),
                 std::is_const_v<std::remove_reference_t<R>>);

    Counter c;
    c.bump();
    c.bump();
    std::println("n={}", c.n);
}
```
- Build: GCC 14, `g++ -std=c++23` (GCC 13 has no `<print>`). Output:
```
alpha! beta const=true
n=2
```
- `Self` is deduced from the object expression, so `at` on a `const Buffer&` returns `const std::string&` without a second overload.
- To also cover rvalue objects, take `this Self&& self` and return `std::forward_like<Self>(self.lines_[i])` (topic 02); plain `std::forward<Self>(self).lines_[i]` still returns an lvalue because `vector::operator[]` is not ref-qualified.

### QUICK_REFERENCE: Cheat Sheet

#### Which version introduced it?
| Feature | Version |
|---|---|
| `auto`, lambdas, move semantics, `nullptr`, `enum class`, brace init, `constexpr`, `override`/`final`, delegating and inheriting constructors | C++11 |
| Generic lambdas, relaxed `constexpr`, `[[deprecated]]`, `std::make_unique`, digit separators `1'000` | C++14 |
| Structured bindings, `if`/`switch` initializer, `[[nodiscard]]`, `[[maybe_unused]]`, `[[fallthrough]]`, `if constexpr`, fold expressions, CTAD, inline variables, `std::optional`/`variant`/`string_view` | C++17 |
| `<=>`, designated initializers, `using enum`, range-for initializer, `[[likely]]`, nodiscard reason, concepts, ranges, coroutines, modules, `std::format`, `std::span`, `source_location`, `consteval`/`constinit` | C++20 |
| Deducing `this`, `std::print`, `std::expected`, `std::generator`, `std::to_underlying`, `std::unreachable`, `[[assume]]`, `auto(x)`, `ranges::to`, `views::zip` | C++23 |
| `std::add_sat`, contracts, erroneous behaviour, `_` placeholder, pack indexing, `std::function_ref` | C++26 |

#### Initialization cheat sheet
| Write | Gets |
|---|---|
| `T x{};` | Value-initialized (zero / default ctor) |
| `T x{a, b};` | `initializer_list` ctor if viable, else best ctor; no narrowing |
| `T x(a, b);` | Best constructor; narrowing allowed |
| `T x();` | Function declaration (most vexing parse) |
| `Agg x{.a = 1, .c = 3};` | C++20 designated, declaration order |

#### Compiler support used in this topic
| Feature | GCC 11 | GCC 13 | GCC 14 |
|---|---|---|---|
| `<=>`, designated init, `using enum`, ranges, `source_location` | ✅ | ✅ | ✅ |
| `std::to_underlying` (`-std=c++23`) | ✅ | ✅ | ✅ |
| Pipeline on a temporary container (P2415) | ❌ | ✅ | ✅ |
| `std::format` | ❌ | ✅ | ✅ |
| `std::print`, deducing `this`, `std::generator` | ❌ | ❌ | ✅ |

#### Interview one-liners
| Question | Answer |
|---|---|
| `vector<int>{3, 4}` vs `(3, 4)`? | 2 elements vs 3 elements |
| Why `nullptr`? | Has pointer type `nullptr_t`; `NULL` is an integer and breaks overloads and templates |
| `enum class` vs `enum`? | Scoped names, no implicit int conversion, fixed underlying type, forward declarable |
| Are structured bindings references? | Aliases into a hidden object, which is a copy unless declared `auto&` |
| Scope of an `if` initializer? | Whole `if` statement including `else` |
| Is `[[nodiscard]]` an error? | Warning; reason string since C++20 |
| What does defaulted `<=>` give? | All six comparisons, memberwise in declaration order |
| Does a custom `<=>` give `==`? | No; default `==` separately |
| Designated initializer rules? | Aggregates only, declaration order, no mixing |
| Are views lazy? | Yes: they compute on iteration, every iteration |
| Why can't I iterate a `const` filter view? | It caches `begin()`, so `begin()` is non-const |
| `std::format` advantage? | Type-safe, extensible, compile-time checked format strings |
| `source_location` trick? | `current()` as a default argument records the caller |
| Deducing `this` use? | One member template replaces const/non-const/rvalue overloads; recursive lambdas |
| What makes a function a coroutine? | `co_await`, `co_yield` or `co_return` in its body |
| Relaxed constexpr version? | C++14, not C++17 |
