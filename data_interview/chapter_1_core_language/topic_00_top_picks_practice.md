## TOPIC: Top 50: Must-Know Core Language and Object Model Interview Questions

### PRACTICE_TASKS: The Must-Know Code Puzzles

#### Q1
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
- Deep dive: Topic 1, auto, decltype and Type Deduction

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
- Deep dive: Topic 1, auto, decltype and Type Deduction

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
- Deep dive: Topic 2, Forwarding References and Perfect Forwarding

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

#### Q4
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
- Deep dive: Topic 2, Forwarding References and Perfect Forwarding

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

#### Q5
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
- Deep dive: Topic 3, Lambdas, Captures and Closures

---

#### Q6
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
- Deep dive: Topic 3, Lambdas, Captures and Closures

---

#### Q7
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
- Deep dive: Topic 4, std::function, Function Pointers and Invoke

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
- Deep dive: Topic 4, std::function, Function Pointers and Invoke

---

#### Q9
```cpp
// Q: What does this print?
#include <iostream>

struct Shape {
    virtual ~Shape() = default;
    virtual void draw(int scale = 1) const { std::cout << "Shape " << scale << '\n'; }
};

struct Circle : Shape {
    void draw(int scale = 2) const override { std::cout << "Circle " << scale << '\n'; }
};

int main() {
    Circle c;
    const Shape& s = c;
    s.draw();
    c.draw();
}
```

**Answer:**
```
Circle 1
Circle 2
```

**Explanation:**
- `s.draw()`: the default argument is taken from the declaration found through the static type `Shape`, so the call is `draw(1)`; dispatch then picks `Circle::draw`.
- `c.draw()`: static type `Circle`, so the default is `2`.
- GCC 11 does not warn about the differing defaults.
- **Key Concept:** Default arguments are bound statically, bodies dynamically. Never redefine defaults in an override.
- Deep dive: Topic 5, Inheritance and Virtual Dispatch

---

#### Q10
```cpp
// Q: What does this print?
#include <iostream>

struct Logger {
    virtual ~Logger() = default;
    virtual void log(int code) { std::cout << "Logger::log(int) " << code << '\n'; }
};

struct FileLogger : Logger {
    void log(double value) { std::cout << "FileLogger::log(double) " << value << '\n'; }
};

int main() {
    FileLogger f;
    Logger& base = f;
    f.log(7);
    base.log(7);
}
```

**Answer:**
```
FileLogger::log(double) 7
Logger::log(int) 7
```

**Explanation:**
- `FileLogger::log(double)` has a different signature, so it does not override; it **hides** `Logger::log(int)` for lookups through `FileLogger`.
- `f.log(7)`: lookup finds only `log(double)` in `FileLogger`; `7` converts to `7.0`, printed as `7`.
- `base.log(7)`: lookup in `Logger` finds the virtual `log(int)`; its final overrider in `FileLogger` is still `Logger::log(int)`.
- GCC 11 with `-Woverloaded-virtual` (or GCC 13 with plain `-Wall`): "'virtual void Logger::log(int)' was hidden".
- **Key Concept:** Same name in a derived class hides; only the same signature overrides.
- Deep dive: Topic 5, Inheritance and Virtual Dispatch

---

#### Q11
```cpp
// Q: What does this print? Is it correct?
#include <iostream>

struct Named { virtual ~Named() = default; int name_id = 1; };
struct Sized { virtual ~Sized() = default; int size = 2; };
struct Image : Named, Sized { int pixels = 3; };

void on_event(void* user_data) {
    auto* s = static_cast<Sized*>(user_data);     // callback assumes a Sized*
    std::cout << s->size << '\n';
}

int main() {
    Image img;
    on_event(&img);                               // Image* -> void*: no adjustment
    on_event(static_cast<Sized*>(&img));          // Sized* -> void*: correct subobject
}
```

**Answer:**
```
Undefined behaviour in the first call. Observed (GCC 11, x86-64):
1
2
```

**Explanation:**
- `&img` converted to `void*` is the address of the complete `Image`, where the `Named` subobject lives.
- `static_cast<Sized*>(void*)` assumes the address already points to a `Sized`; it reads `Named::name_id` (1) as `size`.
- UBSan: "member access within address ... which does not point to an object of type 'Sized'".
- The second call converts to `Sized*` before erasing, so the pointer is adjusted by 16 and the result is correct.
- **Key Concept:** Restore a `void*` only to the exact type it was created from.
- Deep dive: Topic 6, Object Layout, Multiple and Virtual Inheritance

