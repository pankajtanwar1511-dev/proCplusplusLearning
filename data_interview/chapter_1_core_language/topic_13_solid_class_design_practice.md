## TOPIC: SOLID and Class Design

### PRACTICE_TASKS: Output Prediction and Bug Hunting

#### Q1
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

---

#### Q2
```cpp
// Q: CountingList counts every item ever added. What does it print?
#include <iostream>
#include <vector>

class List {
    std::vector<int> items_;
public:
    virtual ~List() = default;
    virtual void add(int x) { items_.push_back(x); }
    virtual void add_all(const std::vector<int>& xs) { for (int x : xs) add(x); }
    std::size_t size() const { return items_.size(); }
};

class CountingList : public List {
    int added_ = 0;
public:
    void add(int x) override { ++added_; List::add(x); }
    void add_all(const std::vector<int>& xs) override {
        added_ += static_cast<int>(xs.size());
        List::add_all(xs);
    }
    int added() const { return added_; }
};

int main() {
    CountingList list;
    list.add(1);
    list.add_all({2, 3, 4});
    std::cout << list.size() << ' ' << list.added() << '\n';
}
```

**Answer:**
```
4 7
```

**Explanation:**
- `list.add(1)`: one item, `added_ == 1`.
- `list.add_all({2, 3, 4})`: the override adds 3, then calls `List::add_all`, which calls `add(x)` for each item. `add` is virtual, so each call dispatches back to `CountingList::add`, which counts again: `1 + 3 + 3 == 7`.
- The derived class silently depends on an **implementation detail** of the base: that `add_all` is written in terms of `add`. If the base author later inlines the loop (`items_.insert(...)`), the count becomes correct; change the base again and it breaks again. This is the fragile base class problem.
- No compiler or sanitizer can flag it: every line is valid.
- **Key Concept:** Inheriting implementation couples you to the base's internal call graph; wrap with composition (or have the base call only non-virtual helpers internally and document which virtuals it calls).

**Fixed Version:**
```cpp
#include <iostream>
#include <vector>

class List {
    std::vector<int> items_;
public:
    virtual ~List() = default;
    virtual void add(int x) { items_.push_back(x); }
    virtual void add_all(const std::vector<int>& xs) { for (int x : xs) add(x); }
    std::size_t size() const { return items_.size(); }
};

class CountingList {                       // composition: wraps, does not inherit
    List list_;
    int added_ = 0;
public:
    void add(int x) { ++added_; list_.add(x); }
    void add_all(const std::vector<int>& xs) {
        added_ += static_cast<int>(xs.size());
        list_.add_all(xs);                 // List::add_all calls List::add only
    }
    std::size_t size() const { return list_.size(); }
    int added() const { return added_; }
};

int main() {
    CountingList list;
    list.add(1);
    list.add_all({2, 3, 4});
    std::cout << list.size() << ' ' << list.added() << '\n';   // 4 4
}
```

---

#### Q3
```cpp
// Q: The test advances the fake clock by 60 s. What does it print?
#include <iostream>

struct FakeClock {                         // test double
    int now = 0;
    int seconds() const { return now; }
};

template <class Clock>
class Session {                            // clock injected as a template parameter
    Clock clock_;
    int start_;
public:
    explicit Session(Clock c) : clock_(c), start_(clock_.seconds()) {}
    bool expired() const { return clock_.seconds() - start_ >= 30; }
};

int main() {
    FakeClock clock;
    Session<FakeClock> s(clock);
    std::cout << std::boolalpha << s.expired() << ' ';
    clock.now = 60;                        // advance time in the test
    std::cout << s.expired() << '\n';
}
```

**Answer:**
```
false false
```

