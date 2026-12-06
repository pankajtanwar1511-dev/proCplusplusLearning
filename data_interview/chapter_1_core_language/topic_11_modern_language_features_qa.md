## TOPIC: Modern C++ Language Features (C++11 to C++23)

### INTERVIEW_QA: Interview Questions with Detailed Answers

#### Q1: What are the benefits of brace initialization, and what is its main pitfall?
**Difficulty:** #beginner
**Category:** #initialization #cpp11
**Concepts:** #brace_init #initializer_list #narrowing #most_vexing_parse

**Answer:**
Braces work in every initialization context, reject narrowing conversions, value-initialize with `{}`, and avoid the most vexing parse. The pitfall: when a class has a `std::initializer_list` constructor, a non-empty braced list prefers it, so `std::vector<int>{3, 4}` has two elements while `std::vector<int>(3, 4)` has three.

**Explanation:**
- `int i{2.5};` is a compile error; `int i(2.5);` silently truncates. (GCC 11 only warns for non-constant narrowing like `int i{d};`; Clang errors. See topic 07.)
- `Timer t();` declares a function; `Timer t{};` creates an object.
- The list constructor is only preferred if it is **viable**: `std::vector<std::string>{3}` creates 3 empty strings, because `3` cannot become a `std::string`.
- Empty braces `{}` mean value-initialization (default constructor) whenever a default constructor exists; only a class with an `initializer_list` constructor and no default constructor receives an empty list.
- `std::initializer_list` elements are `const`, so move-only types cannot be put into a container with a braced list.
- ❌ Common wrong answer: "Uniform initialization means braces and parentheses are now the same." They differ exactly where `initializer_list` constructors exist.
- ✅ What a strong answer adds: generic code (`T{args...}`) changes meaning per `T`; that is why `std::make_unique` and `emplace` use parentheses.

**Key takeaway:** Braces by default; parentheses when you need a specific constructor of a container-like type.

---

#### Q2: Why was `nullptr` added? What is wrong with `NULL` or `0`?
**Difficulty:** #beginner
**Category:** #language #cpp11
**Concepts:** #nullptr #nullptr_t #overload_resolution

**Answer:**
`NULL` and `0` are integers that only become null pointers by a special conversion rule. With overloads on `int` and a pointer type they pick the integer or become ambiguous, and through templates they deduce as `int` and lose their "null pointer" meaning. `nullptr` has its own type, `std::nullptr_t`, convertible to every pointer type and never to an integer.

**Explanation:**
```cpp
#include <iostream>
void f(int)   { std::cout << "int\n"; }
void f(char*) { std::cout << "pointer\n"; }
int main() {
    f(0);          // int
    f(nullptr);    // pointer
    // f(NULL);    // GCC and Clang: call to 'f' is ambiguous
}
```
- Output: `int` then `pointer`.
- In a forwarding wrapper `template <class T> void call(T&& a) { g(std::forward<T>(a)); }`, `call(0)` passes an `int` to `g(Widget*)`: compile error. `call(nullptr)` works.
- `std::nullptr_t` can be used as an overload parameter to handle "null" specially.
- ❌ Common wrong answer: "`nullptr` is just `(void*)0`." `void*` does not convert implicitly to other pointer types in C++; `nullptr_t` does.
- ✅ What a strong answer adds: `-Wzero-as-null-pointer-constant` flags remaining `0`/`NULL` uses during modernization.

**Key takeaway:** Use `nullptr`; `NULL` is an integer pretending to be a pointer.

---

#### Q3: Compare `enum class` with a plain `enum`. What did C++20 and C++23 add?
**Difficulty:** #beginner
**Category:** #language #enums
**Concepts:** #enum_class #using_enum #to_underlying

**Answer:**
`enum class` (C++11) keeps enumerators in the enum's scope, has no implicit conversion to integers, and has a fixed underlying type (default `int`, customizable) so it can be forward-declared. C++20 added `using enum E;` to bring the names into a scope, and C++23 added `std::to_underlying(e)`.

