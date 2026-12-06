## TOPIC: Modern C++ Language Features (C++11 to C++23)

### PRACTICE_TASKS: Output Prediction and Bug Hunting

#### Q1
```cpp
// Q: Which numbered lines compile? What does the program print once it builds?
#include <array>
#include <iostream>
#include <vector>

struct Point { int x, y; };

int main() {
    std::vector<Point> v{{1, 2}, {3, 4}};             // (1)
    std::array<Point, 2> a{{1, 2}, {3, 4}};           // (2)
    std::array<Point, 2> b{1, 2, 3, 4};               // (3)
    std::array<Point, 2> c{{{1, 2}, {3, 4}}};         // (4)
    std::cout << v[1].y << b[1].x << c[0].y << '\n';
}
```

**Answer:**
```
(1), (3) and (4) compile; (2) does not:
error: too many initializers for 'std::array<Point, 2>'
Without line (2) it prints: 432
```

**Explanation:**
- `std::array<T, N>` is an aggregate with **one** member, a C array `T[N]`. Braces are matched to that structure, not to "a list of elements".
- (2): the first `{1, 2}` is taken as the initializer of the inner `Point[2]` array (brace elision fills `[0]` with `{1, 2}` and value-initializes `[1]`). `{3, 4}` is then a second initializer for a struct with one member: too many.
- (3): no inner braces at all, so brace elision walks the flat list into `x, y, x, y`. It compiles (Clang adds `-Wmissing-braces` warnings).
- (4): outer braces for `std::array`, middle for the C array, inner for each `Point`: always correct.
- (1): `std::vector` has an `initializer_list<Point>` constructor, so each inner `{...}` is one element.
- `std::array<int, 3> x{1, 2, 3};` works only because each element is a scalar; the trap appears with elements that need their own braces.
- **Key Concept:** `std::array` of class types needs double outer braces (`{{ {..}, {..} }}`); a vector-style list hits brace elision and fails.

---

#### Q2
```cpp
// Q: Does this compile?
struct Timer {
    void start() {}
};

int main() {
    Timer t();
    t.start();
}
```

**Answer:**
```
No. error: request for member 'start' in 't', which is of non-class type 'Timer()'
```

**Explanation:**
- `Timer t();` is the most vexing parse: anything that can be a declaration is one, so this declares a function `t` taking no arguments and returning `Timer`.
- GCC 11 even warns on that line: "empty parentheses were disambiguated as a function declaration [-Wvexing-parse]".
- `Timer t{};` or `Timer t;` creates an object.
- **Key Concept:** Brace initialization cannot be parsed as a function declaration.

**Fixed Version:**
```cpp
struct Timer {
    void start() {}
};

int main() {
    Timer t{};
    t.start();
}
```

---

#### Q3
```cpp
// Q: Does this compile? If not, which line fails and why?
#include <iostream>
#include <string>

struct Entity { int id; };
struct Sensor : Entity { std::string name; };
struct Probe : Entity {};

int main() {
    Probe p{{7}};
    auto [pid] = p;                       // (1)
    Sensor s{{42}, "temp"};
    auto [id, name] = s;                  // (2)
    std::cout << pid << ' ' << id << ' ' << name << '\n';
}
```

**Answer:**
```
No. Line (2) fails:
error: cannot decompose class type 'Sensor': both it and its base class 'Entity' have
non-static data members
Line (1) compiles.
```

**Explanation:**
- Binding to data members (C++17) requires all non-static data members to be public **and declared in the same class**: either all in the class itself or all in one base.
- `Probe` adds no members, so all of its members live in `Entity`: `auto [pid] = p;` is fine.
- `Sensor` has `id` in the base and `name` in the derived class: not decomposable, even though `Sensor s{{42}, "temp"}` aggregate-initializes fine (C++17 aggregates may have bases).
- Other ways to get "cannot decompose": a private or protected member, or an anonymous union member. A wrong number of names fails too, with a different error ("only 1 name provided for structured binding").
- Fixes: bind the base subobject explicitly, use composition (`struct Sensor { Entity base; std::string name; };`), or give `Sensor` the tuple-like protocol (qa Q4).
- **Key Concept:** Member-wise structured bindings need every data member in one class; inheritance spreading members over two levels breaks them.

**Fixed Version:**
```cpp
#include <iostream>
#include <string>

struct Entity { int id; };
struct Sensor : Entity { std::string name; };
struct Probe : Entity {};

int main() {
    Probe p{{7}};
    auto [pid] = p;                       // all members in one class: OK
    Sensor s{{42}, "temp"};
    const auto& [id] = static_cast<const Entity&>(s);   // decompose the base
    std::cout << pid << ' ' << id << ' ' << s.name << '\n';   // 7 42 temp
}
```

---

#### Q4
```cpp
// Q: What is printed, and when is t destroyed?
#include <iostream>

struct Tracer {
    int id;
    ~Tracer() { std::cout << "~" << id; }
};

int main() {
    if (Tracer t{1}; t.id > 5)
        std::cout << "then ";
    else
        std::cout << "else(" << t.id << ") ";
    std::cout << " after\n";
}
```