**Explanation:**
- Template injection holds the dependency **by value**: `Clock clock_;` is a copy of the test's `clock` made in the constructor.
- `clock.now = 60;` advances the test's object; the session keeps reading its own copy, still at 0, so the session never expires and the test of "expires after 30 s" fails (or, worse, a test of "still valid" passes for the wrong reason).
- The same trap exists with `std::function` injection when the lambda captures the fake by value (`[clock]`), and with any by-value member.
- Fixes: instantiate with a reference type (`Session<FakeClock&>`), store a pointer or `std::reference_wrapper`, or let the fake share state through a pointer it holds.
- **Key Concept:** A dependency injected by value is a snapshot; a test double that the test must control later has to be injected by reference.

**Fixed Version:**
```cpp
#include <iostream>

struct FakeClock {
    int now = 0;
    int seconds() const { return now; }
};

template <class Clock>
class Session {
    Clock clock_;
    int start_;
public:
    explicit Session(Clock c) : clock_(c), start_(clock_.seconds()) {}
    bool expired() const { return clock_.seconds() - start_ >= 30; }
};

int main() {
    FakeClock clock;
    Session<FakeClock&> s(clock);          // Clock = FakeClock&: a reference member
    std::cout << std::boolalpha << s.expired() << ' ';
    clock.now = 60;
    std::cout << s.expired() << '\n';      // false true
}
```

---

#### Q4
```cpp
// Q: Car should depend on the Engine abstraction. Does this compile?
#include <iostream>

struct Engine {
    virtual ~Engine() = default;
    virtual void start() = 0;
};

struct Electric : Engine {
    void start() override { std::cout << "silent start\n"; }
};

class Car {
    Engine engine_;
public:
    explicit Car(const Engine& e) : engine_(e) {}
    void start() { engine_.start(); }
};

int main() {
    Electric e;
    Car c(e);
    c.start();
}
```

**Answer:**
```
Does not compile.
error: cannot declare field 'Car::engine_' to be of abstract type 'Engine'
```

**Explanation:**
- A by-value member must be a complete, concrete object; an abstract class cannot be instantiated.
- If `Engine` were concrete, it would compile and be wrong: `engine_(e)` would copy only the `Engine` part of the `Electric` (slicing), and `start()` would never reach `Electric::start`.
- Depending on an abstraction needs indirection.
- **Key Concept:** DIP in C++ means holding the abstraction by `unique_ptr`, reference or template parameter, never by value.

**Fixed Version:**
```cpp
#include <iostream>
#include <memory>
#include <utility>

struct Engine {
    virtual ~Engine() = default;
    virtual void start() = 0;
};

struct Electric : Engine {
    void start() override { std::cout << "silent start\n"; }
};

class Car {
    std::unique_ptr<Engine> engine_;             // owns the abstraction
public:
    explicit Car(std::unique_ptr<Engine> e) : engine_(std::move(e)) {}
    void start() { engine_->start(); }
};

int main() {
    Car c(std::make_unique<Electric>());
    c.start();                                   // silent start
}
```

---

#### Q5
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

#### Q6
```cpp
// Q: peek() is const and the object is const. Does it compile? Output?
#include <iostream>
#include <memory>

class Counter {
    struct Impl { int n = 0; };
    std::unique_ptr<Impl> p_ = std::make_unique<Impl>();
public:
    int peek() const { return ++p_->n; }
};

int main() {
    const Counter c;
    std::cout << c.peek() << c.peek() << c.peek() << '\n';
}
```

**Answer:**
```
123
```

**Explanation:**
- In a `const` member function `p_` is a `const std::unique_ptr<Impl>`: the pointer cannot be reseated, but `operator->` returns `Impl*`, a pointer to non-const. Constness is shallow.
- So a "read-only" function on a `const` object mutates state, and the compiler accepts it.
- The three calls are evaluated left to right because C++17 sequences the operands of `<<`.
- Concurrent calls to `peek()` on a shared `const Counter` would be a data race, although `const` usually signals "safe to call concurrently".
- **Key Concept:** Constness does not propagate through pointers; route access through `const Impl& impl() const` or use `std::experimental::propagate_const`.