**Explanation:**
- Plain enum problems: enumerators leak (two enums cannot both have `none`), and `if (color == 3)` or `int x = Color::red;` compile silently.
- `int x = Level::warn;` with `enum class Level` is an error: "cannot convert 'Level' to 'int' in initialization".
- `enum class Level : unsigned char { ... };` is 1 byte and can be declared as `enum class Level : unsigned char;` in a header.
- `using enum Level;` inside a `switch` removes the repetitive `Level::` prefixes.
- `+std::to_underlying(l)` prints the numeric value (the `+` promotes `unsigned char` to `int`).
- ❌ Common wrong answer: "An `enum class` variable can only hold the listed values." Any value of the underlying type can be stored with a cast (topic 07).
- ✅ What a strong answer adds: bit-flag enums need user-defined `operator|`/`operator&` for `enum class`, the price of type safety.

**Key takeaway:** `enum class` is scoped and strongly typed; `using enum` and `to_underlying` remove the remaining friction.

---

#### Q4: How do you make your own class work with structured bindings when its members are private?
**Difficulty:** #advanced
**Category:** #language #cpp17
**Concepts:** #structured_bindings #tuple_like_protocol #tuple_size

**Answer:**
Give it the tuple-like protocol: specialize `std::tuple_size<T>` and `std::tuple_element<I, T>`, and provide `get<I>()` either as a member template or as a free function found by ADL. The compiler checks, in order: array, then tuple-like (if `std::tuple_size<T>` is complete), then public data members.

**Explanation:**
- Without the specializations the compiler falls back to member-wise binding and fails on private members: "cannot decompose inaccessible member 'Reading::unit_' of 'Reading'" (GCC 11).
- A member `get<I>()` is preferred over a free `get`; with `if constexpr` one template serves every index.
- `tuple_element<I, T>::type` decides the declared type of each name (what `decltype(name)` reports), so make it `const` if `get` returns `const&`.
- For a tuple-like type each name is a real reference variable initialized from `get<I>(e)`; `auto [a, b] = r;` still copies `r` into the hidden object first (`auto&` avoids that).
- Specializing `std::tuple_size` / `std::tuple_element` for your own type is explicitly allowed; adding anything else to `std` is not.
- ❌ Common wrong answer: "Make the members public" or "add a conversion to `std::tuple`". The first breaks encapsulation; the second does not work, because no conversion is attempted.
- ✅ What a strong answer adds: the binding rules for plain structs (all members public, all in the same class) and that `std::pair`, `std::tuple` and `std::array` use exactly this protocol.
```cpp
#include <cstddef>
#include <iostream>
#include <string>
#include <tuple>
#include <utility>

class Reading {
public:
    Reading(std::string unit, double value) : unit_(std::move(unit)), value_(value) {}
    template <std::size_t I>
    const auto& get() const {
        if constexpr (I == 0) return unit_;
        else return value_;
    }
private:
    std::string unit_;
    double value_;
};

template <> struct std::tuple_size<Reading> : std::integral_constant<std::size_t, 2> {};
template <> struct std::tuple_element<0, Reading> { using type = const std::string; };
template <> struct std::tuple_element<1, Reading> { using type = const double; };

int main() {
    Reading r{"C", 21.5};
    auto [unit, value] = r;                  // get<0>() and get<1>() on a hidden copy
    std::cout << unit << ' ' << value << '\n';   // C 21.5
}
```

**Key takeaway:** `tuple_size` + `tuple_element` + `get<I>` makes any class decomposable without exposing its members.

---

#### Q5: Why use `if (init; condition)`? What is the scope of the variable?
**Difficulty:** #beginner
**Category:** #language #cpp17
**Concepts:** #if_initializer #scope #raii