---

#### Q12
```cpp
// Q: What does this print?
#include <iostream>

struct Device {
    int id;
    Device(int i = 0) : id(i) { std::cout << "Device(" << i << ")\n"; }
};

struct Input : virtual Device {
    Input() : Device(1) { std::cout << "Input\n"; }
};

struct Output : virtual Device {
    Output() : Device(2) { std::cout << "Output\n"; }
};

struct Terminal : Input, Output {
    Terminal() { std::cout << "Terminal\n"; }
};

int main() {
    Terminal t;
    std::cout << "id = " << t.id << '\n';
    Input alone;
    std::cout << "id = " << alone.id << '\n';
}
```

**Answer:**
```
Device(0)
Input
Output
Terminal
id = 0
Device(1)
Input
id = 1
```

**Explanation:**
- The virtual base is initialized by the most-derived class. `Terminal` does not mention `Device`, so `Device`'s default argument `0` is used.
- `Input() : Device(1)` and `Output() : Device(2)` are ignored while constructing a `Terminal`.
- A standalone `Input` is itself the most-derived object, so its initializer `Device(1)` is used.
- `Device` is constructed once and before both intermediate bases.
- **Key Concept:** Only the most-derived class initializes virtual bases.
- Deep dive: Topic 6, Object Layout, Multiple and Virtual Inheritance

---

#### Q13
```cpp
// Q: What does this print?
#include <iostream>
#include <vector>

int main() {
    int balance = -5;
    unsigned limit = 10;
    std::cout << (balance < limit ? "within" : "over") << '\n';

    unsigned short small_limit = 10;
    std::cout << (balance < small_limit ? "within" : "over") << '\n';

    std::vector<int> v;
    std::cout << (v.size() - 1 > 1000) << ' ' << (static_cast<int>(v.size()) - 1) << '\n';
}
```

**Answer:**
```
over
within
1 -1
```

**Explanation:**
- `int < unsigned`: `balance` converts to `unsigned`, becoming `4294967291`, which is not less than 10.
- `unsigned short` is promoted to `int` first, so the second comparison is a signed `-5 < 10`.
- `v.size() - 1` on an empty vector wraps to `SIZE_MAX`; converting the size to `int` first gives `-1`.
- GCC `-Wall` warns `-Wsign-compare` on the first comparison only.
- **Key Concept:** Promotions to `int` happen first; then a signed operand meeting an unsigned one of equal or greater rank becomes unsigned.
- Deep dive: Topic 7, Casts, RTTI and Implicit Conversions

---

#### Q14
```cpp
// Q: Is this program well defined? What can it print?
#include <iostream>
#include <string>

struct Event { virtual ~Event() = default; };
struct Click : Event { int x = 10, y = 20; };
struct Key : Event { char code = 'k'; };

void handle(Event* e) {
    Click* c = static_cast<Click*>(e);     // "we only ever get clicks here"
    std::cout << "click at " << c->x << ',' << c->y << '\n';
}

int main() {
    Click c;
    Key k;
    handle(&c);
    handle(&k);
}
```

**Answer:**
```
Undefined behaviour on handle(&k).
First line: click at 10,20
Second line: one possible output (GCC 11, -O0, x86-64) is garbage: "click at 1892804459,32753"
(x and y overlap Key's code byte and its uninitialized padding). With -fsanitize=undefined:
runtime error: downcast of address ... which does not point to an object of type 'Click'
```

**Explanation:**
- `static_cast<Click*>(e)` compiles because `Click` derives from `Event`, but it does not check the dynamic type.
- For a `Key`, the "`Click`" members are read from bytes that hold something else (on x86-64 both classes are 16 bytes; `x` lands on `code` plus padding): UB that may print garbage, crash, or appear to work.
- `dynamic_cast<Click*>(e)` returns `nullptr` for the `Key` and lets the code react.
- **Key Concept:** A downcast whose correctness is not guaranteed by the program's structure must be a `dynamic_cast` (or, better, a virtual function).
- Deep dive: Topic 7, Casts, RTTI and Implicit Conversions

