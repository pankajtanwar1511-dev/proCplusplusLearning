## TOPIC: auto, decltype and Type Deduction

### PRACTICE_TASKS: Output Prediction and Bug Hunting

#### Q1
```cpp
// Q: What does this print?
#include <initializer_list>
#include <iostream>
#include <type_traits>

int main() {
    auto a = {1, 2, 3};
    auto b{5};
    auto c = {5};
    int arr[3] = {1, 2, 3};
    auto d = arr;
    auto& e = arr;

    std::cout << std::is_same_v<decltype(a), std::initializer_list<int>>
              << std::is_same_v<decltype(b), int>
              << std::is_same_v<decltype(c), int> << ' '
              << sizeof(d) << ' ' << sizeof(e) << '\n';
}
```

**Answer:**
```
110 8 12
```

**Explanation:**
- `a`: copy-list-initialization with `auto` deduces `std::initializer_list<int>`.
- `b`: direct-list-initialization with one element deduces `int` (C++17 rule, N3922).
- `c`: `auto c = {5};` is still an `initializer_list<int>`, so the third check is `0`.
- `d` is `int*` (array decays): 8 bytes on x86-64. `e` is `int(&)[3]`: `sizeof` of a reference is the size of the referred array, 12 bytes.
- **Key Concept:** `auto x = {...}` gives a list; `auto x{v}` gives `v`'s type; only references stop array decay.

---

#### Q2
```cpp
// Q: What does this print? Is the program well defined?
#include <iostream>

int counter = 0;

decltype(auto) next_value() {
    int v = ++counter;
    return (v);
}

int main() {
    const int& r = next_value();
    std::cout << r << '\n';
}
```

**Answer:**
```
Undefined behaviour: next_value() returns int& to a destroyed local.
GCC warns "reference to local variable 'v' returned [-Wreturn-local-addr]".
One possible result (GCC 11, -O0): Segmentation fault, because GCC replaces the
returned address of a local with a null pointer once it has warned.
```

**Explanation:**
- `return (v);` is an lvalue expression, so `decltype(auto)` deduces `int&`. The local `v` dies when the function returns.
- `const int& r` does not rescue it: lifetime extension only applies to temporaries (prvalues), not to a reference returned from a function.
- With `return v;` the function returns `int` and the program prints `1`.
- **Key Concept:** In `decltype(auto)`, `return (name);` returns a reference; never parenthesize a local.

**Fixed Version:**
```cpp
#include <iostream>

int counter = 0;

decltype(auto) next_value() {
    int v = ++counter;
    return v;                 // decltype(v) is int: returns by value
}

int main() {
    const int& r = next_value();   // binds to the returned temporary, extended
    std::cout << r << '\n';        // 1
}
```

---

#### Q3
```cpp
// Q: What does this print?
#include <iostream>
#include <string>

class Widget {
    std::string name_ = "gear";
public:
    const std::string& name() const { return name_; }
    void rename(const std::string& n) { name_ = n; }
};

int main() {
    Widget w;
    auto a = w.name();
    const auto& b = w.name();
    w.rename("spring");
    a += "!";
    std::cout << a << ' ' << b << ' ' << w.name() << '\n';
}
```

**Answer:**
```
gear! spring spring
```

**Explanation:**
- `auto a` drops the reference: `a` is an independent `std::string` copy taken before the rename, so it still says `gear`, and `+=` modifies only the copy.
- `const auto& b` binds to `w.name_` itself, so it sees `spring`.
- The copy costs an allocation for long strings; in a hot loop this matters.
- **Key Concept:** Plain `auto` on a reference-returning getter is a copy; `const auto&` is an alias.

---

#### Q4
```cpp
// Q: What does this print (GCC, libstdc++)?
#include <algorithm>
#include <iostream>
#include <vector>

int main() {
    std::vector<int> ids{7, 3, 7, 5, 7};
    // remove every copy of the first id
    ids.erase(std::remove(ids.begin(), ids.end(), ids.front()), ids.end());
    for (int id : ids) std::cout << id << ' ';
    std::cout << '\n';
}
```

**Answer:**
```
3 7 5 7
```

**Explanation:**
- `std::remove` takes the value as `const T&`, so `value` is a reference to `ids[0]`, an element inside the range being rearranged.
- The first kept element `3` is moved into `ids[0]`. From then on `value` reads `3`, so the later `7`s no longer match and are kept.
- The standard does not require the algorithm to copy `value`; this result is libstdc++ (GCC 11 and GCC 14), and another library may differ. ASan and UBSan report nothing: no memory error, just aliasing.
- Fixes: `int first = ids.front();` before the call, or C++23 `auto(ids.front())`, a prvalue decay-copy made before the call starts.
- **Key Concept:** A `const T&` parameter is an alias, not a snapshot; `auto(x)` (C++23) makes the snapshot explicit.

