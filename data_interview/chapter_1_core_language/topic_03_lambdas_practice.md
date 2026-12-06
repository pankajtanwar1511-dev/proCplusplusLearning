## TOPIC: Lambdas, Captures and Closures

### PRACTICE_TASKS: Output Prediction and Bug Hunting

#### Q1
```cpp
// Q: What does this print?
#include <iostream>

int main() {
    int x = 10;
    auto f = [x]() mutable { return ++x; };
    std::cout << f() << ' ';
    std::cout << f() << ' ';
    std::cout << f() << '\n';
    std::cout << x << '\n';
}
```

**Answer:**
```
11 12 13
10
```

**Explanation:**
- `[x]` copies `x` (10) into the closure when the lambda is created.
- `mutable` makes `operator()` non-const, so `++x` modifies the closure's member, and the change persists across calls on the same object.
- The outer `x` is a different object and is never touched.
- **Key Concept:** A by-value capture is the closure's own state; `mutable` lets the closure change it, never the original.

---

#### Q2
```cpp
// Q: Does this compile? If not, which line fails and why?
#include <iostream>

int main() {
    int hits = 0;
    int misses = 0;
    auto hit  = [&hits] { ++hits; };
    auto miss = [misses] { ++misses; };
    hit();
    miss();
    std::cout << hits << ' ' << misses << '\n';
}
```

**Answer:**
```
Compile error on the miss lambda:
error: increment of read-only variable 'misses'
```

**Explanation:**
- `operator()` is `const` by default, so the by-value member `misses` is read-only inside the body.
- The `hit` lambda compiles: modifying the object a reference refers to does not modify the closure's reference member.
- Adding `mutable` would compile but print `1 0`: the increment would change only the closure's copy.
- **Key Concept:** To change a caller's variable, capture it by reference; `mutable` is only for the closure's own copies.

**Fixed Version:**
```cpp
#include <iostream>

int main() {
    int hits = 0;
    int misses = 0;
    auto hit  = [&hits] { ++hits; };
    auto miss = [&misses] { ++misses; };
    hit();
    miss();
    std::cout << hits << ' ' << misses << '\n';   // 1 1
}
```

---

#### Q3
```cpp
// Q: Find the bug. What does the program print?
#include <functional>
#include <iostream>

std::function<int()> makeCounter() {
    int count = 0;
    return [&] { return ++count; };
}

int main() {
    auto next = makeCounter();
    std::cout << next() << ' ' << next() << '\n';
}
```

**Answer:**
```
Undefined behaviour: the lambda refers to count, which died when makeCounter returned.
Output is unpredictable. One possible result (GCC 11, -O0): segmentation fault.
Plain ASan printed garbage numbers; with ASAN_OPTIONS=detect_stack_use_after_return=1
it reports stack-use-after-return.
```

**Explanation:**
- `[&]` stores a reference to the local `count`. The closure is copied into the returned `std::function`, but `count` is destroyed at the end of `makeCounter`.
- `std::function` owns the closure object, not the variables the closure refers to.
- GCC 11 gives no warning at `-Wall -Wextra` for this pattern.
- **Key Concept:** A closure that escapes its scope must own its state: capture by value or with an init-capture.

**Fixed Version:**
```cpp
#include <functional>
#include <iostream>

std::function<int()> makeCounter() {
    return [count = 0]() mutable { return ++count; };   // state lives in the closure
}

int main() {
    auto next = makeCounter();
    std::cout << next() << ' ';
    std::cout << next() << '\n';   // 1 2
}
```

---

#### Q4
```cpp
// Q: What does this print?
#include <functional>
#include <iostream>
#include <vector>

int main() {
    std::vector<std::function<int()>> byRef, byVal;
    int i = 0;
    for (; i < 3; ++i) {
        byRef.push_back([&] { return i; });
        byVal.push_back([=] { return i; });
    }
    for (auto& f : byRef) std::cout << f() << ' ';
    std::cout << '\n';
    for (auto& f : byVal) std::cout << f() << ' ';
    std::cout << '\n';
}
```

**Answer:**
```
3 3 3
0 1 2
```

**Explanation:**
- All three `byRef` lambdas refer to the same variable `i`, which is 3 when they are called after the loop. `i` is still alive, so there is no UB.
- Each `byVal` lambda copied `i` at creation time: 0, 1, 2.
- If `i` were declared inside the `for` header, the by-reference lambdas would refer to a dead variable after the loop: UB.
- **Key Concept:** Reference captures see the variable's value at call time; value captures freeze it at creation time.

---

#### Q5
```cpp
// Q: What does this print?
#include <iostream>

template <class F>
void runThree(F f) {
    f();
    f();
    f();
}

int main() {
    auto counter = [n = 0]() mutable { return ++n; };
    runThree(counter);
    runThree(counter);
    std::cout << counter() << '\n';
}
```

**Answer:**
```
1
```

**Explanation:**
- `runThree` takes the callable by value: each call works on a fresh copy of the closure, starting at `n == 0`.
- The original `counter` is never invoked until the last line, so its first call returns 1.
- The same thing happens with standard algorithms (`std::generate`, `std::for_each`) and when a lambda is stored in `std::function`.
- **Key Concept:** Callables are passed by value by convention; state inside a `mutable` lambda does not flow back unless you capture shared state by reference or take `F&`.

**Fixed Version:**
```cpp
#include <iostream>

template <class F>
void runThree(F&& f) {      // forwarding reference: no copy
    f();
    f();
    f();
}

int main() {
    auto counter = [n = 0]() mutable { return ++n; };
    runThree(counter);
    runThree(counter);
    std::cout << counter() << '\n';   // 7
}
```

---