**Answer:**
```
else(1) ~1 after
```

**Explanation:**
- The initializer's variable is in scope for the whole `if` statement, including the `else` branch, so `t.id` is usable there.
- It is destroyed when the `if` statement ends: after the `else` branch, before the next statement.
- This is what makes `if (std::lock_guard g(m); cond)` hold the lock for exactly the `if`/`else`.
- **Key Concept:** An `if` initializer lives for the entire `if`/`else` and no longer.

---

#### Q5
```cpp
// Q: What order does the defaulted <=> produce?
#include <algorithm>
#include <compare>
#include <iostream>
#include <string>
#include <vector>

struct Employee {
    int level;
    std::string name;
    auto operator<=>(const Employee&) const = default;
};

int main() {
    std::vector<Employee> staff{{3, "ana"}, {1, "zoe"}, {3, "bob"}, {2, "ana"}};
    std::sort(staff.begin(), staff.end());
    for (const auto& e : staff) std::cout << e.level << e.name << ' ';
    std::cout << '\n';
}
```

**Answer:**
```
1zoe 2ana 3ana 3bob
```

**Explanation:**
- Defaulted `<=>` compares members lexicographically **in declaration order**: `level` first, then `name` only to break ties.
- Swapping the two member declarations (and the initializers) sorts by name first: `2ana 3ana 3bob 1zoe` (verified).
- The comparison category is `std::strong_ordering` (both `int` and `std::string` are strongly ordered).
- **Key Concept:** With defaulted comparisons, member order is part of the type's observable behaviour.

---

#### Q6
```cpp
// Q: Does this compile?
#include <iostream>

struct Point {
    int x, y;
    bool operator==(const Point&) const = default;
};

int main() {
    Point a{1, 2}, b{1, 3};
    std::cout << (a == b) << (a != b) << '\n';
    std::cout << (a < b) << '\n';
}
```

**Answer:**
```
No. error: no match for 'operator<' (operand types are 'Point' and 'Point')
```

**Explanation:**
- A defaulted `operator==` gives `==` and (by rewriting) `!=`, so the first output line is fine (`01`).
- It provides no ordering: `<` needs an `operator<=>` (or an explicit `operator<`).
- The reverse is also true: a defaulted `<=>` declares `==` as well, but a user-written `<=>` does not.
- **Key Concept:** `==` gives equality only; ordering comes from `<=>`.

**Fixed Version:**
```cpp
#include <compare>
#include <iostream>

struct Point {
    int x, y;
    auto operator<=>(const Point&) const = default;   // also declares ==
};

int main() {
    Point a{1, 2}, b{1, 3};
    std::cout << (a == b) << (a != b) << '\n';   // 01
    std::cout << (a < b) << '\n';                // 1
}
```

---

#### Q7
```cpp
// Q: What does this print?
#include <compare>
#include <iostream>
#include <limits>

struct Sample {
    int channel;
    double value;
    auto operator<=>(const Sample&) const = default;
};

int main() {
    double nan = std::numeric_limits<double>::quiet_NaN();
    Sample a{1, nan}, b{1, nan};
    std::cout << (a == b) << (a != b) << (a < b) << (a > b) << (a <= b) << '\n';
    Sample c{0, nan};
    std::cout << (c < a) << '\n';
}
```

**Answer:**
```
01000
1
```

**Explanation:**
- The `double` member makes the defaulted `<=>` return `std::partial_ordering`.
- `channel` values are equal, so the result depends on `value`: NaN compared with NaN is `unordered`. Every relational operator is false, and `==` is false, so `!=` is true.
- `c < a`: `channel` 0 < 1 decides before `value` is looked at, so it is `true`.
- An object is not equal to itself if it holds a NaN: such types break `std::sort`, `std::set` and hash maps.
- **Key Concept:** Defaulted comparisons inherit the weakest member ordering; floating point brings NaN's "unordered" along.

---

#### Q8
```cpp
// Q: Does this compile with GCC (C++20)?
struct Options {
    int width = 80;
    int height = 24;
    bool color = true;
};

int main() {
    Options a{.width = 100, .color = false};
    Options b{.height = 10, .width = 5};
    return a.width + b.width;
}
```

**Answer:**
```
No (GCC 11): error: designator order for field 'Options::width' does not match declaration order in 'Options'
```

**Explanation:**
- `a` is fine: designators may skip members (`height` keeps 24) as long as the order follows the declaration.
- `b` lists `height` before `width`. C++20 requires declaration order (unlike C99).
- Clang 14 accepts it as an extension with a warning ("ISO C++ requires field designators to be specified in declaration order"), so portable code must not rely on it.
- **Key Concept:** C++ designated initializers are ordered and cannot be mixed with positional ones.

**Fixed Version:**
```cpp
struct Options {
    int width = 80;
    int height = 24;
    bool color = true;
};

int main() {
    Options a{.width = 100, .color = false};
    Options b{.width = 5, .height = 10};
    return a.width + b.width;                  // exit code 105
}
```

---