**Fixed Version:**
```cpp
#include <experimental/propagate_const>
#include <iostream>
#include <memory>

class Counter {
    struct Impl { int n = 0; };
    using Ptr = std::experimental::propagate_const<std::unique_ptr<Impl>>;
    Ptr p_ = std::make_unique<Impl>();
public:
    int peek() const { return p_->n; }           // p_-> is const Impl* here
    // int bump() const { return ++p_->n; }      // error: ... in read-only object
    int bump() { return ++p_->n; }
};

int main() {
    Counter c;
    c.bump();
    const Counter& view = c;
    std::cout << view.peek() << view.peek() << '\n';   // 11
}
```

---

#### Q7
```cpp
// Q: Stack reuses std::vector by public inheritance. What does it print?
#include <iostream>
#include <vector>

class Stack : public std::vector<int> {
public:
    void push(int v) { push_back(v); }
    int pop() {
        int v = back();
        pop_back();
        return v;
    }
};

void normalize(std::vector<int>& v) {     // generic helper from another module
    v.insert(v.begin(), 99);              // "add a sentinel"
}

int main() {
    Stack s;
    s.push(1);
    s.push(2);
    normalize(s);
    s.push(3);
    while (!s.empty()) std::cout << s.pop() << ' ';
    std::cout << '\n';
}
```

**Answer:**
```
3 2 1 99 
```

**Explanation:**
- `Stack` IS-A `std::vector<int>`, so it converts implicitly to `std::vector<int>&`, and any vector operation can be applied to it.
- `normalize` inserts at the bottom of the stack: the "only the top is touched" invariant is broken by code that never heard of `Stack`.
- In addition, `std::vector`'s destructor is not virtual: deleting a `Stack` through `std::vector<int>*` is UB.
- **Key Concept:** Use public inheritance for substitutability, composition for reuse: `class Stack { std::vector<int> data_; ... };`.

---

#### Q8
```cpp
// Q: Every device implements the full interface. What does backup_all print?
#include <iostream>
#include <stdexcept>
#include <string>
#include <vector>

struct Device {
    virtual ~Device() = default;
    virtual void print(const std::string& s) = 0;
    virtual std::string scan() = 0;
};

struct Office : Device {
    void print(const std::string& s) override { std::cout << "print " << s << '\n'; }
    std::string scan() override { return "page"; }
};

struct BasicPrinter : Device {
    void print(const std::string& s) override { std::cout << "print " << s << '\n'; }
    std::string scan() override { throw std::logic_error("scan not supported"); }
};

void backup_all(const std::vector<Device*>& ds) {
    for (Device* d : ds) std::cout << "scanned " << d->scan() << '\n';
}

int main() {
    Office o;
    BasicPrinter p;
    try {
        backup_all({&o, &p, &o});
    } catch (const std::exception& e) {
        std::cout << "error: " << e.what() << '\n';
    }
}
```

**Answer:**
```
scanned page
scanned error: scan not supported
```

**Explanation:**
- The fat `Device` interface forces `BasicPrinter` to implement `scan`, which it can only fake by throwing.
- `backup_all` relied on the interface's promise; the third device is never scanned because the loop is aborted by the exception.
- The second line starts with a stray `scanned `: since C++17 the operands of `<<` are evaluated left to right, so the text is already written when `scan()` throws. A half-written log line is a typical symptom of this bug.
- One design flaw shows up as two principles: ISP (interface too wide) causes an LSP violation (override strengthens the precondition to "must not be a basic printer").
- **Key Concept:** Split interfaces by client need (`Printer`, `Scanner`), so a basic printer never claims an ability it lacks and `backup_all` accepts only `Scanner&`.

---