**Fixed Version:**
```cpp
#include <iostream>

struct Event { virtual ~Event() = default; };
struct Click : Event { int x = 10, y = 20; };
struct Key : Event { char code = 'k'; };

void handle(Event* e) {
    if (auto* c = dynamic_cast<Click*>(e))
        std::cout << "click at " << c->x << ',' << c->y << '\n';
    else
        std::cout << "not a click\n";
}

int main() {
    Click c;
    Key k;
    handle(&c);   // click at 10,20
    handle(&k);   // not a click
}
```

---

#### Q15
```cpp
// Q: What does this print?
#include <iostream>
#include <string>

int main() {
    try {
        throw "disk full";
    } catch (const std::string& s) {
        std::cout << "string: " << s << '\n';
    } catch (const char* s) {
        std::cout << "c-string: " << s << '\n';
    }

    try {
        throw 7;
    } catch (long) {
        std::cout << "long\n";
    } catch (unsigned) {
        std::cout << "unsigned\n";
    } catch (...) {
        std::cout << "unknown\n";
    }
}
```

**Answer:**
```
c-string: disk full
unknown
```

**Explanation:**
- A string literal decays: the exception object has type `const char*`. `std::string`'s converting constructor is a user-defined conversion, which handler matching never uses.
- `throw 7` throws an `int`. Integral conversions (`int` to `long`, `int` to `unsigned`) are not applied when matching handlers.
- Only derived-to-base and pointer conversions are allowed.
- **Key Concept:** Handlers match by type, not by convertibility; throw class types derived from `std::exception`.
- Deep dive: Topic 8, Exceptions and noexcept

---

#### Q16
```cpp
// Q: What does this print?
#include <iostream>

struct UploadError {
    int attempts = 1;
};

int main() {
    try {
        try {
            throw UploadError{};
        } catch (UploadError e) {
            e.attempts = 5;
            throw;
        }
    } catch (const UploadError& e) {
        std::cout << "attempts = " << e.attempts << '\n';
    }
}
```

**Answer:**
```
attempts = 1
```

**Explanation:**
- `catch (UploadError e)` copies the exception object into the parameter `e`.
- `e.attempts = 5` modifies that copy.
- `throw;` rethrows the original exception object, which still has `attempts == 1`.
- Catching by non-const reference (`catch (UploadError& e)`) would make the change visible to the outer handler.
- **Key Concept:** A by-value handler works on a copy; `throw;` always rethrows the original object.
- Deep dive: Topic 8, Exceptions and noexcept

---

#### Q17
```cpp
// Q: Built with `g++ -std=c++20 a.cpp main.cpp`. What does it print?
// ---- ids.h ----
#pragma once
static int next_id() {           // internal linkage: each TU gets its own function
    static int counter = 0;      // ... and therefore its own counter
    return ++counter;
}

// ---- a.cpp ----
#include "ids.h"
int id_from_a() { return next_id(); }

// ---- main.cpp ----
#include <iostream>
#include "ids.h"
int id_from_a();
int main() {
    int x = next_id();
    int y = id_from_a();
    int z = next_id();
    std::cout << x << ' ' << y << ' ' << z << '\n';
}
```

**Answer:**
```
1 1 2
```

**Explanation:**
- `static` gives `next_id` internal linkage, so `main.cpp` and `a.cpp` each have a separate function with a separate function-local `counter`.
- `x` and `z` come from `main.cpp`'s counter (1, 2); `y` from `a.cpp`'s (1).
- Replace `static` with `inline`: one function, one counter (`nm`: `u next_id()::counter`), output `1 2 3`.
- **Key Concept:** `static` in a header duplicates code and state per TU; `inline` shares them.
- Deep dive: Topic 9, Linkage, ODR and inline

---

#### Q18
```cpp
// Q: Built with `g++ -std=c++20 -O0 a.cpp b.cpp main.cpp`, then with -O2. What is printed?
// ---- a.cpp ----
inline int version() { return 1; }
int version_from_a() { return version(); }

// ---- b.cpp ----
inline int version() { return 2; }
int version_from_b() { return version(); }

// ---- main.cpp ----
#include <iostream>
int version_from_a();
int version_from_b();
int main() { std::cout << version_from_a() << version_from_b() << '\n'; }
```

