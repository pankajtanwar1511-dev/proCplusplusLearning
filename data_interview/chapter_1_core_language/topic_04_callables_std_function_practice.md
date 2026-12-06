## TOPIC: std::function, Function Pointers and Invoke

### PRACTICE_TASKS: Output Prediction and Bug Hunting

#### Q1
```cpp
// Q: What does this print?
#include <functional>
#include <iostream>

int main() {
    std::function<int(int)> f = [](int x) { return x * 2; };
    std::cout << f(5) << '\n';
    f = nullptr;
    try {
        std::cout << f(5) << '\n';
    } catch (const std::bad_function_call&) {
        std::cout << "bad_function_call\n";
    }
    std::cout << std::boolalpha << (f == nullptr) << '\n';
}
```

**Answer:**
```
10
bad_function_call
true
```

**Explanation:**
- Assigning `nullptr` empties the `std::function` and destroys the old target.
- Calling an empty `std::function` throws `std::bad_function_call`; it is not UB.
- `std::function` can be compared with `nullptr` (and only with `nullptr`).
- **Key Concept:** Empty `std::function` call is a defined exception; check `if (f)` when emptiness is possible.

---

#### Q2
```cpp
// Q: Does this compile?
#include <functional>
#include <iostream>
#include <memory>
#include <vector>

int main() {
    std::vector<std::function<void()>> tasks;
    auto payload = std::make_unique<int>(5);
    tasks.push_back([p = std::move(payload)] { std::cout << *p << '\n'; });
    for (auto& t : tasks) t();
}
```

**Answer:**
```
Compile error (GCC 11, libstdc++):
static assertion failed: std::function target must be copy-constructible
```

**Explanation:**
- The closure owns a `unique_ptr`, so it is move-only.
- `std::function` is copyable, so it requires a copy-constructible target, regardless of the fact that the closure is moved in.
- This is still an error in C++20; C++23 added `std::move_only_function` for this use.
- **Key Concept:** Task queues that own resources need `std::move_only_function` (C++23) or `shared_ptr` captures.

**Fixed Version:**
```cpp
#include <functional>
#include <iostream>
#include <memory>
#include <vector>

int main() {
    std::vector<std::move_only_function<void()>> tasks;    // C++23
    auto payload = std::make_unique<int>(5);
    tasks.push_back([p = std::move(payload)] { std::cout << *p << '\n'; });
    for (auto& t : tasks) t();                              // 5
}
```

---

#### Q3
```cpp
// Q: What does this print?
#include <functional>
#include <iostream>

void addTen(int& v) { v += 10; }

int main() {
    int score = 1;
    auto later = std::bind(addTen, score);
    later();
    later();
    std::cout << score << '\n';
}
```

**Answer:**
```
1
```

**Explanation:**
- `std::bind` copies `score` into the bind object at bind time. Each call adds 10 to that stored copy (11, then 21).
- `score` itself is never modified.
- `std::bind(addTen, std::ref(score))` or the lambda `[&score] { addTen(score); }` would print 21.
- **Key Concept:** `std::bind` stores its arguments by value; references require `std::ref`, and a lambda makes it explicit.

---

#### Q4
```cpp
// Q: Does this compile?
#include <iostream>

struct Meter {
    int value = 3;
    int scaled(int k) const { return value * k; }
};

int main() {
    int (Meter::*op)(int) const = &Meter::scaled;
    Meter m;
    std::cout << m.*op(2) << '\n';
}
```

**Answer:**
```
Compile error: must use '.*' or '->*' to call pointer-to-member function in 'op (...)'
```

**Explanation:**
- Function call binds tighter than `.*`, so `m.*op(2)` means `m.*(op(2))`: it tries to call `op` as an ordinary function.
- Correct spelling: `(m.*op)(2)`, or `std::invoke(op, m, 2)`.
- The pointer type must also match the `const` qualifier: `int (Meter::*)(int) const`.
- **Key Concept:** Always parenthesize `(obj.*pmf)` / `(ptr->*pmf)`, or use `std::invoke`.

**Fixed Version:**
```cpp
#include <functional>
#include <iostream>

struct Meter {
    int value = 3;
    int scaled(int k) const { return value * k; }
};

int main() {
    int (Meter::*op)(int) const = &Meter::scaled;
    Meter m;
    std::cout << (m.*op)(2) << ' ' << std::invoke(op, m, 4) << '\n';   // 6 12
}
```

---

#### Q5
```cpp
// Q: What does this print?
#include <iostream>

struct Shape {
    virtual const char* name() const { return "shape"; }
    virtual ~Shape() = default;
};
struct Circle : Shape {
    const char* name() const override { return "circle"; }
};

int main() {
    const char* (Shape::*getName)() const = &Shape::name;
    Circle c;
    const Shape& s = c;
    Shape copy = c;
    std::cout << (s.*getName)() << ' ' << (copy.*getName)() << '\n';
}
```