**Answer:**
It keeps a helper variable (an iterator, a lock, a result) scoped to exactly the `if` statement where it is needed, including the `else` branch, and destroys it right after. That avoids leaking names into the enclosing scope and makes RAII objects live only as long as the check.

**Explanation:**
- `if (auto it = m.find(k); it != m.end()) use(it->second); else log(k);`
- `if (std::lock_guard g(mu); ready) { ... }`: the lock is held for the whole `if`/`else`.
- `if (auto [it, inserted] = m.try_emplace(k, v); !inserted) { ... }` combines it with structured bindings.
- Also for `switch (auto r = parse(); r.kind)` (C++17) and range-for (C++20): `for (auto snap = take_snapshot(); const auto& item : snap.items)`.
- ❌ Common wrong answer: "The variable only exists in the `then` branch." It is visible in `else` too.
- ✅ What a strong answer adds: the range-for initializer was the standard workaround for iterating a member of a temporary before the C++23 lifetime-extension fix.

**Key takeaway:** `if` with initializer = smallest possible scope for the helper object.

---

#### Q6: What does `[[nodiscard]]` do, where do you put it, and since which version?
**Difficulty:** #beginner
**Category:** #attributes #cpp17
**Concepts:** #nodiscard #warnings #api_design

**Answer:**
It asks the compiler to warn when a call's return value is ignored. Plain `[[nodiscard]]` is C++17; `[[nodiscard("reason")]]` with a message is C++20, and C++20 also allows it on constructors. Put it on functions whose result must be checked (error codes, factories, pure functions) or on a type so every function returning it is covered.

**Explanation:**
- GCC output: "ignoring return value of 'int open_device(int)', declared with attribute 'nodiscard': 'check the error code' [-Wunused-result]".
- On a type: `struct [[nodiscard]] Status { ... };` makes `flush();` warn: "ignoring returned value of type 'Status', declared with attribute 'nodiscard'".
- It is a warning, not an error (unless `-Werror`). Silence it deliberately with `(void)f();` or `std::ignore = f();`.
- Good candidates: `empty()` (people confuse it with `clear()`; the standard library marks it), `std::make_unique`-style factories, `try_lock`, functions returning `std::expected`.
- GCC 11 and Clang 14 accept the reason string even in `-std=c++17` without a diagnostic, so compiling does not prove the version.
- ❌ Common wrong answer: "It's C++17 including the reason string." The reason is C++20.
- ✅ What a strong answer adds: overusing it trains people to cast to `void` everywhere; reserve it for results whose loss is a bug.

**Key takeaway:** `[[nodiscard]]` turns "forgot to check the result" into a warning.

---

#### Q7: Which other standard attributes do you use, and what do `[[likely]]` and `[[unlikely]]` really do?
**Difficulty:** #intermediate
**Category:** #attributes #performance
**Concepts:** #fallthrough #maybe_unused #likely #noreturn

**Answer:**
`[[fallthrough]]` documents an intended `case` fall-through and silences `-Wimplicit-fallthrough`; `[[maybe_unused]]` silences unused warnings for variables or parameters only used in some builds; `[[noreturn]]` marks functions that never return; `[[deprecated]]` warns on use. `[[likely]]`/`[[unlikely]]` (C++20) are hints that influence code layout and branch weights, not correctness.

**Explanation:**
```cpp
#include <iostream>

int cost(int level, [[maybe_unused]] bool verbose) {
    int c = 0;
    switch (level) {
        case 2:
            c += 10;
            [[fallthrough]];          // deliberate
        case 1:
            c += 1;
        case 0:                       // accidental fall-through: warned
            c += 100;
            break;
    }
    return c;
}

int parse(int x) {
    if (x < 0) [[unlikely]] return -1;
    return x * 2;
}

int main() {
    std::cout << cost(2, false) << ' ' << cost(1, true) << ' ' << parse(4) << '\n';
}
```
- Output: `111 101 8`. With `-Wall -Wextra`, GCC warns only at the accidental case: "this statement may fall through [-Wimplicit-fallthrough=]".
- `[[likely]]` on the wrong branch is accepted and makes code slower; profile-guided optimization is usually better than hand annotations.
- Unknown or misspelled attributes are ignored with only a warning.
- ❌ Common wrong answer: "`[[likely]]` makes the CPU predict the branch." It affects the compiler's layout (hot path falls through, cold code moved away), not the hardware predictor directly.
- ✅ What a strong answer adds: in latency-sensitive code, `[[unlikely]]` plus moving error handling into a separate non-inlined function keeps the hot path compact.