**Fixed Version:**
```cpp
#include <algorithm>
#include <iostream>
#include <vector>

int main() {
    std::vector<int> ids{7, 3, 7, 5, 7};
    auto last = std::remove(ids.begin(), ids.end(), auto(ids.front()));  // C++23
    ids.erase(last, ids.end());
    for (int id : ids) std::cout << id << ' ';   // 3 5
    std::cout << '\n';
}
```

---

#### Q5
```cpp
// Q: Does this compile? If not, which lines fail and why?
#include <iostream>

auto half(int x) {
    if (x % 2 == 0) return x / 2;
    return x / 2.0;
}

auto steps(int n) {
    return n <= 1 ? 0 : steps(n / 2) + 1;
}

int main() {
    std::cout << half(3) << ' ' << steps(8) << '\n';
}
```

**Answer:**
```
Compile errors:
  half:  inconsistent deduction for auto return type: 'int' and then 'double'
  steps: use of 'auto steps(int)' before deduction of 'auto'
```

**Explanation:**
- Every `return` in a function with a deduced return type must deduce the same type; `x / 2` is `int`, `x / 2.0` is `double`.
- `steps` calls itself inside its only `return`, before any return statement has fixed the type.
- Fixes: `return x / 2.0;` in both branches (or `-> double`), and an early `if (n <= 1) return 0;` before the recursive return.
- **Key Concept:** Deduced return types need one consistent type, known before any recursive use.

**Fixed Version:**
```cpp
#include <iostream>

auto half(int x) {
    if (x % 2 == 0) return x / 2.0;
    return x / 2.0;
}

auto steps(int n) {
    if (n <= 1) return 0;          // type fixed as int here
    return steps(n / 2) + 1;
}

int main() {
    std::cout << half(3) << ' ' << steps(8) << '\n';   // 1.5 3
}
```

---

#### Q6
```cpp
// Q: What does this print?
#include <cctype>
#include <iostream>
#include <string>

int main() {
    std::string word = "cat";
    auto up = std::toupper(static_cast<unsigned char>(word[0]));
    word[0] = up;
    auto tag = std::string(1, up) + word.back();
    std::cout << up << ' ' << word << ' ' << tag << '\n';
}
```

**Answer:**
```
67 Cat Ct
```

**Explanation:**
- `std::toupper` is a C function declared `int toupper(int)`. `auto up` deduces exactly that: `int`, value 67.
- Streaming an `int` prints the number, not the letter. `word[0] = up;` and `std::string(1, up)` convert back to `char` silently, which hides the mismatch everywhere except the output.
- Same trap with `std::getchar()`, `'a' + 1` and `std::tolower`: the C character API and integer promotion work in `int`.
- Fix: `auto up = static_cast<char>(std::toupper(...));` or declare `char up` explicitly.
- **Key Concept:** `auto` copies the declared return type of the call, and many character functions return `int`.

---

#### Q7
```cpp
// Q: What does this print on a 64-bit system?
#include <iostream>
#include <vector>

int main() {
    std::vector<int> v;
    auto last = v.size() - 1;
    std::cout << last << '\n';
    int count = 0;
    for (auto i = 0; i < 3; ++i) ++count;
    auto ratio = count / 2;
    std::cout << count << ' ' << ratio << '\n';
}
```

**Answer:**
```
18446744073709551615
3 1
```

**Explanation:**
- `v.size()` is `std::size_t` (unsigned 64-bit); `0 - 1` wraps around to `2^64 - 1`. Using `last` as a loop bound on an empty vector reads out of bounds.
- `auto ratio = count / 2;` is integer division (`int`), so `1`, not `1.5`: `auto` deduces from the expression, it does not "pick a good type".
- Use `std::ssize(v)` (C++20) for signed sizes, or test `v.empty()` first.
- **Key Concept:** `auto` faithfully keeps the expression's type, including unsigned wrap-around and integer division.

---

#### Q8
```cpp
// Q: What does this print?
#include <iostream>
#include <numeric>
#include <vector>

int main() {
    std::vector<double> prices{0.5, 0.5, 2.75};
    auto total = 0;
    for (double p : prices) total += p;
    auto avg = std::accumulate(prices.begin(), prices.end(), 0) / prices.size();
    std::cout << total << ' ' << avg << '\n';
}
```

**Answer:**
```
2 0
```

**Explanation:**
- `auto total = 0;` deduces `int` from the literal; the data being summed plays no part. Each `total += p` computes in `double` and converts back to `int`, truncating: `0.5` gives 0, again 0, then `2.75` gives 2.
- `std::accumulate` deduces its accumulator type `T` from the third argument the same way: `0` makes it `int`, so the running sum is also truncated to 2.
- `2 / prices.size()` then converts `2` to `std::size_t` and does integer division: 0.
- `-Wall -Wextra` is silent. `-Wconversion` (GCC 11) warns only on the loop ("conversion from 'double' to 'int' may change value [-Wfloat-conversion]"); the truncation inside `std::accumulate` happens in a system header and is not reported.
- **Key Concept:** `auto` and template deduction take the type of the initializer you write; `0` means `int`, so start sums with `0.0` (or the element type, `T{}`).