#### Q9
```cpp
// Q: What are sum and calls?
#include <iostream>
#include <ranges>
#include <vector>

int calls = 0;

int main() {
    std::vector<int> v{1, 2, 3, 4};
    auto r = v | std::views::transform([](int x) { ++calls; return x * 10; })
               | std::views::filter([](int x) { return x > 15; });
    int sum = 0;
    for (int x : r) sum += x;
    std::cout << "sum=" << sum << " calls=" << calls << '\n';
}
```

**Answer:**
```
sum=90 calls=7
```

**Explanation:**
- `filter` must look at each transformed value to test the predicate: 4 calls.
- For each of the 3 accepted elements (20, 30, 40), the loop dereferences the iterator again, and `transform` recomputes the value: 3 more calls.
- So the transform function runs 7 times for 4 inputs. With an expensive function or side effects, this matters.
- Putting `filter` before `transform` (filter on the input, then transform) calls it once per accepted element.
- **Key Concept:** Views recompute on every dereference; a `filter` after a `transform` evaluates the transform twice for each match.

---

#### Q10
```cpp
// Q: Compiled with g++ -std=c++20 -Wall -Werror. Does it build?
#include <iostream>

[[nodiscard]] bool save(int id) { return id > 0; }

int main() {
    save(7);
    (void)save(8);
    std::cout << "saved\n";
}
```

**Answer:**
```
No. error: ignoring return value of 'bool save(int)', declared with attribute 'nodiscard' [-Werror=unused-result]
```

**Explanation:**
- `[[nodiscard]]` produces a warning (`-Wunused-result`, enabled by default); `-Werror` turns it into an error.
- The line with `(void)save(8);` is accepted: casting to `void` is the standard way to say "discarded on purpose" (`std::ignore = save(8);` also works).
- Without `-Werror` the program builds with a warning and prints `saved`.
- **Key Concept:** `[[nodiscard]]` is a warning; build policy decides whether it stops the build.

**Fixed Version:**
```cpp
#include <iostream>

[[nodiscard]] bool save(int id) { return id > 0; }

int main() {
    if (!save(7)) std::cout << "save failed\n";
    (void)save(8);
    std::cout << "saved\n";                   // saved
}
```

---

#### Q11
```cpp
// Q: Does this compile?
#include <iostream>

enum class Color { red, green, blue };

int main() {
    Color c = Color::green;
    std::cout << c << '\n';
}
```

**Answer:**
```
No. error: no match for 'operator<<' (operand types are 'std::ostream' and 'Color')
```

**Explanation:**
- `enum class` has no implicit conversion to `int`, so none of the `ostream` integer overloads apply. A plain `enum` would print `1`.
- Options: `static_cast<int>(c)`, C++23 `std::to_underlying(c)`, or an `operator<<` / `std::formatter` that prints the name.
- **Key Concept:** Scoped enums never convert implicitly, not even for printing.

**Fixed Version:**
```cpp
#include <iostream>
#include <utility>

enum class Color { red, green, blue };

std::ostream& operator<<(std::ostream& os, Color c) {
    switch (c) {
        using enum Color;
        case red:   return os << "red";
        case green: return os << "green";
        case blue:  return os << "blue";
    }
    return os << "?";
}

int main() {
    Color c = Color::green;
    std::cout << c << ' ' << static_cast<int>(c) << '\n';   // green 1
}
```

---

#### Q12
```cpp
// Q: What does this print?
#include <iostream>

struct Counter {
    int value = -1;
    Counter(int v) : value(v) {}
    Counter() { Counter(42); }          // "reuse" the other constructor
};

int main() {
    Counter c;
    std::cout << c.value << '\n';
}
```

**Answer:**
```
-1
```

**Explanation:**
- `Counter(42);` inside the body creates and immediately destroys a temporary `Counter`. It does not touch `*this`.
- `c.value` keeps its default member initializer `-1`.
- GCC 11 gives no warning for this. Real delegation must be written in the member initializer list.
- **Key Concept:** Delegate with `Counter() : Counter(42) {}`; a constructor call in the body is just a temporary.

**Fixed Version:**
```cpp
#include <iostream>

struct Counter {
    int value = -1;
    Counter(int v) : value(v) {}
    Counter() : Counter(42) {}          // C++11 delegating constructor
};

int main() {
    Counter c;
    std::cout << c.value << '\n';       // 42
}
```

---

#### Q13
```cpp
// Q: Which line numbers are printed?
#include <iostream>
#include <source_location>

int line_default(std::source_location loc = std::source_location::current()) {
    return loc.line();
}

int line_inside() {
    return std::source_location::current().line();
}

int main() {
    std::cout << line_default() << ' ' << line_inside() << '\n';
}
```

**Answer:**
```
14 10
```

**Explanation:**
- A default argument is evaluated at the **call site**, so `line_default()` reports line 14, where `main` calls it.
- `line_inside()` evaluates `current()` in its own body: line 10.
- This is why loggers take `std::source_location` as a defaulted parameter: they get the caller's location without macros.
- Works with GCC 11 (`<source_location>` is C++20).
- **Key Concept:** `source_location::current()` as a default argument captures the caller.

---
