## TOPIC: Forwarding References and Perfect Forwarding

### THEORY_SECTION: Core Concepts

#### 1. Mental model
- **Perfect forwarding** means: a wrapper receives arguments and passes them on so that the callee sees **the same type and the same value category** (lvalue or rvalue) the original caller used. Lvalues stay lvalues (copied, or bound to `T&`), rvalues stay rvalues (moved).
- Two ingredients:
  - A **forwarding reference** (`T&&` with `T` deduced, or `auto&&`) that can bind to anything and **remembers** in `T` whether the argument was an lvalue or an rvalue.
  - `std::forward<T>(x)` that **restores** that category when passing `x` on.
- Why it is needed: inside the wrapper the parameter has a name, and **a named variable is always an lvalue expression**, whatever its declared type. Without `std::forward`, every argument would be passed on as an lvalue and rvalues would be copied instead of moved.
- Where you see it: `std::make_unique`, `std::make_shared`, `emplace_back`, `std::thread` and `std::invoke` internals, factory functions, decorators and logging wrappers.
- Version map:

| Feature | Standard |
|---|---|
| Rvalue references, reference collapsing, `std::forward`, variadic templates | C++11 |
| Generic lambdas with `auto&&`, `decltype(auto)` | C++14 |
| `std::invoke`, `std::apply` | C++17 |
| Pack init-capture `[...args = std::forward<A>(a)]`, template lambdas, concepts | C++20 |
| `std::forward_like`, deducing `this` | C++23 |

