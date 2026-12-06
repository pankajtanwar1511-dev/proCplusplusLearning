## TOPIC: Forwarding References and Perfect Forwarding

### PRACTICE_TASKS: Output Prediction and Bug Hunting

#### Q1
```cpp
// Q: What does this print? Find the bug in Registry::add.
#include <iostream>
#include <string>
#include <utility>
#include <vector>

struct Registry {
    std::vector<std::string> names;
    template <class T>
    void add(T&& name) { names.push_back(std::move(name)); }
};

int main() {
    Registry r;
    std::string user = "alice";
    r.add(user);
    r.add(std::string("bob"));
    std::cout << r.names[0] << ' ' << r.names[1] << " user=[" << user << "]\n";
}
```

**Answer:**
```
alice bob user=[]
```

**Explanation:**
- `add(user)` deduces `T = std::string&`; `std::move(name)` unconditionally casts it to an rvalue, so `push_back` moves out of the caller's `user`, leaving it empty (libstdc++ in practice; "valid but unspecified" by the standard).
- The caller passed an lvalue and expected a copy. The bug is invisible in tests that only pass temporaries.
- clang-tidy flags this as `bugprone-move-forwarding-reference`.
- **Key Concept:** On a forwarding reference use `std::forward<T>`, never `std::move`.

**Fixed Version:**
```cpp
#include <iostream>
#include <string>
#include <utility>
#include <vector>

struct Registry {
    std::vector<std::string> names;
    template <class T>
    void add(T&& name) { names.push_back(std::forward<T>(name)); }
};

int main() {
    Registry r;
    std::string user = "alice";
    r.add(user);                   // copied
    r.add(std::string("bob"));     // moved
    std::cout << r.names[0] << ' ' << r.names[1] << " user=[" << user << "]\n";
    // alice bob user=[alice]
}
```

---

#### Q2
```cpp
// Q: Does this compile? If not, which call fails and why?
#include <iostream>
#include <string>
#include <utility>

template <class T>
class Slot {
    T value_{};
public:
    void set(T&& v) { value_ = std::forward<T>(v); }
    const T& get() const { return value_; }
};

int main() {
    Slot<std::string> s;
    s.set(std::string("temp"));
    std::string name = "kept";
    s.set(name);
    std::cout << s.get() << '\n';
}
```

**Answer:**
```
Compile error on s.set(name):
cannot bind rvalue reference of type 'std::__cxx11::basic_string<char>&&'
to lvalue of type 'std::string'
```

**Explanation:**
- `T` is fixed to `std::string` when `Slot<std::string>` is instantiated, so `set` takes `std::string&&`: a plain rvalue reference, not a forwarding reference.
- The `std::forward<T>` inside does not make it one; it simply acts like `std::move` here.
- Fix: two overloads (`const T&` and `T&&`), a by-value `set(T v)` with a move, or a member template `template<class U> void set(U&& v)`.
- **Key Concept:** `T&&` is forwarding only when `T` is deduced by the call itself.

**Fixed Version:**
```cpp
#include <iostream>
#include <string>
#include <utility>

template <class T>
class Slot {
    T value_{};
public:
    void set(T v) { value_ = std::move(v); }     // one sink for both categories
    const T& get() const { return value_; }
};

int main() {
    Slot<std::string> s;
    s.set(std::string("temp"));
    std::string name = "kept";
    s.set(name);
    std::cout << s.get() << '\n';   // kept
}
```

---

#### Q3
```cpp
// Q: Does this compile? If so, what does it print?
#include <iostream>
#include <string>
#include <utility>

class Tag {
    std::string text_;
public:
    template <class T>
    Tag(T&& t) : text_(std::forward<T>(t)) {}
    Tag(const Tag& o) : text_(o.text_) { std::cout << "copy\n"; }
    const std::string& text() const { return text_; }
};

int main() {
    Tag a("red");
    const Tag b("blue");
    Tag c(b);
    Tag d(a);
    std::cout << c.text() << ' ' << d.text() << '\n';
}
```

**Answer:**
```
Compile error on Tag d(a):
no matching function for call to 'std::__cxx11::basic_string<char>::basic_string(Tag&)'
```

**Explanation:**
- `Tag c(b);` with a `const Tag` lvalue: the template (`T = const Tag&`) and the copy constructor are both exact matches; the non-template wins. That line is fine.
- `Tag d(a);` with a non-const lvalue: the template deduces `T = Tag&`, an exact match, while the copy constructor needs to add `const`. The template wins and tries to build a `std::string` from a `Tag&`.
- If `text_` had a type constructible from anything (say a `std::any`), it would compile and silently do the wrong thing.
- **Key Concept:** Constrain forwarding constructors so they never accept the class itself.