**Key takeaway:** Attributes document intent and silence warnings; the optimization ones are hints to verify with measurements.

---

#### Q8: What problem does the three-way comparison operator `<=>` solve?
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

**Key takeaway:** Default `<=>` (and `==`) instead of hand-writing six operators.

---

#### Q9: I wrote my own `operator<=>`. Why does `a == b` not compile?
**Difficulty:** #intermediate
**Category:** #comparisons #cpp20
**Concepts:** #spaceship #defaulted_equality #performance

**Answer:**
Only a **defaulted** `operator<=>` implicitly declares a defaulted `operator==`. A user-written `<=>` provides the relational operators only; you must also declare `operator==` (often `= default`). The split exists because equality can usually be computed faster than ordering.

**Explanation:**
- GCC 11 error: "no match for 'operator==' (operand types are 'Temp' and 'Temp')", while `a < b` compiles.
- Why separate: for strings or containers, `==` can return `false` immediately when sizes differ, while `<=>` must find the first difference. Deriving `==` from `<=>` would make every equality check pay for ordering.
- `!=` is rewritten from `==`, so after adding `==` all six operators work.
- ❌ Common wrong answer: "The compiler forgot to generate it; it's a bug." It is the deliberate C++20 design (P1185).
- ✅ What a strong answer adds: for types with expensive members, write a custom `==` that compares the cheap discriminating fields first.

**Key takeaway:** Custom `<=>` needs its own `==`; defaulted `<=>` brings `==` along.

---

#### Q10: What are the rules for designated initializers in C++20, and how do they differ from C?
**Difficulty:** #intermediate
**Category:** #initialization #cpp20
**Concepts:** #designated_initializers #aggregates

**Answer:**
They work only for aggregates, the designators must appear in declaration order, you cannot mix designated and positional initializers, and C's array designators and nested designators are not allowed. Omitted members get their default member initializer or are value-initialized.

**Explanation:**
- `ServerConfig a{.port = 443, .tls = true};` leaves `host` and `mode` at their defaults; call sites state only what differs.
- Out of order: GCC 11 errors ("designator order for field ... does not match declaration order"); Clang 14 accepts it as an extension with a `-Wreorder-init-list` warning. Write declaration order for portability.
- Mixing: "either all initializer clauses should be designated or none of them should be".
- Because only aggregates qualify, adding a constructor to a struct breaks every designated-initializer call site.
- A popular use: named-argument style for option structs, `connect({.timeout_ms = 500, .retries = 3});`.
- ❌ Common wrong answer: "C++20 designated initializers are the same as C99's." Order, mixing, arrays and nesting all differ.
- ✅ What a strong answer adds: GCC also accepts them in C++17 mode as an extension; `-Wpedantic` warns.

**Key takeaway:** Designated initializers are named, ordered aggregate initialization.

---

#### Q11: Explain delegating and inheriting constructors. Any pitfalls?
**Difficulty:** #intermediate
**Category:** #constructors #cpp11
**Concepts:** #delegating_constructor #inheriting_constructor #using_declaration

**Answer:**
A delegating constructor calls another constructor of the same class in its initializer list (`X() : X(0, "") {}`), centralizing initialization. An inheriting constructor declaration (`using Base::Base;`) lets a derived class be constructed with the base's constructors. Pitfalls: a delegating constructor's initializer list may contain nothing else, and inherited constructors do not initialize derived members that have no default member initializer.