#### 2. Which T&& is a forwarding reference?
- A forwarding reference requires **both**: the exact form `T&&` (no cv, no wrapper) **and** `T` deduced **from this call** (a function template's own parameter, or `auto`).

| Declaration | Forwarding reference? | Why |
|---|---|---|
| `template<class T> void f(T&& x)` | ✅ | `T` deduced for this parameter |
| `auto&& x = expr;` | ✅ | `auto` uses the same deduction |
| `[](auto&& x) { ... }` | ✅ | Templated `operator()` |
| `void f(auto&& x)` (C++20) | ✅ | Abbreviated template |
| `void f(std::string&& s)` | ❌ rvalue ref | No deduction |
| `template<class T> void f(const T&& x)` | ❌ rvalue ref to const | Not the exact form `T&&` |
| `template<class T> void f(std::vector<T>&& v)` | ❌ rvalue ref | `T` deduced, but the parameter is `vector<T>&&` |
| `template<class T> struct Box { void put(T&& x); };` | ❌ rvalue ref | `T` fixed when `Box<T>` was instantiated |
| `template<class T> struct Box { template<class U> void put(U&& x); };` | ✅ | `U` deduced per call |

- The class-template member case is the one people miss: `Box<std::string> b; std::string s; b.put(s);` does **not** compile ("cannot bind rvalue reference of type 'std::string&&' to lvalue"). That is why `std::vector<T>::push_back` has two overloads (`const T&` and `T&&`) while `emplace_back` is a member template with `Args&&...`.
- Scott Meyers coined "universal reference"; the standard term since C++17 is **forwarding reference**.

#### 3. The deduction rule and reference collapsing
- Special rule for `template<class T> void f(T&& x)`:
  - Argument is an **lvalue** of type `U`: `T` is deduced as `U&`.
  - Argument is an **rvalue** of type `U`: `T` is deduced as `U` (not `U&&`).
- The parameter type is then `T&&` with references collapsed:

| `T` | `T&&` | Collapsed parameter |
|---|---|---|
| `int&` | `int& &&` | `int&` |
| `const int&` | `const int& &&` | `const int&` |
| `int` | `int&&` | `int&&` |
| `int&&` (explicit only) | `int&& &&` | `int&&` |

- Collapsing rule: **if either reference is `&`, the result is `&`**; only `&& &&` gives `&&`.
- Full deduction table:

| Call | `T` | Type of `x` |
|---|---|---|
| `int a; f(a);` | `int&` | `int&` |
| `const int ca = 1; f(ca);` | `const int&` | `const int&` |
| `f(10);` | `int` | `int&&` |
| `f(std::move(a));` | `int` | `int&&` |
| `f<int&&>(10);` | `int&&` (explicit) | `int&&` |

- `T` is `int&&` **only** if you write it explicitly (`f<int&&>(10)`). Deduction never produces `T = U&&`; a type alias `using RRef = int&&;` does not change deduction either.
- `const` is preserved: passing a `const` lvalue gives `T = const U&`, so `x = 20;` inside the template fails to compile. Not because `T&&` cannot bind `const`, but because `x` became `const int&`.
- Collapsing happens only in contexts that **form** references through templates, `auto`, `typedef` / `using` and `decltype`. Writing `int& && r` directly is a syntax error.

#### 4. std::forward vs std::move
- Both are casts; neither moves anything.
  - `std::move(x)`: **unconditional** cast to rvalue: `static_cast<std::remove_reference_t<T>&&>(x)`.
  - `std::forward<T>(x)`: **conditional** cast: `static_cast<T&&>(x)`. With `T = U&` it collapses to `U&` (stays an lvalue); with `T = U` it is `U&&` (an xvalue).
- A simplified implementation:
```cpp
template <class T>
constexpr T&& forward(std::remove_reference_t<T>& x) noexcept {
    return static_cast<T&&>(x);
}
```
- Why the template argument must be written (`std::forward<T>(x)`, never `std::forward(x)`):
  - The parameter type `std::remove_reference_t<T>&` is a **non-deduced context**, on purpose.
  - If `T` were deduced from `x`, it would always see an lvalue (the name `x`) and could never restore "rvalue".
  - The information lives only in `T`, so you must pass `T`.
- In a generic lambda there is no `T`: use `std::forward<decltype(x)>(x)`. For `auto&& x` bound to an rvalue, `decltype(x)` is `U&&`, and `forward<U&&>` gives `U&&` exactly like `forward<U>`.
- Rule of thumb:
  - `std::move` on rvalue references (`std::string&& s`) and on things you own and are done with.
  - `std::forward` on forwarding references, and only once, at the last use.
- Using `std::move` on a forwarding reference is a bug: it steals from the caller's lvalues. Using `std::forward` on a plain rvalue reference works but misleads the reader.
- The moved-from state, `std::move` on `const` objects silently copying, and value categories in general are covered in Memory & Ownership, topic 03.

#### 5. Perfect forwarding wrappers in practice
- Variadic form, the shape of `make_unique` and `emplace_back`:
```cpp
template <class T, class... Args>
std::unique_ptr<T> make(Args&&... args) {
    return std::unique_ptr<T>(new T(std::forward<Args>(args)...));
}
```
- `std::forward<Args>(args)...` expands to one `forward` per argument, each with its own deduced `Args_i`.
- `emplace_back(args...)` forwards the arguments to the element's constructor, constructing in place; `push_back(x)` takes an already-built object (copy or move). `emplace_back` can call `explicit` constructors, which is a trap: `v.emplace_back(1000)` on a `vector<std::vector<int>>` creates a vector of 1000 zeros.
- Forwarding a **return value**: a wrapper around a call should return exactly what the callee returns:
```cpp
template <class F, class... Args>
decltype(auto) logged_call(F&& f, Args&&... args) {
    // ... log ...
    return std::invoke(std::forward<F>(f), std::forward<Args>(args)...);
}
```
- `decltype(auto)` keeps a returned `T&` as `T&` and a prvalue as a value; plain `auto` would copy references (topic 01).
- `std::invoke` (C++17) handles function pointers, function objects and pointers to members uniformly (topic 04).
- Forwarding into a constructor's member initializers: `template<class S> explicit Person(S&& name) : name_(std::forward<S>(name)) {}` gives one copy for lvalues and one move for rvalues.
- Alternative for "sink" parameters: take **by value and move** (`Person(std::string name) : name_(std::move(name)) {}`). It costs one extra move but is simple, not a template, and cannot hijack other constructors. Often the better choice for a single parameter.

#### 6. Forwarding references and overload resolution
- A forwarding reference is a **perfect match for almost everything**, so it wins overload resolution more often than expected.
- With `void f(const Widget&)` and `template<class T> void f(T&&)`:
  - `f(non_const_lvalue)`: template deduces `T = Widget&`, exact match without adding `const`, so the template wins.
  - `f(const_lvalue)`: both are exact matches; the non-template is preferred on a tie.
  - `f(rvalue)`: template gives `Widget&&`, better than binding to `const Widget&`.
- **Constructor hijacking**: a class with `template<class T> Person(T&& x)` and a copy constructor `Person(const Person&)`:
  - `Person p2(p1);` with non-const `p1` picks the **template** (`T = Person&`), not the copy constructor. The template body then tries to construct a `std::string` from a `Person`: a compile error, or worse, silently wrong behaviour if the conversion happens to compile.
  - Copying a `const Person` uses the copy constructor (both are exact matches; the non-template wins the tie). Moving an rvalue `Person` uses the move constructor for the same reason (template `T = Person` gives `Person&&`, a tie).
  - Derived classes calling `Base(other)` in their copy constructors also hit the template.
- Fix: constrain the template so it never accepts the class itself (or derived types):
```cpp
template <class T>
    requires (!std::is_base_of_v<Person, std::remove_cvref_t<T>>)
explicit Person(T&& name);
```
- C++11/14/17 version: `std::enable_if_t<!std::is_base_of_v<Person, std::decay_t<T>>, int> = 0` as a template parameter. Constraint mechanics are in STL & Templates, topic 11.
- Same hazard for any overload set mixing `T&&` with specific types: `log(int)` plus `template<class T> log(T&&)` sends `short` and `long` to the template.

#### 7. What cannot be perfectly forwarded
- "Perfect" forwarding fails when `f(args)` would work but `wrapper(args)` does not, because deduction or reference binding fails at the wrapper.

| Argument | Direct call `f(arg)` | Through `fwd(arg)` | Reason |
|---|---|---|---|
| Braced list `{1, 2}` | ✅ (converts to the parameter type) | ❌ compile error | Braced-init-list is a non-deduced context |
| `0` or `NULL` for a pointer parameter | ✅ (null pointer constant) | ❌ compile error | Deduced as `int` (or `long`); an `int` variable is not a null pointer constant |
| Overloaded function name `process` | ✅ (overload picked by target type) | ❌ compile error | No single type to deduce |
| Function template name without template arguments (`print`, not `print<int>`) | ✅ | ❌ | Same as overload set |
| Bit-field `s.flags` | ✅ (copied) | ❌ compile error | Non-const reference cannot bind to a bit-field |
| `static const int N = 5;` member with no out-of-class definition | ✅ | Link error ("undefined reference to `W::N`" at -O0) | Binding a reference odr-uses `N` |

- Workarounds:
  - Braces: `auto il = {1, 2}; fwd(il);` or `fwd(std::vector<int>{1, 2});`.
  - Null pointers: `nullptr`.
  - Overloads: `fwd(static_cast<void(*)(int)>(process));` or wrap in a lambda: `fwd([](int x) { return process(x); });`.
  - Bit-fields: copy first: `auto v = s.flags; fwd(v);` or `fwd(static_cast<unsigned>(s.flags));`.
  - Static constants: declare them `static constexpr` (implicitly `inline` since C++17) or `static inline const`; a plain `static const` member still needs an out-of-class definition, even in C++17.

#### 8. Forwarding in lambdas and stored arguments
- Generic lambdas forward with `decltype`:
  - `[](auto&& x) { return sink(std::forward<decltype(x)>(x)); }`.
  - C++20 template lambdas name the type: `[]<class T>(T&& x) { return sink(std::forward<T>(x)); }`.
- Capturing a forwarded argument (for a callback that runs later):
  - `[x = std::forward<T>(x)]` (C++14 init-capture): moves rvalues in, copies lvalues in. The closure always owns a **copy** (`std::decay_t<T>`).
  - C++20 pack init-capture: `[...args = std::forward<Args>(args)]() { f(args...); }`.
  - C++17 workaround: `[tup = std::make_tuple(std::forward<Args>(args)...)] { std::apply(f, tup); }`.
- Capturing by reference (`[&x]`) loses the value category information and risks dangling if the callback outlives the caller (topic 03).
- `std::forward_like<Self>(member)` (C++23): forward a **member** with the value category and constness of the **owner**. Typical with deducing `this`: `return std::forward_like<Self>(self.value_);` gives `const T&` for a const lvalue owner and `T&&` for an rvalue owner.
- `std::forward_like` needs libstdc++ 14 (GCC 14); GCC 13 does not have it (verified).

#### 9. auto&& in range-for and generic code
- `for (auto&& x : range)` binds to whatever `*it` returns:
  - Real references (`T&`) for normal containers: modifies in place.
  - Prvalue proxies for `std::vector<bool>`, zipped views and many C++20 ranges views (`views::transform`): `auto&` would not compile.
- `auto&& r = f();` in generic code means "keep whatever `f` returns without copying"; to pass it on, use `std::forward<decltype(r)>(r)`.
- Use after forward:
  - After `sink(std::forward<T>(x));` treat `x` as possibly moved-from: do not read it, do not forward it again.
  - Forwarding the same argument to two calls (`a(std::forward<T>(x)); b(std::forward<T>(x));`) gives the second callee a moved-from object when the caller passed an rvalue.
  - Only the **last** use should forward; earlier uses pass `x` as an lvalue.

#### 10. Costs and when not to use forwarding references
- Code bloat: one instantiation per distinct argument type and category (`f(s)`, `f(std::move(s))`, `f("literal")` are three instantiations: `T = std::string&`, `T = std::string`, `T = const char(&)[8]`).
- Error messages appear deep inside the wrapper, far from the bad call site; constraints move them to the call.
- The function must be a template defined in a header.
- Greedy overload behaviour (section 6).
- Prefer simpler signatures when possible:
  - Read-only input: `const T&` (or `std::string_view`, `std::span`).
  - Sink of one movable type: by value + `std::move`.
  - Exactly two overloads `const T&` and `T&&` for a single non-template type (`push_back` style).
  - Forwarding references for genuinely generic pass-through code: factories, emplacers, invokers, decorators.

#### 11. Misconceptions to unlearn
- ❌ "`T&&` in a template is an rvalue reference." ✅ Only when `T` is not deduced for that call; with deduction it is a forwarding reference.
- ❌ "Inside `void f(T&& x)` the parameter `x` is an rvalue." ✅ `x` is a named variable, so the expression `x` is always an lvalue.
- ❌ "`std::forward` converts its argument to an rvalue." ✅ It casts to `T&&`, which collapses to an lvalue reference when `T` is `U&`.
- ❌ "For `f(10)`, `T` is `int&&`." ✅ `T` is `int`; the parameter is `int&&`. `T = int&&` only by explicit template argument.
- ❌ "`std::move` works fine in a forwarding wrapper." ✅ It moves from the caller's lvalues, leaving their objects empty.
- ❌ "`const T&&` is a forwarding reference too." ✅ Any qualifier makes it a plain rvalue reference to const.
- ❌ "A template constructor never replaces the copy constructor." ✅ It is never used **as** the copy constructor, but overload resolution can still prefer it for copying a non-const lvalue.
- ❌ "Perfect forwarding forwards anything." ✅ Braced lists, `0`/`NULL`, overload sets and bit-fields fail.
- ❌ "Forwarding the same argument twice is fine because forward is conditional." ✅ For an rvalue argument, the second call sees a moved-from object.
- ❌ "`emplace_back` is always better than `push_back`." ✅ Same cost for an existing object; and `emplace_back` can call `explicit` constructors you did not intend.

### EDGE_CASES: Traps and Misconceptions

#### Edge Case 1: The wrapper that forgot to forward
- `template<class T> void wrap(T&& x) { process(x); }` with overloads `process(int&)` and `process(int&&)`.
- `wrap(a)` and `wrap(20)` both call `process(int&)`: `x` is named, so it is an lvalue in both cases. Rvalues lose their "movability" and get copied.
- Fix: `process(std::forward<T>(x));`.
- No compiler warning; GCC 11 does not diagnose it, clang-tidy has `cppcoreguidelines-missing-std-forward` (clang-tidy 17+).

#### Edge Case 2: Forwarding twice
- `sink(std::forward<T>(s)); sink(std::forward<T>(s));` with an rvalue `std::string` argument: the first call moves the string out, the second receives an empty (moved-from, in practice empty) string.
- With an lvalue argument both calls copy, so the bug hides in tests that pass lvalues.
- Rule: forward only at the last use. Same for loops: forwarding inside a loop body moves on the first iteration.

#### Edge Case 3: The constructor that hijacks copying
- `struct Person { template<class T> Person(T&& n) : name(std::forward<T>(n)) {} Person(const Person&) = default; std::string name; };`
- `Person a("ann"); Person b(a);` deduces `T = Person&`, an exact match that beats `const Person&`: the template runs and tries `std::string(Person&)`, a compile error ("no matching function for call to 'std::__cxx11::basic_string<char>::basic_string(Person&)'").
- `const Person c("cy"); Person d(c);` uses the copy constructor (tie, non-template wins).
- Fix: constrain with `requires (!std::is_base_of_v<Person, std::remove_cvref_t<T>>)` or use by-value + move.

#### Edge Case 4: const T&& does not forward
- `template<class T> void f(const T&& x);` is an rvalue reference to const. `int a; f(a);` fails to compile.
- `const T&&` is almost never useful; its main use is `= delete` to block rvalues: `template<class T> void ref(const T&&) = delete;` (how `std::ref` refuses temporaries).

#### Edge Case 5: T&& in a class template member
- `template<class T> struct Queue { void push(T&& v); };` and `Queue<std::string> q; std::string s; q.push(s);`: error, `T` is already `std::string`, so `push` takes `std::string&&`.
- Either add `void push(const T& v);` (two overloads, like `vector::push_back`) or make `push` a member template `template<class U> void push(U&& v);` (like `emplace_back`), constrained to types convertible to `T`.

#### Edge Case 6: Braced lists do not deduce
- `template<class T> void fwd(T&& x) { take(std::forward<T>(x)); }` with `void take(std::vector<int>)`.
- `take({1, 2, 3});` works; `fwd({1, 2, 3});` fails ("couldn't deduce template parameter 'T'"): a braced-init-list has no type.
- Fix at the call site: `fwd(std::vector<int>{1, 2, 3});`, or add an overload `void fwd(std::initializer_list<int>)`.

#### Edge Case 7: 0 and NULL are not pointers after forwarding
- `void open(const char* path);` accepts `open(0)` and `open(NULL)` (null pointer constants).
- `fwd(0)` deduces `T = int`; inside, `x` is an `int` variable, which is not a null pointer constant: "invalid conversion from 'int' to 'const char*'".
- `NULL` is `__null` in GCC (an integer type, `long` on x86-64), with the same result.
- Fix: always `nullptr` (type `std::nullptr_t`, converts to any pointer type even after forwarding).

#### Edge Case 8: Overloaded names and bit-fields
- `void handle(int); void handle(double);` then `fwd(handle)`: "couldn't deduce template parameter 'T'": an overload set has no type. Wrap it: `fwd([](auto v) { handle(v); })` or cast to the specific function pointer type.
- `struct Packet { unsigned kind : 4; };` then `fwd(p.kind)`: deduction gives `unsigned&`, and "cannot bind bit-field 'p.Packet::kind' to 'unsigned int&'". Copy the value first: `fwd(static_cast<unsigned>(p.kind))`.

#### Edge Case 9: Moving from a forwarding reference
- `template<class T> void store(T&& x) { member = std::move(x); }` compiles and passes tests that use rvalues.
- `std::string s = "data"; store(s);` then silently empties `s` in the caller.
- clang-tidy flags this (`bugprone-move-forwarding-reference`). Use `std::forward<T>(x)`.

### CODE_EXAMPLES: Practical Demonstrations

#### Example 1: Without and with std::forward
- Two overloads report the value category they receive.
```cpp
#include <iostream>
#include <utility>

void process(int&)  { std::cout << "lvalue\n"; }
void process(int&&) { std::cout << "rvalue\n"; }

template <class T>
void no_forward(T&& x) { process(x); }                    // x is a name: lvalue

template <class T>
void with_forward(T&& x) { process(std::forward<T>(x)); }

template <class T>
void with_move(T&& x) { process(std::move(x)); }          // wrong: always rvalue

int main() {
    int a = 1;
    no_forward(a);   no_forward(20);
    with_forward(a); with_forward(20);
    with_move(a);    with_move(20);
}
```
- Output:
```
lvalue
lvalue
lvalue
rvalue
rvalue
rvalue
```
- Only `with_forward` preserves the caller's category. `with_move(a)` would let the callee steal from the caller's `a`.

#### Example 2: What T and the parameter become
- `static_assert` pins down the deduction table.
```cpp
#include <iostream>
#include <type_traits>
#include <utility>

template <class T>
void probe(T&& x, const char* what) {
    std::cout << what << ": T is "
              << (std::is_lvalue_reference_v<T> ? "U&" : "U")
              << (std::is_const_v<std::remove_reference_t<T>> ? " (const)" : "")
              << ", x is "
              << (std::is_lvalue_reference_v<decltype(x)> ? "lvalue ref" : "rvalue ref")
              << '\n';
}

int main() {
    int a = 1;
    const int ca = 2;
    probe(a, "a");
    probe(ca, "ca");
    probe(10, "10");
    probe(std::move(a), "move(a)");
    probe<int&&>(10, "explicit int&&");      // T = int&& only when written
}
```
- Output:
```
a: T is U&, x is lvalue ref
ca: T is U& (const), x is lvalue ref
10: T is U, x is rvalue ref
move(a): T is U, x is rvalue ref
explicit int&&: T is U, x is rvalue ref
```
- In the last line `T` really is `int&&` (`is_lvalue_reference_v<int&&>` is false, so it prints "U"); this is the only way to get it.

#### Example 3: A variadic factory that forwards
- One copy for lvalues, moves for rvalues, as `make_unique` does.
```cpp
#include <iostream>
#include <memory>
#include <string>
#include <utility>

struct Label {
    std::string text;
    int size;
    Label(std::string t, int s) : text(std::move(t)), size(s) {}
};

struct Tracked {
    Tracked() = default;
    Tracked(const Tracked&) { std::cout << "copy\n"; }
    Tracked(Tracked&&) noexcept { std::cout << "move\n"; }
};

struct Holder {
    Tracked t;
    explicit Holder(Tracked x) : t(std::move(x)) {}
};

template <class T, class... Args>
std::unique_ptr<T> make(Args&&... args) {
    return std::unique_ptr<T>(new T(std::forward<Args>(args)...));
}

int main() {
    auto l = make<Label>("title", 14);
    std::cout << l->text << ' ' << l->size << '\n';

    Tracked t;
    std::cout << "-- lvalue:\n";
    auto h1 = make<Holder>(t);              // copy into the parameter, then move
    std::cout << "-- rvalue:\n";
    auto h2 = make<Holder>(std::move(t));   // move, then move
}
```
- Output:
```
title 14
-- lvalue:
copy
move
-- rvalue:
move
move
```
- `"title"` is forwarded as `const char(&)[6]` and converts to `std::string` only inside `Label`'s constructor.
- The second line of each pair is `Holder`'s by-value parameter being moved into the member.

#### Example 4: Constructor hijacking and the constraint fix
- The unconstrained version fails to compile on `Person b(a);`; the constrained one copies correctly.
```cpp
#include <iostream>
#include <string>
#include <type_traits>
#include <utility>

class Person {
    std::string name_;
public:
    template <class T>
        requires (!std::is_base_of_v<Person, std::remove_cvref_t<T>>)
    explicit Person(T&& name) : name_(std::forward<T>(name)) {
        std::cout << "forwarding ctor\n";
    }
    Person(const Person& o) : name_(o.name_) { std::cout << "copy ctor\n"; }
    Person(Person&& o) noexcept : name_(std::move(o.name_)) { std::cout << "move ctor\n"; }
    const std::string& name() const { return name_; }
};

int main() {
    std::string n = "ann";
    Person a(n);               // forwarding ctor: copies n
    Person b(a);               // copy ctor (template removed by the constraint)
    Person c(std::move(b));    // move ctor
    Person d("bob");           // forwarding ctor: const char(&)[4]
    std::cout << a.name() << ' ' << c.name() << ' ' << d.name() << ' ' << n << '\n';
}
```
- Output:
```
forwarding ctor
copy ctor
move ctor
forwarding ctor
ann ann bob ann
```
- Delete the `requires` line and `Person b(a);` stops compiling: the template is chosen with `T = Person&`, then `std::string` cannot be built from a `Person&`.
- `is_base_of` (not `is_same`) also keeps derived classes' copy constructors working.

#### Example 5: Forwarding a call and its return value
- `decltype(auto)` returns references as references, so the wrapper is transparent.
```cpp
#include <functional>
#include <iostream>
#include <string>
#include <type_traits>
#include <utility>
#include <vector>

template <class F, class... Args>
decltype(auto) traced(F&& f, Args&&... args) {
    std::cout << "[call with " << sizeof...(args) << " args] ";
    return std::invoke(std::forward<F>(f), std::forward<Args>(args)...);
}

int& at(std::vector<int>& v, std::size_t i) { return v[i]; }
std::string greet(const std::string& who) { return "hello " + who; }

struct Counter {
    int n = 0;
    int bump(int by) { return n += by; }
};

int main() {
    std::vector<int> v{1, 2, 3};
    traced(at, v, 1) = 20;                         // returns int&: writes into v
    std::cout << v[1] << '\n';

    static_assert(std::is_same_v<decltype(traced(greet, "x")), std::string>);
    std::cout << traced(greet, "world") << '\n';

    Counter c;
    traced(&Counter::bump, c, 5);                  // member pointer via std::invoke
    std::cout << c.n << '\n';
}
```
- Output:
```
[call with 2 args] 20
[call with 1 args] hello world
[call with 2 args] 5
```
- With `auto` instead of `decltype(auto)`, `traced(at, v, 1) = 20;` would not compile (assigning to a prvalue `int`).

#### Example 6: Capturing forwarded arguments for later
- A deferred call stores copies or moved values; C++20 pack init-capture does it in one line.
```cpp
#include <iostream>
#include <string>
#include <utility>

template <class F, class... Args>
auto defer(F f, Args&&... args) {
    return [f, ...stored = std::forward<Args>(args)]() mutable {   // C++20
        return f(stored...);
    };
}

int main() {
    std::string owner = "alice";
    std::string temp = "draft";
    auto task = defer([](const std::string& a, const std::string& b) {
        return a + " edits " + b;
    }, owner, std::move(temp));

    owner = "bob";                       // the task holds its own copy
    std::cout << task() << '\n';
    std::cout << '[' << owner << "] [" << temp << "]\n";
}
```
- Output:
```
alice edits draft
[bob] []
```
- `owner` (lvalue) was copied into the closure; `temp` (rvalue) was moved, leaving it empty (moved-from `std::string` is empty in libstdc++ in practice, but only "valid but unspecified" by the standard).
- C++17 alternative: capture `std::make_tuple(std::forward<Args>(args)...)` and call through `std::apply`.

#### Example 7: std::forward_like with deducing this (C++23)
- One accessor returns `T&`, `const T&` or `T&&` depending on the owner. Needs GCC 14 (libstdc++ 14).
```cpp
// C++23: compile with g++-14 -std=c++23
#include <iostream>
#include <string>
#include <utility>

void use(std::string&)        { std::cout << "string&\n"; }
void use(const std::string&)  { std::cout << "const string&\n"; }
void use(std::string&&)       { std::cout << "string&&\n"; }

struct Doc {
    std::string body = "text";
    template <class Self>
    auto&& get(this Self&& self) {                   // deducing this
        return std::forward_like<Self>(self.body);   // owner's category and const
    }
};

int main() {
    Doc d;
    const Doc cd;
    use(d.get());
    use(cd.get());
    use(Doc{}.get());
}
```
- Output:
```
string&
const string&
string&&
```
- Without `forward_like`, `std::forward<Self>(self).body` works for this simple case, but `forward_like` also handles members reached through pointers or `optional`, where member access would not propagate the owner's category.
- Deducing `this` itself is covered in STL & Templates, topic 10.

### QUICK_REFERENCE: Cheat Sheet

#### Is it a forwarding reference?
| Form | Answer |
|---|---|
| `template<class T> f(T&&)` | Yes |
| `auto&&`, `[](auto&& x)`, `f(auto&& x)` | Yes |
| `const T&&` | No (rvalue ref to const) |
| `std::vector<T>&&` | No |
| `T&&` in a member of `template<class T> class C` | No (T fixed by the class) |
| `template<class U> void m(U&&)` inside the class | Yes |

#### Deduction and collapsing
| Argument | `T` | Parameter |
|---|---|---|
| lvalue `U` | `U&` | `U&` |
| const lvalue `U` | `const U&` | `const U&` |
| rvalue `U` | `U` | `U&&` |
| explicit `f<U&&>` | `U&&` | `U&&` |
| Collapsing | `& &`, `& &&`, `&& &` give `&`; `&& &&` gives `&&` | |

#### move vs forward
| | `std::move(x)` | `std::forward<T>(x)` |
|---|---|---|
| Cast | Always to rvalue | To `T&&`: lvalue if `T` is `U&` |
| Use on | Rvalue refs, owned objects | Forwarding references |
| Template argument | Deduced | Must be written |

#### Cannot forward
| Argument | Fix |
|---|---|
| `{1, 2}` | `std::vector<int>{1, 2}` or named `initializer_list` |
| `0`, `NULL` as pointer | `nullptr` |
| Overloaded function name | Lambda wrapper or `static_cast` to function pointer |
| Bit-field | Copy into a local first |

#### Interview one-liners
| Question | Answer |
|---|---|
| Forwarding vs rvalue reference? | `T&&` with `T` deduced by this call, or `auto&&` |
| `T` for an lvalue `int`? | `int&` |
| `T` for `f(10)`? | `int`, parameter `int&&` |
| Can deduction give `T = int&&`? | No, only an explicit template argument |
| Why is `x` an lvalue inside? | It has a name |
| What does `forward` do? | `static_cast<T&&>(x)`; conditional on `T` |
| Why write `forward<T>`? | Parameter is non-deduced on purpose; the category lives in `T` |
| `move` on a forwarding ref? | Bug: moves from caller's lvalues |
| Forwarding ctor problem? | Hijacks copying of non-const lvalues; constrain it |
| Lambda forward? | `std::forward<decltype(x)>(x)` |
| Capture forwarded pack? | `[...a = std::forward<A>(a)]` (C++20) |
| Forward a member like its owner? | `std::forward_like<Self>(self.m)` (C++23) |