#### Q6
```cpp
// Q: Does this compile?
#include <iostream>

int main() {
    const int retries = 3;
    auto attempt = [retries]() mutable {
        --retries;
        return retries;
    };
    std::cout << attempt() << '\n';
}
```

**Answer:**
```
Compile error: decrement of read-only variable 'retries'
```

**Explanation:**
- A by-value capture keeps the declared type of the variable: the closure member is `const int`.
- `mutable` only removes `const` from `operator()`; it cannot remove `const` from a member's own type.
- An init-capture deduces with `auto` rules, which drop top-level `const`.
- **Key Concept:** `mutable` does not override a `const` variable's type; use `[r = retries]` to get a modifiable copy.

**Fixed Version:**
```cpp
#include <iostream>

int main() {
    const int retries = 3;
    auto attempt = [r = retries]() mutable {   // r is int
        --r;
        return r;
    };
    std::cout << attempt() << '\n';   // 2
}
```

---

#### Q7
```cpp
// Q: What does this print? (Compiled with -std=c++20)
#include <iostream>

struct Gauge {
    int level = 1;
    auto reader() {
        return [=] { return level * 10; };
    }
};

int main() {
    Gauge g;
    auto read = g.reader();
    g.level = 7;
    std::cout << read() << '\n';
}
```

**Answer:**
```
70
GCC also warns: implicit capture of 'this' via '[=]' is deprecated in C++20
```

**Explanation:**
- `[=]` did not copy `level`; it captured `this`. `level` in the body is `this->level`, read at call time.
- `g` is still alive, so this is well defined and shows reference semantics: the result reflects the later change.
- If `g` had been destroyed before the call, the same code would be UB.
- **Key Concept:** In a member function, `[=]` gives you the object by reference; write `[lv = level]` or `[*this]` to snapshot.

---

#### Q8
```cpp
// Q: What does this print?
#include <iostream>

int main() {
    auto tick = [](auto) {
        static int calls = 0;
        return ++calls;
    };
    std::cout << tick(1) << ' ';
    std::cout << tick(2) << ' ';
    std::cout << tick(3.0) << ' ';
    std::cout << tick('a') << ' ';
    std::cout << tick(4) << '\n';
}
```

**Answer:**
```
1 2 1 1 3
```

**Explanation:**
- A generic lambda's `operator()` is a member function template. Each argument type (`int`, `double`, `char`) instantiates a separate function.
- Each instantiation has its own `static int calls`.
- The `int` instantiation is called three times (1, 2, 3), `double` once, `char` once.
- **Key Concept:** `auto` parameters mean one function per type, including one set of statics per type.

---

#### Q9
```cpp
// Q: What does this print?
#include <iostream>

int main() {
    int total = 1;
    int& alias = total;
    auto bump = [alias]() mutable { return ++alias; };
    bump();
    bump();
    std::cout << total << ' ' << bump() << '\n';
}
```

**Answer:**
```
1 4
```

**Explanation:**
- Capturing a reference variable by value copies the object it refers to: the closure holds an `int`, not an `int&`.
- `bump()` modifies the closure's copy (2, 3), so `total` stays 1. The third call returns 4.
- `std::cout << total << ' ' << bump()` is safe: since C++17, `<<` operands are evaluated left to right, so `total` is read before the third call (and the call does not touch `total` anyway).
- To modify `total` through the lambda, capture `[&alias]` or `[&total]`.
- **Key Concept:** Value capture copies the referenced object; references do not survive into by-value captures.

---

#### Q10
```cpp
// Q: Does this compile?
#include <iostream>

int main() {
    auto sumTo = [&sumTo](int n) -> int {
        return n == 0 ? 0 : n + sumTo(n - 1);
    };
    std::cout << sumTo(4) << '\n';
}
```

**Answer:**
```
Compile error: use of 'sumTo' before deduction of 'auto'
```

**Explanation:**
- The type of `sumTo` is the closure type, which is only known after the lambda expression is complete. Inside its own initializer the name cannot be used.
- Explicit return type `-> int` does not help: the problem is the variable's type, not the lambda's return type.
- Fixes: self-passing (`[](auto&& self, int n)`), a `std::function` declared first, or C++23 deducing this.
- **Key Concept:** A lambda cannot capture the variable it initializes; recursion needs an explicit self parameter.

**Fixed Version:**
```cpp
#include <iostream>

int main() {
    auto sumTo = [](auto&& self, int n) -> int {
        return n == 0 ? 0 : n + self(self, n - 1);
    };
    std::cout << sumTo(sumTo, 4) << '\n';   // 10
}
```

---

#### Q11
```cpp
// Q: Does this compile in C++20? Both lambdas come from the same expression.
#include <iostream>

auto scaler(int k) {
    return [k](int x) { return x * k; };
}

int main() {
    auto twice = scaler(2);
    auto thrice = scaler(3);
    twice = thrice;
    std::cout << twice(5) << '\n';
}
```

**Answer:**
```
Compile error: use of deleted function (the closure's copy assignment operator)
```

**Explanation:**
- `twice` and `thrice` have the same closure type (one lambda expression), so the types match.
- A closure type with captures has a deleted copy assignment operator, even though its member (`int k`) is assignable.
- Copy construction is fine: `auto copy = thrice;` compiles.
- C++20 gives captureless closures a defaulted copy assignment; capturing ones still have none.
- **Key Concept:** To reassign a callback, store it in `std::function` (or a function pointer for captureless lambdas).

**Fixed Version:**
```cpp
#include <functional>
#include <iostream>

std::function<int(int)> scaler(int k) {
    return [k](int x) { return x * k; };
}

int main() {
    auto twice = scaler(2);
    auto thrice = scaler(3);
    twice = thrice;                       // std::function is assignable
    std::cout << twice(5) << '\n';        // 15
}
```

---