**Fixed Version:**
```cpp
#include <iostream>
#include <string>
#include <type_traits>
#include <utility>

class Tag {
    std::string text_;
public:
    template <class T>
        requires (!std::is_base_of_v<Tag, std::remove_cvref_t<T>>)
    Tag(T&& t) : text_(std::forward<T>(t)) {}
    Tag(const Tag& o) : text_(o.text_) { std::cout << "copy\n"; }
    const std::string& text() const { return text_; }
};

int main() {
    Tag a("red");
    const Tag b("blue");
    Tag c(b);                                     // copy
    Tag d(a);                                     // copy
    std::cout << c.text() << ' ' << d.text() << '\n';   // blue red
}
```

---

#### Q4
```cpp
// Q: What does this print?
#include <iostream>
#include <string>
#include <utility>
#include <vector>

template <class T>
void broadcast(T&& msg, std::vector<std::string>& inboxes, int n) {
    for (int i = 0; i < n; ++i)
        inboxes.push_back(std::forward<T>(msg));
}

int main() {
    std::vector<std::string> a, b;
    std::string note = "ping";
    broadcast(note, a, 3);
    broadcast(std::string("pong"), b, 3);
    for (auto& s : a) std::cout << '[' << s << ']';
    std::cout << '\n';
    for (auto& s : b) std::cout << '[' << s << ']';
    std::cout << '\n';
}
```

**Answer:**
```
[ping][ping][ping]
[pong][][]
```

**Explanation:**
- With the lvalue `note`, `T = std::string&` and `std::forward` returns an lvalue each time: three copies.
- With an rvalue, `T = std::string` and every iteration casts `msg` to an rvalue: the first `push_back` moves the string out, the next two push moved-from (empty in libstdc++) strings.
- Forwarding inside a loop is forwarding more than once.
- **Key Concept:** Forward only at the last use; inside a loop, pass `msg` as an lvalue and forward (or move) only on the final iteration, if at all.

**Fixed Version:**
```cpp
#include <iostream>
#include <string>
#include <utility>
#include <vector>

template <class T>
void broadcast(T&& msg, std::vector<std::string>& inboxes, int n) {
    if (n <= 0) return;
    for (int i = 0; i < n - 1; ++i)
        inboxes.push_back(msg);                   // copies
    inboxes.push_back(std::forward<T>(msg));      // last use may move
}

int main() {
    std::vector<std::string> b;
    broadcast(std::string("pong"), b, 3);
    for (auto& s : b) std::cout << '[' << s << ']';
    std::cout << '\n';                            // [pong][pong][pong]
}
```

---

#### Q5
```cpp
// Q: Which calls compile?
#include <cstddef>
#include <iostream>
#include <utility>

void open_file(const char* path) { std::cout << (path ? path : "(null)") << '\n'; }

template <class T>
void logged_open(T&& path) { open_file(std::forward<T>(path)); }

int main() {
    open_file(0);           // (1)
    open_file(NULL);        // (2)
    logged_open(0);         // (3)
    logged_open(NULL);      // (4)
    logged_open(nullptr);   // (5)
    logged_open("a.txt");   // (6)
}
```

**Answer:**
```
(1) (2) (5) (6) compile; (3) and (4) are errors:
(3) invalid conversion from 'int' to 'const char*'
(4) invalid conversion from 'long int' to 'const char*'   (GCC: NULL is __null, deduced as long)
```

**Explanation:**
- A literal `0` (and `NULL`) is a **null pointer constant**, so the direct calls convert it to `const char*`.
- Through the wrapper, `T` is deduced as `int` (or `long`), and inside the wrapper `path` is an integer **variable**, which is not a null pointer constant.
- `nullptr` has type `std::nullptr_t`, which converts to any pointer type even after forwarding.
- `"a.txt"` deduces `T = const char(&)[6]`; the array reference decays to `const char*` at the call.
- With (3) and (4) removed the output is `(null)`, `(null)`, `(null)`, `a.txt`.
- **Key Concept:** Forwarding loses "null pointer constant"; always use `nullptr`.

---

#### Q6
```cpp
// Q: What does this print on x86-64?
#include <iostream>

template <class T>
void by_value(T x) { std::cout << sizeof(x) << ' '; }

template <class T>
void by_forward(T&& x) { std::cout << sizeof(x) << ' '; }

int main() {
    const char word[] = "hello";
    int nums[4] = {};
    by_value(word);
    by_forward(word);
    by_value(nums);
    by_forward(nums);
    by_forward("hi");
    std::cout << '\n';
}
```