**Answer:**
```
ODR violation (ill-formed, no diagnostic required). Observed with GCC 11:
-O0: 11   (22 if b.cpp is listed before a.cpp)
-O2: 12
```

**Explanation:**
- Inline functions may be defined in several TUs only if all definitions are identical. These are not, and no tool complains: both objects export a weak `version()` and the linker keeps one.
- `-O0`: no inlining, so both TUs call the surviving copy; which one survives depends on link order.
- `-O2`: each TU inlines its own body, so each sees its own definition.
- `-flto -Wodr` in GCC 11 did not report it either.
- **Key Concept:** Differing inline definitions link silently; results depend on optimization and link order.
- Deep dive: Topic 9, Linkage, ODR and inline

---

#### Q19
```cpp
// Q: Find the bug. What happens when you run it? Which warning flag catches it?
#include <iostream>
#include <vector>

int main() {
    std::vector<int> v{1, 2, 3};
    for (std::size_t i = v.size() - 1; i >= 0; --i)   // print in reverse
        std::cout << v[i] << ' ';
    std::cout << '\n';
}
```

**Answer:**
```
Prints "3 2 1", then garbage values (e.g. "0 33 0 0 ..."), then crashes with SIGSEGV:
out-of-bounds reads, undefined behaviour.
(Terminal output. Redirected to a pipe or file, only whole 4 KiB buffer blocks reach it; the tail is lost.)
```

**Explanation:**
- `std::size_t` is unsigned, so `i >= 0` is always true. After `i == 0`, `--i` wraps to `SIZE_MAX` and `v[SIZE_MAX]` reads memory before the buffer (pointer arithmetic wraps), then walks backwards until it hits an unmapped page.
- `-Wextra` (via `-Wtype-limits`) warns: "comparison of unsigned expression in '>= 0' is always true".
- `-D_GLIBCXX_ASSERTIONS` turns the first bad access into "Assertion '__n < this->size()' failed." and `abort()`.
  - libstdc++ 11 prints that message to **stdout**, so in a terminal you see "3 2 1 " then the message; with stdout piped to a file or `grep`, both are lost in the buffer at the abort (exit code 134 is the only trace).
- **Key Concept:** Unsigned wrap is defined, but it turns a reverse loop into an infinite one; read `-Wextra` warnings.
- Deep dive: Topic 10, Undefined Behaviour and Debugging Tools

**Fixed Version:**
```cpp
#include <iostream>
#include <vector>

int main() {
    std::vector<int> v{1, 2, 3};
    for (std::size_t i = v.size(); i-- > 0;)          // test, then decrement
        std::cout << v[i] << ' ';
    std::cout << '\n';                                 // 3 2 1
}
```

---

#### Q20
```cpp
// Q: How many times does the loop run? Compare -O0 and -O2.
#include <iostream>

int main() {
    int count = 0;
    for (int i = 1; i > 0; i *= 2) ++count;   // stop when i "goes negative"
    std::cout << count << '\n';
}
```

**Answer:**
```
Undefined behaviour (signed overflow). GCC 11, x86-64: -O0 prints 31; -O2 never terminates.
```

**Explanation:**
- After 31 doublings `i` would be 2^31, which does not fit in `int`: signed overflow is UB.
- At `-O0` the hardware wraps to `INT_MIN`, `i > 0` fails and the loop prints 31.
- At `-O2` GCC reasons: `i` starts positive and is only doubled; without overflow it stays positive, so `i > 0` is always true. The loop becomes infinite. No warning is printed.
- `-fsanitize=undefined` reports "signed integer overflow: 1073741824 * 2 cannot be represented in type 'int'".
- **Key Concept:** Never use overflow as a loop exit; the optimizer assumes signed arithmetic does not overflow.
- Deep dive: Topic 10, Undefined Behaviour and Debugging Tools

**Fixed Version:**
```cpp
#include <iostream>

int main() {
    int count = 0;
    for (unsigned i = 1; i != 0; i *= 2) ++count;   // unsigned wraps to 0: defined
    std::cout << count << '\n';                      // 32
}
```

---

#### Q21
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
- Deep dive: Topic 11, Modern C++ Language Features (C++11 to C++23)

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

#### Q22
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
- Deep dive: Topic 11, Modern C++ Language Features (C++11 to C++23)

---