**Answer:**
```
circle shape
```

**Explanation:**
- `&Shape::name` names a virtual function, so calls through the member pointer dispatch on the dynamic type: `s` refers to a `Circle`.
- `copy` is a sliced `Shape` object; its dynamic type is `Shape`.
- This is why member function pointers on the Itanium ABI hold either an address or a vtable offset (16 bytes on GCC x86-64).
- **Key Concept:** A pointer to a virtual member function keeps virtual dispatch.

---

#### Q6
```cpp
// Q: Does this compile?
#include <iostream>
#include <string>

void show(int v) { std::cout << "int " << v << '\n'; }
void show(const std::string& s) { std::cout << "str " << s << '\n'; }

template <class F>
void twice(F f) {
    f(1);
    f(2);
}

int main() {
    twice(show);
}
```

**Answer:**
```
Compile error: no matching function for call to 'twice(<unresolved overloaded function type>)'
(couldn't deduce template parameter 'F')
```

**Explanation:**
- `show` names two functions. Template argument deduction needs one type for `F`, and an overload set has none.
- Fixes: `twice([](auto v) { show(v); });` (the overload is chosen inside, per call), or `twice(static_cast<void (*)(int)>(show));`.
- Without the overload (only `show(int)`), `twice(show)` compiles: `F` deduces `void (*)(int)`.
- **Key Concept:** Pass objects, not overload sets; a lambda turns a name into an object.

**Fixed Version:**
```cpp
#include <iostream>
#include <string>

void show(int v) { std::cout << "int " << v << '\n'; }
void show(const std::string& s) { std::cout << "str " << s << '\n'; }

template <class F>
void twice(F f) {
    f(1);
    f(2);
}

int main() {
    twice([](const auto& v) { show(v); });   // int 1, int 2
}
```

---

#### Q7
```cpp
// Q: What does this print on GCC 11 (libstdc++)? Is the result guaranteed?
#include <functional>
#include <iostream>
#include <utility>

int main() {
    std::function<int()> source = [] { return 7; };
    std::function<int()> dest = std::move(source);
    std::cout << dest() << ' ' << std::boolalpha << static_cast<bool>(source) << '\n';
}
```

**Answer:**
```
7 false
The "false" is libstdc++ behaviour, not guaranteed: a moved-from std::function
is valid but unspecified.
```

**Explanation:**
- The move constructor transfers the target to `dest`.
- libstdc++ leaves `source` empty, so `bool(source)` is false and calling it would throw `bad_function_call`.
- The standard only promises a valid state; another library could leave a copy of the target behind.
- **Key Concept:** Do not use a moved-from `std::function` until you assign to it (`source = nullptr;` gives a defined empty state).

---

#### Q8
```cpp
// Q: What does this print?
#include <functional>
#include <iostream>

int main() {
    std::function<long(int)> fact = [&fact](int n) -> long {
        return n <= 1 ? 1 : n * fact(n - 1);
    };
    std::function<long(int)> saved = fact;
    fact = nullptr;
    try {
        std::cout << saved(1) << '\n';
        std::cout << saved(5) << '\n';
    } catch (const std::bad_function_call&) {
        std::cout << "bad_function_call\n";
    }
}
```

**Answer:**
```
1
bad_function_call
```

**Explanation:**
- `saved` holds a copy of the closure, but the closure's capture is a reference to the variable `fact`, not to itself.
- `saved(1)` returns 1 without recursing.
- `saved(5)` calls `fact(4)`, and `fact` was emptied, so it throws. Had `fact` gone out of scope instead, it would be UB (dangling reference).
- Why `auto sumTo = [&sumTo](int n) { ... };` does not compile at all, and the self-parameter fix, are in topic 03 (practice Q10, qa Q9).
- **Key Concept:** A recursive lambda stored in `std::function` refers to one specific variable; copies do not refer to themselves. Prefer `auto&& self` or C++23 deducing this.

---

#### Q9
```cpp
// Q: Which lines compile? (Each line is tried separately.)
#include <functional>
#include <string>

int main() {
    std::function<void(int)> a = [](long x) { (void)x; };          // line A
    std::function<void()> b = [] { return 42; };                   // line B
    std::function<void(int)> c = [](int& x) { ++x; };              // line C
    std::function<std::string()> d = [] { return "text"; };        // line D
    std::function<int()> e = [] { return std::string("9"); };      // line E
}
```

**Answer:**
```
A: compiles (int converts to long)
B: compiles (result is discarded for a void signature)
C: error: an int rvalue cannot bind to int&
D: compiles (const char* converts to std::string)
E: error: std::string does not convert to int
```