**Answer:**
```
8 6 8 16 3 
```

**Explanation:**
- By value, arrays decay: `T` is `const char*` and `int*`, 8 bytes each.
- A forwarding reference binds to the array itself: `T = const char(&)[6]` (5 letters plus `'\0'`) and `T = int(&)[4]` (16 bytes). `sizeof` of a reference gives the size of the referred object.
- `"hi"` is an lvalue of type `const char[3]` (string literals are lvalues), so `T = const char(&)[3]`: `3`.
- **Key Concept:** Forwarding references preserve array types; each distinct array length is a separate instantiation.

---

#### Q7
```cpp
// Q: What does this print?
#include <iostream>
#include <utility>

void log(int)                  { std::cout << "int "; }
template <class T> void log(T&&) { std::cout << "template "; }

int main() {
    int i = 1;
    const int ci = 2;
    short s = 3;
    log(i);
    log(ci);
    log(42);
    log(s);
    log(4L);
    std::cout << '\n';
}
```

**Answer:**
```
int int int template template 
```

**Explanation:**
- `log(i)`, `log(ci)`, `log(42)`: the template gives an identity reference binding and the non-template needs only an lvalue-to-rvalue conversion (still "exact match" rank). Neither is better, so the tie-breaker "non-template wins" applies.
- `log(s)`: the template is an exact match (`short&`); the non-template needs a promotion (`short` to `int`), which ranks lower. Template wins.
- `log(4L)`: exact match for the template vs a conversion (`long` to `int`) for the non-template. Template wins.
- Overloading a concrete function with a forwarding-reference template catches every type that is not exactly `int`.
- **Key Concept:** A forwarding template is an exact match for any type; only exact-match ties go to the non-template.

---

#### Q8
```cpp
// Q: Which calls compile?
#include <iostream>
#include <string>
#include <utility>

template <class T>
void observe(const T& v) { std::cout << v << '\n'; }

template <class T>
void observe(const T&&) = delete;

int main() {
    std::string kept = "kept";
    observe(kept);                    // (1)
    observe(std::string("temp"));     // (2)
    observe(std::as_const(kept));     // (3)
}
```

**Answer:**
```
(1) and (3) compile; (2) is an error:
use of deleted function 'void observe(const T&&) [with T = std::__cxx11::basic_string<char>]'
```

**Explanation:**
- `const T&&` is not a forwarding reference: it binds only to rvalues. For a temporary it is a better match than `const T&`, and it is deleted, so the call fails.
- For lvalues (const or not) only `const T&` is viable.
- This is how `std::ref` and `std::cref` refuse temporaries (`void ref(const T&&) = delete;`), preventing dangling `reference_wrapper`s.
- `std::as_const` (C++17, `<utility>`) just adds `const` to an lvalue: still an lvalue, so `const T&` is chosen.
- **Key Concept:** `const T&&` = "rvalues only"; deleting it is the standard way to reject temporaries.

---

#### Q9
```cpp
// Q: What does this print?
#include <iostream>

int counter = 10;
int& current() { return counter; }

template <class F>
auto copy_result(F f) { return f(); }

template <class F>
decltype(auto) exact_result(F f) { return f(); }

int main() {
    auto a = copy_result(current);
    a = 1;
    decltype(auto) b = exact_result(current);
    b = 2;
    exact_result(current) += 5;
    std::cout << a << ' ' << b << ' ' << counter << '\n';
}
```

**Answer:**
```
1 7 7
```

**Explanation:**
- `copy_result` returns `auto`: the `int&` from `current()` decays to an `int` copy; `a = 1` changes only the copy.
- `exact_result` returns `decltype(auto)`, which is `int&` here; `decltype(auto) b` is also `int&`, so `b = 2` sets `counter` to 2.
- `exact_result(current) += 5` writes through the returned reference: `counter` becomes 7, and `b` (an alias of `counter`) reads 7.
- **Key Concept:** A transparent wrapper returns `decltype(auto)`; plain `auto` silently turns references into copies.

---

#### Q10
```cpp
// Q: Is this program well defined? What does it print?
#include <iostream>
#include <string>

template <class F, class... Args>
auto defer(F f, Args&&... args) {
    return [f, &args...]() { f(args...); };
}

void print(const std::string& s) { std::cout << s << '\n'; }

int main() {
    std::string kept = "kept";
    auto t1 = defer(print, kept);
    auto t2 = defer(print, std::string("a temporary that is long enough to allocate"));
    t1();
    t2();
}
```