#### Q23
```cpp
// Q: The Idle state switches the machine to Running, then logs a message. What happens?
#include <iostream>
#include <memory>
#include <string>
#include <utility>

struct Machine;

struct State {
    virtual ~State() = default;
    virtual void press(Machine& m) = 0;
};

struct Machine {
    std::unique_ptr<State> state;
    void set(std::unique_ptr<State> s) { state = std::move(s); }
    void press() { state->press(*this); }
};

struct Running : State {
    void press(Machine&) override { std::cout << "already running\n"; }
};

struct Idle : State {
    std::string msg = "leaving the idle state, starting the motor";
    void press(Machine& m) override {
        m.set(std::make_unique<Running>());
        std::cout << msg << '\n';
    }
};

int main() {
    Machine m;
    m.set(std::make_unique<Idle>());
    m.press();
    m.press();
}
```

**Answer:**
```
Undefined behaviour (use-after-free).
With -fsanitize=address: "heap-use-after-free" reported inside Idle::press.
Without sanitizers it may print the message, print garbage, or crash;
one run (GCC 11, -O0) died with a segmentation fault.
```

**Explanation:**
- `m.set(...)` assigns to the `unique_ptr` that owns the current `Idle` object, so `Idle` is destroyed (its `msg` buffer freed) while `Idle::press` is still executing.
- `std::cout << msg` then reads a member of a destroyed object through `this`.
- The bug is invisible in review because nothing looks like `delete this`; the `unique_ptr` assignment is the delete.
- **Key Concept:** A state must not replace itself and then touch its own members; return the next state and let the context swap after the call.
- Deep dive: Topic 12, Design Patterns in Modern C++

**Fixed Version:**
```cpp
#include <iostream>
#include <memory>
#include <string>
#include <utility>

struct State {
    virtual ~State() = default;
    virtual std::unique_ptr<State> press() = 0;   // returns next state or nullptr
};

struct Running : State {
    std::unique_ptr<State> press() override {
        std::cout << "already running\n";
        return nullptr;
    }
};

struct Idle : State {
    std::string msg = "leaving the idle state, starting the motor";
    std::unique_ptr<State> press() override {
        std::cout << msg << '\n';                 // object still alive
        return std::make_unique<Running>();
    }
};

struct Machine {
    std::unique_ptr<State> state = std::make_unique<Idle>();
    void press() {
        if (auto next = state->press()) state = std::move(next);   // swap after return
    }
};

int main() {
    Machine m;
    m.press();   // leaving the idle state, starting the motor
    m.press();   // already running
}
```

---

#### Q24
```cpp
// Q: The builder is configured in two statements. What does this print?
#include <iostream>
#include <string>

struct Request {
    std::string url;
    int timeout_ms = 1000;
    int retries = 0;
};

class RequestBuilder {
    Request r_;
public:
    explicit RequestBuilder(std::string url) { r_.url = std::move(url); }
    RequestBuilder timeout(int ms) { r_.timeout_ms = ms; return *this; }
    RequestBuilder retries(int n)  { r_.retries = n; return *this; }
    Request build() const { return r_; }
};

int main() {
    Request a = RequestBuilder("/status").timeout(250).retries(3).build();
    std::cout << a.timeout_ms << ' ' << a.retries << '\n';

    RequestBuilder b("/health");
    b.timeout(250).retries(3);
    Request r = b.build();
    std::cout << r.timeout_ms << ' ' << r.retries << '\n';
}
```

**Answer:**
```
250 3
250 0
```

**Explanation:**
- Each setter returns the builder **by value**: `return *this;` makes a copy.
- One long chain ending in `build()` works by accident: every call operates on the previous copy, and `build()` is called on the last copy, which has all the settings.
- Two statements break it: `b.timeout(250)` modifies `b` and returns a copy; `.retries(3)` modifies that temporary copy, which is destroyed at the `;`. `b` never sees `retries = 3`.
- No warning from GCC or Clang with `-Wall -Wextra`. Marking the setters `[[nodiscard]]` would flag the discarded copy ("ignoring return value ... declared with attribute 'nodiscard'").
- Each by-value setter also copies the whole `Request` (strings included) on every call.
- **Key Concept:** Fluent setters return `Builder&` (`return *this;` by reference); by-value chaining silently loses every setting made after the first statement ends.
- Deep dive: Topic 12, Design Patterns in Modern C++