**Explanation:**
- Order: the target constructor finishes completely, then the delegating constructor's body runs.
- Once the target constructor has completed, the object counts as constructed: if the delegating body then throws, the destructor **runs** (verified: "target done", "destructor runs", then the exception).
- Recursive delegation (A delegates to B, B to A) is ill-formed, no diagnostic required.
- `using Base::Base;` does not inherit default, copy or move constructors; derived members use their default member initializers or remain uninitialized for scalars.
- ❌ Common wrong answer: "Call the other constructor in the body: `X() { X(0, \"\"); }`." That creates and destroys a temporary and initializes nothing in `*this`.
- ✅ What a strong answer adds: give every derived member a default member initializer when inheriting constructors.

**Key takeaway:** Delegate to remove duplication; inherit constructors only when the derived class adds no state that needs initialization.

---

#### Q12: What do C++20 ranges add over iterator-pair algorithms?
**Difficulty:** #intermediate
**Category:** #ranges #cpp20
**Concepts:** #ranges_algorithms #projections #views #dangling

**Answer:**
Range algorithms take the whole range (`std::ranges::sort(v)`), are constrained by concepts (errors name the unmet concept, e.g. `random_access_range`), support projections (operate on a member or computed key without writing a comparator), and protect against dangling iterators from temporaries. Views add lazy, composable pipelines with `|`.

**Explanation:**
```cpp
#include <algorithm>
#include <iostream>
#include <map>
#include <ranges>
#include <string>
#include <vector>

struct Task { std::string name; int priority; };

int main() {
    std::vector<Task> tasks{{"backup", 2}, {"deploy", 1}, {"report", 3}};
    std::ranges::sort(tasks, {}, &Task::priority);            // projection: sort by member
    for (const auto& t : tasks) std::cout << t.name << ' ';
    std::cout << '\n';

    auto it = std::ranges::find(tasks, "report", &Task::name); // find by member
    std::cout << it->priority << '\n';

    std::map<std::string, int> stock{{"bolts", 40}, {"nuts", 0}, {"gears", 7}};
    auto in_stock = [](const auto& kv) { return kv.second > 0; };
    for (const auto& name : stock | std::views::filter(in_stock) | std::views::keys)
        std::cout << name << ' ';
    std::cout << '\n';
}
```
- Output (GCC 11):
```
deploy backup report
3
bolts gears
```
- `std::ranges::find(make_vector(), 2)` returns `std::ranges::dangling`; dereferencing it fails to compile ("no match for 'operator*' (operand type is 'std::ranges::dangling')").
- C++23 adds `std::ranges::to<Container>()`, `views::zip`, `views::enumerate`, `views::chunk`.
- ❌ Common wrong answer: "Ranges are just shorter syntax for begin/end." Projections, constraints, dangling protection and lazy views are new capabilities.
- ✅ What a strong answer adds: a sentinel can differ in type from the iterator (`views::iota(1)` is unbounded), which iterator pairs could not express.

**Key takeaway:** Ranges = whole-range algorithms + projections + safety + lazy views.

---

#### Q13: Views are lazy. What surprises does that cause?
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

**Key takeaway:** A view is a recipe, not a result: it is re-run on every iteration against live data.

---

#### Q14: Why use `std::format` / `std::print` instead of `printf` or iostreams?
**Difficulty:** #beginner
**Category:** #formatting #cpp20
**Concepts:** #std_format #std_print #type_safety

**Answer:**
`std::format` (C++20) combines `printf`'s compact format strings with iostream's type safety and extensibility: arguments are type-checked, literal format strings are validated at compile time, user types plug in via `std::formatter`, and there is no sticky stream state. `std::print`/`println` (C++23) write the result directly to `stdout`.