**Explanation:**
- `std::function<R(Args...)>` accepts a target if it is invocable with `Args...` as rvalues and the result converts to `R` (or `R` is `void`).
- Line C: the wrapper forwards its `int` parameter as an rvalue, which cannot bind to a non-const lvalue reference. GCC reports "conversion from ... to non-scalar type 'std::function<void(int)>' requested".
- Line E: the return type check fails the same way.
- **Key Concept:** The signature is a compatibility contract, not an exact match: implicit argument and return conversions are allowed.

**Fixed Version:**
```cpp
#include <functional>
#include <iostream>
#include <string>

int main() {
    std::function<void(int&)> c = [](int& x) { ++x; };   // signature takes int&
    int v = 1;
    c(v);
    std::function<int()> e = [] { return std::stoi("9"); };
    std::cout << v << ' ' << e() << '\n';                 // 2 9
}
```

---

#### Q10
```cpp
// Q: What does this print?
#include <functional>
#include <iostream>

struct Point {
    int x = 1;
    int y = 2;
};

int main() {
    Point p;
    int Point::*field = &Point::y;
    std::invoke(field, p) = 50;
    p.*field += 1;
    std::cout << p.x << ' ' << p.y << ' ' << std::invoke(&Point::x, p) << '\n';
}
```

**Answer:**
```
1 51 1
```

**Explanation:**
- `std::invoke` with a data member pointer and an lvalue object returns a reference to the member (`int&`), so it can be assigned.
- `p.*field` names `p.y` directly; `+= 1` makes it 51.
- `std::invoke(&Point::x, p)` reads `p.x`.
- **Key Concept:** Data member pointers are callables for `std::invoke` (that is how range projections like `&Point::y` work).

---

#### Q11
```cpp
// Q: What does this print, and what is the design problem?
#include <functional>
#include <iostream>

struct Limiter {
    const std::function<int()> nextTicket = [n = 0]() mutable { return ++n; };
};

int main() {
    const Limiter lim;
    lim.nextTicket();
    lim.nextTicket();
    std::cout << lim.nextTicket() << '\n';
}
```

**Answer:**
```
3
```

**Explanation:**
- `std::function::operator()` is a `const` member function, so calling it on a `const` object compiles.
- It invokes the stored `mutable` lambda as non-const, so `n` changes on every call.
- Design problem: `const` here does not mean "no state changes". Two threads calling `nextTicket()` on a shared `const Limiter` race on `n` (UB).
- `std::move_only_function<int() const>` (C++23) would reject the `mutable` lambda at compile time.
- **Key Concept:** `std::function`'s constness is shallow; it does not propagate to the stored callable.

---

#### Q12
```cpp
// Q: What does this print with GCC 11? What happens with GCC 13 or newer?
#include <functional>
#include <iostream>
#include <string>

struct Config {
    std::string host = "localhost";
    std::string port = "8080";
};

int main() {
    Config cfg;
    std::function<const std::string&()> get_host = [&cfg] { return cfg.host; };
    std::function<const std::string&()> get_port = [&cfg]() -> const std::string& {
        return cfg.port;
    };
    const std::string& h = get_host();
    std::cout << get_port() << ' ' << h << '\n';
}
```

**Answer:**
```
GCC 11 (-std=c++20): compiles without a warning; undefined behaviour.
One observed result: Segmentation fault. UBSan: "reference binding to null pointer
of type 'const struct basic_string'".
GCC 13 and GCC 14 (libstdc++, also in -std=c++20 mode): compile error on get_host:
"conversion from 'main()::<lambda()>' to non-scalar type
'std::function<const std::__cxx11::basic_string<char>&()>' requested".
```

**Explanation:**
- A lambda without `-> T` deduces its return type like `auto`: `[&cfg] { return cfg.host; }` returns `std::string` **by value**, a copy.
- `std::function<const std::string&()>` accepts any target whose result converts to `const std::string&`. Inside its call operator the returned temporary binds to that reference and dies before the caller sees it: `h` dangles.
- GCC 11 turns the dangling reference into a null one (UBSan reports the null binding inside libstdc++'s `std::function` call path), so the crash comes at the first use of `h`. Another compiler may print garbage instead.
- `get_port` is fine: its explicit `-> const std::string&` returns a reference to `cfg.port`, no temporary.
- C++23 (P2255) makes `std::function` reject a target whose result would bind a reference to a temporary; libstdc++ 13+ applies the check in every language mode.
- **Key Concept:** A `std::function` returning a reference needs a target that really returns a reference; a by-value lambda result becomes a dangling temporary.

**Fixed Version:**
```cpp
#include <functional>
#include <iostream>
#include <string>

struct Config {
    std::string host = "localhost";
    std::string port = "8080";
};

int main() {
    Config cfg;
    std::function<const std::string&()> get_host = [&cfg]() -> const std::string& {
        return cfg.host;                         // returns a reference, no temporary
    };
    std::function<std::string()> host_copy = [&cfg] { return cfg.host; };  // or a value
    const std::string& h = get_host();
    std::cout << h << ' ' << host_copy() << '\n';   // localhost localhost
}
```

---