#### Q9
```cpp
// Q: Two "unit tests" run in this order. What do they print?
#include <iostream>

class Settings {
public:
    static Settings& instance() {
        static Settings s;
        return s;
    }
    double tax = 0.10;
private:
    Settings() = default;
};

double price_with_tax(double p) { return p * (1 + Settings::instance().tax); }

void test_high_tax() {
    Settings::instance().tax = 0.25;
    std::cout << "high tax: " << price_with_tax(100) << '\n';
}

void test_default_tax() {
    std::cout << "default tax: " << price_with_tax(100) << " (expected 110)\n";
}

int main() {
    test_high_tax();
    test_default_tax();
}
```

**Answer:**
```
high tax: 125
default tax: 125 (expected 110)
```

**Explanation:**
- `price_with_tax` has a hidden dependency: nothing in its signature says it reads global settings.
- The first test changes global state; the second inherits it. Run in the other order, both pass: an order-dependent test suite.
- A test framework running tests in one process (the common case) shows exactly this kind of flaky failure.
- **Key Concept:** Inject the dependency (`double price_with_tax(double p, const Settings& s)` or a constructor parameter); each test then builds its own settings.

**Fixed Version:**
```cpp
#include <iostream>

struct Settings {
    double tax = 0.10;
};

double price_with_tax(double p, const Settings& s) { return p * (1 + s.tax); }

void test_high_tax() {
    Settings s;
    s.tax = 0.25;
    std::cout << "high tax: " << price_with_tax(100, s) << '\n';      // 125
}

void test_default_tax() {
    Settings s;
    std::cout << "default tax: " << price_with_tax(100, s) << '\n';   // 110
}

int main() {
    test_high_tax();
    test_default_tax();
}
```

---

#### Q10
```cpp
// Q: Car reuses Engine through private inheritance. Does this compile?
#include <iostream>

class Engine {
public:
    void start() { std::cout << "engine start\n"; }
};

class Car : private Engine {
public:
    void drive() {
        start();
        std::cout << "driving\n";
    }
};

void service(Engine& e) { e.start(); }

int main() {
    Car c;
    c.drive();
    service(c);
}
```

**Answer:**
```
Does not compile.
error: 'Engine' is an inaccessible base of 'Car'
```

**Explanation:**
- Private inheritance means "implemented in terms of", not IS-A: inside `Car` the base is usable (`start()` compiles), but outside it the conversion `Car&` to `Engine&` is inaccessible.
- That is the intended effect: `Car` reuses `Engine` without becoming substitutable for it (no LSP promise made).
- Removing `service(c);` makes the program print `engine start` then `driving`.
- **Key Concept:** Private inheritance and composition both express reuse; prefer composition (`Engine engine_;`) unless you need to override the base's virtual functions or reach its protected members.

---

#### Q11
```cpp
// Q: load() is written against List. What does it print?
#include <cstddef>
#include <iostream>
#include <vector>

class List {
public:
    virtual ~List() = default;
    virtual void add(int v) { items_.push_back(v); }   // contract: size() grows by 1
    std::size_t size() const { return items_.size(); }
protected:
    std::vector<int> items_;
};

class BoundedList : public List {
public:
    void add(int v) override {
        if (items_.size() < 2) List::add(v);           // silently drops when full
    }
};

void load(List& l) {
    for (int i = 0; i < 3; ++i) l.add(i);
    std::cout << "loaded " << l.size() << " of 3\n";
}

int main() {
    List a;
    BoundedList b;
    load(a);
    load(b);
}
```

**Answer:**
```
loaded 3 of 3
loaded 2 of 3
```

**Explanation:**
- `List::add` promises a postcondition: after the call the element is stored and `size()` grew by one.
- `BoundedList::add` weakens the postcondition (it may store nothing) without telling the caller; `load` silently loses data.
- Throwing when full would also break callers that do not expect it (a stronger precondition). The honest designs: a separate `BoundedList` type not derived from `List`, or an interface whose `add` returns `bool` (or a status) for every implementation.
- **Key Concept:** LSP: overrides may not weaken postconditions or strengthen preconditions, even if the signature matches.

---