**Explanation:**
- `printf("%d", 5L)` is UB on a format mismatch; `std::format("{}", 5L)` just works.
- `std::format("{:d}", "text")` does not compile (GCC 13 reports the failure inside `basic_format_string`); use `std::vformat` for run-time format strings.
- iostreams keep state (`std::hex` stays set, locale), and long `<<` chains are verbose and slower; `format` builds one string.
- Library support: GCC 13 for `<format>`, GCC 14 for `<print>`; before that, the `{fmt}` library provides the same API.
- ❌ Common wrong answer: "`std::format` is unsafe because the format string is only checked at run time." A literal format string is **checked** at compile time (`basic_format_string`); mainstream implementations still parse it again at run time, so measure before claiming it beats iostreams or `printf` on speed.
- ✅ What a strong answer adds: `std::format_to` with a `back_inserter` or a fixed buffer (`format_to_n`) avoids allocation in hot paths.

**Key takeaway:** `std::format` is the type-safe, compile-time checked `printf`.

---

#### Q15: How does `std::source_location` replace `__FILE__` and `__LINE__` macros?
**Difficulty:** #intermediate
**Category:** #language #cpp20
**Concepts:** #source_location #default_arguments #logging

**Answer:**
`std::source_location::current()` returns the file, line, column and function name of where it is evaluated. Used as a **default argument**, it is evaluated at the call site, so a plain function `log(msg, loc = current())` records the caller's location without a macro.

**Explanation:**
- Verified with GCC 13: `log("connecting")` called from `connect()` printed `[fmt.cpp:13 void connect()] connecting`.
- Works in GCC 11 (`<source_location>`); `function_name()` text is implementation-defined (GCC prints the full signature).
- With a variadic logger, the default argument cannot follow a parameter pack; the usual trick is a format-string wrapper type whose constructor takes `source_location` as a default argument.
- ❌ Common wrong answer: "It returns the location inside `log`." Only if called in the body; as a default argument it captures the caller.
- ✅ What a strong answer adds: it also removes macro problems (no namespace scoping, no type checking).

**Key takeaway:** `source_location::current()` as a default argument = caller location without macros.

---

#### Q16: What is "deducing this" (C++23) and what does it simplify?
**Difficulty:** #advanced
**Category:** #language #cpp23
**Concepts:** #explicit_object_parameter #overload_sets #crtp

**Answer:**
A member function can declare its object parameter explicitly: `void f(this Widget& self)`. As a template (`template <class Self> auto& get(this Self& self)`), the object's type and value category are deduced, so one function replaces the `const`/non-`const` (and `&`/`&&`) overload families. It also enables recursive lambdas and CRTP-style code without a template base parameter.