**Answer:**
```
Undefined behaviour in t2(): it reads a destroyed temporary.
t1() is fine and prints "kept".
With -fsanitize=address: "heap-use-after-free" on the t2() call (the dead string's buffer).
One possible result without sanitizers (GCC 11, -O0): "kept", then a line of garbage bytes.
```

**Explanation:**
- `[&args...]` captures references to whatever `args` refer to. For `kept` that is the caller's variable, which outlives `t1`.
- For `t2`, `args` refers to a temporary `std::string` that is destroyed at the end of the full-expression `auto t2 = defer(...);`. Calling `t2()` reads a dead object.
- Lifetime extension does not apply: the temporary was bound to a function parameter, not to a local reference.
- Fix: capture by value with forwarding, `[f, ...args = std::forward<Args>(args)]` (C++20): lvalues are copied, rvalues moved.
- **Key Concept:** A stored callback must own its arguments; capture forwarded values, not references.

**Fixed Version:**
```cpp
#include <iostream>
#include <string>
#include <utility>

template <class F, class... Args>
auto defer(F f, Args&&... args) {
    return [f, ...args = std::forward<Args>(args)]() { f(args...); };   // C++20
}

void print(const std::string& s) { std::cout << s << '\n'; }

int main() {
    std::string kept = "kept";
    auto t1 = defer(print, kept);
    auto t2 = defer(print, std::string("a temporary that is long enough to allocate"));
    t1();   // kept
    t2();   // a temporary that is long enough to allocate
}
```

---

#### Q11
```cpp
// Q: Which of the five calls compile?
#include <utility>

template <class T>
void take(T&& x) { (void)x; }

int main() {
    int a = 1;
    take<int&&>(10);   // (1)
    take<int&&>(a);    // (2)
    take<int&>(a);     // (3)
    take<int&>(10);    // (4)
    take<int>(a);      // (5)
}
```

**Answer:**
```
(1) and (3) compile.
(2) cannot bind rvalue reference of type 'int&&' to lvalue of type 'int'
(4) cannot bind non-const lvalue reference of type 'int&' to an rvalue of type 'int'
(5) cannot bind rvalue reference of type 'int&&' to lvalue of type 'int'
```

**Explanation:**
- With an explicit template argument there is no deduction, so the parameter is just `T&&` after collapsing.
  - `T = int&&`: `int&& &&` is `int&&`: rvalues only.
  - `T = int&`: `int& &&` is `int&`: non-const lvalues only.
  - `T = int`: `int&&`: rvalues only.
- Explicit `T = int&&` is the only way `T` itself becomes an rvalue reference type; deduction never produces it.
- **Key Concept:** Forwarding behaviour comes from deduction; spelling `T` explicitly turns the parameter into an ordinary reference.

---

#### Q12
```cpp
// Q: Does this compile? If not, why, and how do you fix it?
#include <iostream>
#include <utility>
#include <vector>

void show(const std::vector<int>& v) { std::cout << v.size() << '\n'; }

template <class T>
void relay(T&& arg) { show(std::forward<T>(arg)); }

int main() {
    show({1, 2, 3});
    relay({1, 2, 3});
}
```

**Answer:**
```
Compile error on relay({1, 2, 3}):
no matching function for call to 'relay(<brace-enclosed initializer list>)'
couldn't deduce template parameter 'T'
```

**Explanation:**
- `show({1, 2, 3})` works: the parameter type is known, so the braced list initializes a `std::vector<int>`.
- A braced-init-list has no type, so it cannot deduce `T`: it is a non-deduced context for a forwarding reference (unlike `auto x = {...}`, which has a special rule).
- Fixes: `relay(std::vector<int>{1, 2, 3});`, or `auto il = {1, 2, 3}; relay(il);` (then `T = std::initializer_list<int>&`, which converts to `std::vector<int>`), or an extra overload taking `std::initializer_list<int>`.
- **Key Concept:** Braces need a target type; forwarding templates do not have one at the call site.

**Fixed Version:**
```cpp
#include <iostream>
#include <utility>
#include <vector>

void show(const std::vector<int>& v) { std::cout << v.size() << '\n'; }

template <class T>
void relay(T&& arg) { show(std::forward<T>(arg)); }

int main() {
    show({1, 2, 3});                    // 3
    relay(std::vector<int>{1, 2, 3});   // 3
}
```

---