**Fixed Version:**
```cpp
#include <iostream>
#include <string>

struct Request {
    std::string url;
    int timeout_ms = 1000;
    int retries = 0;
};

class RequestBuilder {
    Request r_;
public:
    explicit RequestBuilder(std::string url) { r_.url = std::move(url); }
    RequestBuilder& timeout(int ms) { r_.timeout_ms = ms; return *this; }
    RequestBuilder& retries(int n) { r_.retries = n; return *this; }
    Request build() const { return r_; }
};

int main() {
    Request a = RequestBuilder("/status").timeout(250).retries(3).build();
    std::cout << a.timeout_ms << ' ' << a.retries << '\n';   // 250 3

    RequestBuilder b("/health");
    b.timeout(250).retries(3);
    Request r = b.build();
    std::cout << r.timeout_ms << ' ' << r.retries << '\n';   // 250 3
}
```

---

#### Q25
```cpp
// Q: resize() is written against Rectangle. What does it print for each shape?
#include <iostream>

class Rectangle {
protected:
    int w_ = 0, h_ = 0;
public:
    virtual ~Rectangle() = default;
    virtual void set_width(int w) { w_ = w; }
    virtual void set_height(int h) { h_ = h; }
    int area() const { return w_ * h_; }
};

class Square : public Rectangle {
public:
    void set_width(int w) override { w_ = h_ = w; }
    void set_height(int h) override { w_ = h_ = h; }
};

void resize(Rectangle& r) {
    r.set_width(5);
    r.set_height(4);
    std::cout << "area " << r.area() << (r.area() == 20 ? " ok" : " BROKEN") << '\n';
}

int main() {
    Rectangle r;
    Square s;
    resize(r);
    resize(s);
}
```

**Answer:**
```
area 20 ok
area 16 BROKEN
```

**Explanation:**
- `Rectangle`'s implied contract: `set_width` changes only the width, `set_height` changes only the height.
- `Square` keeps its own invariant (equal sides) by breaking that contract, so code written against `Rectangle&` gets a wrong result without any error.
- Everything compiles and every override has the right signature: LSP is about behaviour, which the compiler cannot check.
- **Key Concept:** A mutable `Square` is not substitutable for a mutable `Rectangle`; model them as siblings (both implement `Shape`) or as immutable values.
- Deep dive: Topic 13, SOLID and Class Design

---

#### Q26
```cpp
// Q: The logger is injected by const reference. What happens?
#include <iostream>
#include <string>

struct Logger {
    std::string prefix;
    void log(const std::string& m) const { std::cout << prefix << m << '\n'; }
};

class Service {
    const Logger& log_;
public:
    explicit Service(const Logger& l) : log_(l) {}
    void run() const { log_.log("running"); }
};

int main() {
    Service s(Logger{"[service with a long prefix] "});
    s.run();
}
```

**Answer:**
```
Undefined behaviour: log_ dangles.
With -fsanitize=address: "heap-use-after-free" (reading the destroyed string's buffer).
A plain build may print the right text, garbage, or crash;
one GCC 11 -O0 run printed garbage bytes.
```

**Explanation:**
- `Logger{...}` is a temporary. It binds to the constructor parameter `const Logger& l` and is destroyed at the end of the full expression (the declaration of `s`).
- Lifetime extension applies only when a reference is bound directly to a temporary in its own declaration; a reference member initialized from a parameter does not extend anything.
- `s.run()` then reads a destroyed object.
- **Key Concept:** A constructor that stores a reference must reject temporaries: take a non-const `Logger&`, add `Service(Logger&&) = delete;`, or own the dependency.
- Deep dive: Topic 13, SOLID and Class Design

**Fixed Version:**
```cpp
#include <iostream>
#include <string>

struct Logger {
    std::string prefix;
    void log(const std::string& m) const { std::cout << prefix << m << '\n'; }
};

class Service {
    const Logger& log_;
public:
    explicit Service(const Logger& l) : log_(l) {}
    Service(Logger&&) = delete;                  // temporaries rejected at compile time
    void run() const { log_.log("running"); }
};

int main() {
    Logger logger{"[service with a long prefix] "};   // outlives the service
    Service s(logger);
    s.run();                                     // [service with a long prefix] running
    // Service bad(Logger{"x"});                 // error: use of deleted function
}
```

---