**Explanation:**
- Verified (GCC 14): `template <class Self> auto& at(this Self& self, std::size_t i) { return self.lines_[i]; }` returned `std::string&` for a `Buffer` and `const std::string&` for a `const Buffer&`.
- Inside, there is no implicit `this`: write `self.member`.
- Such functions cannot be `virtual` or `static` and cannot have `const` or `&` qualifiers (the parameter's type says it all).
- For the rvalue case use `this Self&& self` with `std::forward_like<Self>(self.member)` (topic 02); recursive lambdas are in topic 03; CRTP comparison in STL and Templates, topic 10.
- ❌ Common wrong answer: "It's just a different spelling of `this`." The deduction of `Self` is the point: one template covers every cv and ref combination.
- ✅ What a strong answer adds: `Self` may be a derived class, which gives static polymorphism without CRTP.

**Key takeaway:** Deducing `this` turns the object into a normal deduced parameter, collapsing overload families.

---

#### Q17: What are C++20 coroutines, briefly?
**Difficulty:** #intermediate
**Category:** #coroutines #cpp20
**Concepts:** #co_await #co_yield #coroutine_frame #generator

**Answer:**
A coroutine is a function that can suspend and later resume; a function becomes one by using `co_await`, `co_yield` or `co_return`. C++ coroutines are stackless: their locals live in a coroutine frame (usually heap-allocated, sometimes elided), and suspension returns control to the caller. C++20 provided the mechanism; C++23 added `std::generator`.

**Explanation:**
```cpp
#include <generator>
#include <print>

std::generator<int> fibonacci() {        // a coroutine: it contains co_yield
    int a = 0, b = 1;
    while (true) {
        co_yield a;                      // suspend, hand out a value
        int next = a + b;
        a = b;
        b = next;
    }
}

int main() {
    for (int x : fibonacci()) {
        if (x > 50) break;
        std::print("{} ", x);
    }
    std::println("");
}
```
- GCC 14 `-std=c++23` output: `0 1 1 2 3 5 8 13 21 34`.
- The infinite loop is fine: values are produced only when the range-for asks for the next one.
- The return type's `promise_type` controls behaviour (eager or lazy start, what `co_return` does); awaitables control what `co_await` waits for.
- Traps: reference parameters and captured references may dangle while the coroutine is suspended; someone must resume or destroy each frame.
- ❌ Common wrong answer: "Coroutines are threads." They run on whichever thread resumes them; no new thread is created.
- ✅ What a strong answer adds: async I/O frameworks use them to write callback-free asynchronous code.

**Key takeaway:** Coroutines = resumable functions with heap frames; `std::generator` is the easy entry point.

---

#### Q18: What problems do C++20 modules solve compared with headers?
**Difficulty:** #intermediate
**Category:** #modules #cpp20
**Concepts:** #modules #build_times #macro_isolation

**Answer:**
Headers are textually pasted into every translation unit, so the same code is parsed again and again, macros leak in both directions, and include order can change meaning. A module is compiled once into a binary interface; importers see only exported declarations, and macros do not cross the boundary. Results: faster builds and better isolation.

**Explanation:**
- `export module geometry;` declares a module interface; `export double area(const Circle&);` exports a declaration; `import geometry;` uses it.
- `import std;` (C++23) imports the whole standard library cheaply.
- Linkage and the ODR still apply (topic 09); templates still need their definitions visible, but in the compiled interface instead of a header.
- Adoption is limited by tooling: build systems must scan dependencies and build module interfaces in order (CMake 3.28+), and module binary files are compiler-specific.
- ❌ Common wrong answer: "Modules replace namespaces." They are orthogonal: modules control visibility across files, namespaces control name lookup.
- ✅ What a strong answer adds: header units (`import <vector>;`) are a transition step for existing headers.

**Key takeaway:** Modules = compile once, import many, no macro leakage; the tooling is still catching up.

---

#### Q19: Which standard introduced each of these: relaxed `constexpr` loops, `[[nodiscard("reason")]]`, structured bindings, `<=>`, `std::print`, `using enum`?
**Difficulty:** #beginner
**Category:** #versions
**Concepts:** #cpp14 #cpp17 #cpp20 #cpp23

**Answer:**
Relaxed `constexpr` (loops, local variables, multiple statements): C++14. `[[nodiscard("reason")]]`: C++20 (plain `[[nodiscard]]` is C++17). Structured bindings: C++17. `<=>`: C++20. `std::print`: C++23. `using enum`: C++20.

**Explanation:**
- `constexpr` with a `for` loop fails under `-std=c++11` ("body of 'constexpr' function ... not a return-statement") and compiles under `-std=c++14`. C++17 added `constexpr` lambdas and `if constexpr`; C++20 added `constexpr` virtual functions, `try`, and transient allocation (STL and Templates, topic 12).
- Compilers often accept newer syntax in older modes as an extension (GCC accepts the nodiscard reason in C++17 silently), so "it compiles" does not prove the version.
- ❌ Common wrong answer: "C++17 made constexpr functions support loops." That was C++14.
- ✅ What a strong answer adds: check feature-test macros (`__cpp_constexpr`, `__cpp_lib_format`) in portable code instead of assuming.

**Key takeaway:** Know the version map; interviewers use it to check depth, and compilers will not tell you.

---