**Fixed Version:**
```cpp
#include <iostream>
#include <numeric>
#include <vector>

int main() {
    std::vector<double> prices{0.5, 0.5, 2.75};
    auto total = 0.0;                                   // double from the literal
    for (double p : prices) total += p;
    auto avg = std::accumulate(prices.begin(), prices.end(), 0.0) / prices.size();
    std::cout << total << ' ' << avg << '\n';           // 3.75 1.25
}
```

---

#### Q9
```cpp
// Q: What does this print?
#include <iostream>
#include <utility>

int main() {
    std::pair<int, int> p{1, 2};
    auto [a, b] = p;
    auto& [c, d] = p;
    a = 10;
    c = 20;
    d += b;
    std::cout << p.first << ' ' << p.second << ' ' << a << '\n';
}
```

**Answer:**
```
20 4 10
```

**Explanation:**
- `auto [a, b] = p;` copies `p` into a hidden object; `a` and `b` name its members, so `a = 10` does not touch `p`.
- `auto& [c, d] = p;` makes the hidden object a reference to `p`; `c = 20` sets `p.first`.
- `d += b` adds the copy's `second` (2) to `p.second`: `4`.
- **Key Concept:** The `auto`, `auto&` or `const auto&` in a structured binding applies to the one hidden object, not to each name.

---

#### Q10
```cpp
// Q: Does this compile? If not, which line fails?
#include <iostream>

int main() {
    int x = 1, y = 2;
    const auto p = &x;
    *p = 5;
    const auto* q = &x;
    q = &y;
    *q = 6;
    p = &y;
    std::cout << x << y << '\n';
}
```

**Answer:**
```
Compile errors on two lines:
  *q = 6;  assignment of read-only location '* q'
  p = &y;  assignment of read-only variable 'p'
```

**Explanation:**
- `const auto p = &x;` deduces `auto = int*` and makes that whole type const: `int* const`. Writing through `p` is fine; reseating it is not.
- `const auto* q` deduces `auto = int`, giving `const int*`: reseating is fine, writing through it is not.
- Remove the two bad lines and it prints `52`.
- **Key Concept:** `const auto` constifies the deduced type itself; `const auto*` constifies the pointee.

---

#### Q11
```cpp
// Q: What does this print?
#include <iostream>
#include <type_traits>
#include <typeinfo>

int main() {
    int x = 1;
    const int& r = x;
    auto a = r;
    decltype(r) b = x;
    decltype((x)) c = x;
    std::cout << (typeid(r) == typeid(int)) << (typeid(b) == typeid(a)) << ' '
              << std::is_same_v<decltype(a), decltype(b)>
              << std::is_reference_v<decltype(c)> << '\n';
}
```

**Answer:**
```
11 01
```

**Explanation:**
- `typeid` strips references and top-level cv-qualifiers, so `const int&`, `int` and `int` all compare equal: `1` and `1`.
- `a` is `int` (plain `auto`), `b` is `const int&` (`decltype` of a name keeps the declared type): not the same, `0`.
- `decltype((x))` is `int&` because `(x)` is an lvalue expression: `1`.
- **Key Concept:** `typeid` cannot show `auto` vs `decltype` differences; `std::is_same_v` can.

---

#### Q12
```cpp
// Q: Which declarations compile?
#include <initializer_list>

template <class T> void take(T) {}

int main() {
    auto a{1, 2};          // (1)
    auto b = {1, 2.0};     // (2)
    auto c = {1, 2};       // (3)
    take({1, 2});          // (4)
    take(c);               // (5)
}
```

**Answer:**
```
(1) error: direct-list-initialization of 'auto' requires exactly one element
(2) error: unable to deduce 'std::initializer_list<auto>' from '{1, 2.0e+0}'
(3) compiles: std::initializer_list<int>
(4) error: no matching function for call to 'take(<brace-enclosed initializer list>)'
(5) compiles: T = std::initializer_list<int>
```

**Explanation:**
- `auto x{...}` takes exactly one element.
- `auto x = {...}` deduces `initializer_list<E>`, and all elements must have the same type `E`.
- A template parameter `T` never deduces `initializer_list` from a braced list (non-deduced context); `auto` has a special rule that templates lack.
- Once the list is a named object (`c`), it is an ordinary argument of type `initializer_list<int>`.
- **Key Concept:** Only `auto` turns braces into `initializer_list`; templates refuse to guess.

---
