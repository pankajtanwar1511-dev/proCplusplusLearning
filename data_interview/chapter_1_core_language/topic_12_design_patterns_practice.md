## TOPIC: Design Patterns in Modern C++

### PRACTICE_TASKS: Output Prediction and Bug Hunting

#### Q1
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

#### Q2
```cpp
// Q: Does this decorator stack compile? If yes, what does it print?
#include <cctype>
#include <iostream>
#include <memory>
#include <string>
#include <utility>

struct Sink {
    virtual ~Sink() = default;
    virtual void write(const std::string& s) = 0;
};

struct Console : Sink {
    void write(const std::string& s) override { std::cout << s << '\n'; }
};

struct Stamped : Sink {
    std::unique_ptr<Sink> inner;
    explicit Stamped(std::unique_ptr<Sink> i) : inner(std::move(i)) {}
    void write(const std::string& s) override { inner->write("[t] " + s); }
};

struct Upper : Sink {
    std::unique_ptr<Sink> inner;
    explicit Upper(std::unique_ptr<Sink> i) : inner(std::move(i)) {}
    void write(const std::string& s) override {
        std::string u = s;
        for (char& c : u)
            c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
        inner->write(u);
    }
};

int main() {
    auto sink = std::make_unique<Stamped>(std::make_unique<Console>());
    sink = std::make_unique<Upper>(std::move(sink));
    sink->write("hello");
}
```

**Answer:**
```
Does not compile.
error: no match for 'operator='
(operand types are 'std::unique_ptr<Stamped>' and 'std::unique_ptr<Upper>')
```

**Explanation:**
- `auto sink = std::make_unique<Stamped>(...)` deduces `std::unique_ptr<Stamped>`, not `std::unique_ptr<Sink>`.
- `Upper` and `Stamped` are siblings: there is no conversion from `unique_ptr<Upper>` to `unique_ptr<Stamped>`.
- Writing `auto sink = ...` a second time instead would be a redeclaration error ("conflicting declaration").
- **Key Concept:** Hold a decorator stack in a pointer to the interface, so each new layer can replace the variable's value.

**Fixed Version:**
```cpp
#include <cctype>
#include <iostream>
#include <memory>
#include <string>
#include <utility>

struct Sink {
    virtual ~Sink() = default;
    virtual void write(const std::string& s) = 0;
};

struct Console : Sink {
    void write(const std::string& s) override { std::cout << s << '\n'; }
};

struct Stamped : Sink {
    std::unique_ptr<Sink> inner;
    explicit Stamped(std::unique_ptr<Sink> i) : inner(std::move(i)) {}
    void write(const std::string& s) override { inner->write("[t] " + s); }
};

struct Upper : Sink {
    std::unique_ptr<Sink> inner;
    explicit Upper(std::unique_ptr<Sink> i) : inner(std::move(i)) {}
    void write(const std::string& s) override {
        std::string u = s;
        for (char& c : u)
            c = static_cast<char>(std::toupper(static_cast<unsigned char>(c)));
        inner->write(u);
    }
};

int main() {
    std::unique_ptr<Sink> sink = std::make_unique<Stamped>(std::make_unique<Console>());
    sink = std::make_unique<Upper>(std::move(sink));
    sink->write("hello");   // [t] HELLO
}
```
- `Upper` is outermost, so the text is upper-cased before `Stamped` adds its prefix: `[t] HELLO`.

---

#### Q3
```cpp
// Q: The recruiter adds a second observer during the first notification. Output?
#include <iostream>
#include <vector>

struct Subject;

struct Observer {
    virtual ~Observer() = default;
    virtual void update(Subject& s) = 0;
};

struct Subject {
    std::vector<Observer*> obs;
    void notify() {
        for (Observer* o : obs) o->update(*this);
    }
};

struct Printer : Observer {
    char name;
    explicit Printer(char n) : name(n) {}
    void update(Subject&) override { std::cout << "printer " << name << '\n'; }
};

struct Recruiter : Observer {
    Observer* recruit;
    bool done = false;
    explicit Recruiter(Observer* r) : recruit(r) {}
    void update(Subject& s) override {
        std::cout << "recruiter\n";
        if (!done) {
            done = true;
            s.obs.push_back(recruit);
        }
    }
};

int main() {
    Subject s;
    Printer a('A'), b('B');
    Recruiter r(&b);
    s.obs = {&r, &a};                // size 2, capacity 2
    s.notify();
    std::cout << "observers: " << s.obs.size() << '\n';
}
```

**Answer:**
```
Undefined behaviour. With -fsanitize=address: "heap-use-after-free" in Subject::notify.
A plain build may skip printer A, call through a garbage pointer, or crash.
```

**Explanation:**
- The vector is full (size 2, capacity 2). `push_back` inside the first callback reallocates and frees the old buffer.
- The range-for keeps its old iterators (`begin` and `end` were evaluated once), so the next `*it` reads the freed buffer to find printer A.
- With spare capacity there would be no crash, and whether printer B is called in this round would depend on capacity: no rule at all.
- If the recruiter were the last element, the loop would end on a pointer comparison without reading freed memory, and even ASan would stay silent: still UB, just undetected.
- **Key Concept:** Callbacks can re-enter the subject; iterate over a snapshot copy, or queue modifications until the notification ends.

**Fixed Version:**
```cpp
#include <iostream>
#include <vector>

struct Subject;

struct Observer {
    virtual ~Observer() = default;
    virtual void update(Subject& s) = 0;
};

struct Subject {
    std::vector<Observer*> obs;
    void notify() {
        const auto snapshot = obs;               // iterate a copy
        for (Observer* o : snapshot) o->update(*this);
    }
};

struct Printer : Observer {
    char name;
    explicit Printer(char n) : name(n) {}
    void update(Subject&) override { std::cout << "printer " << name << '\n'; }
};

struct Recruiter : Observer {
    Observer* recruit;
    bool done = false;
    explicit Recruiter(Observer* r) : recruit(r) {}
    void update(Subject& s) override {
        std::cout << "recruiter\n";
        if (!done) {
            done = true;
            s.obs.push_back(recruit);
        }
    }
};

int main() {
    Subject s;
    Printer a('A'), b('B');
    Recruiter r(&b);
    s.obs = {&r, &a};
    s.notify();                                  // recruiter, printer A
    s.notify();                                  // recruiter, printer A, printer B
    std::cout << "observers: " << s.obs.size() << '\n';   // observers: 3
}
```

---

#### Q4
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

#### Q5
```cpp
// Q: What does this print?
#include <iostream>

class Config {
public:
    static Config& instance() {
        static Config c;
        return c;
    }
    int level = 1;
private:
    Config() = default;
};

int main() {
    auto cfg = Config::instance();
    cfg.level = 5;
    std::cout << Config::instance().level << '\n';

    auto& ref = Config::instance();
    ref.level = 7;
    std::cout << Config::instance().level << ' ' << cfg.level << '\n';
}
```

**Answer:**
```
1
7 5
```

**Explanation:**
- `auto` drops the reference: `auto cfg = Config::instance();` declares a `Config` and copy-constructs it from the singleton.
- The private default constructor does not stop this: the implicitly declared copy constructor is public.
- Writes to `cfg` change the copy; only `auto&` refers to the real instance.
- **Key Concept:** A singleton must delete its copy (and move) operations; then the `auto` line fails to compile instead of silently copying.

**Fixed Version:**
```cpp
#include <iostream>

class Config {
public:
    static Config& instance() {
        static Config c;
        return c;
    }
    Config(const Config&) = delete;
    Config& operator=(const Config&) = delete;
    int level = 1;
private:
    Config() = default;
};

int main() {
    // auto cfg = Config::instance();   // error: use of deleted function
    auto& cfg = Config::instance();
    cfg.level = 5;
    std::cout << Config::instance().level << '\n';   // 5
}
```

---

#### Q6
```cpp
// Q: Does this compile? The goal is to switch the cache's policy at run time.
#include <iostream>

template <class Policy>
class Picker {
    Policy p_;
public:
    int pick(int a, int b) const { return p_(a, b); }
};

struct Smaller { int operator()(int a, int b) const { return a < b ? a : b; } };
struct Larger  { int operator()(int a, int b) const { return a < b ? b : a; } };

int main() {
    Picker<Smaller> picker;
    std::cout << picker.pick(3, 4) << '\n';
    Picker<Larger> other;
    picker = other;                      // switch strategy
    std::cout << picker.pick(3, 4) << '\n';
}
```

**Answer:**
```
Does not compile.
error: no match for 'operator=' (operand types are 'Picker<Smaller>' and 'Picker<Larger>')
```

**Explanation:**
- A compile-time strategy is part of the type: `Picker<Smaller>` and `Picker<Larger>` are unrelated classes.
- That is the price of zero-overhead strategies: no run-time switching and no common container.
- Run-time switching needs a virtual interface, `std::function<int(int, int)>`, or a `std::variant<Smaller, Larger>`.
- **Key Concept:** Choose a template strategy only when the choice is fixed at compile time.

**Fixed Version:**
```cpp
#include <functional>
#include <iostream>
#include <utility>

class Picker {
    std::function<int(int, int)> p_;
public:
    explicit Picker(std::function<int(int, int)> p) : p_(std::move(p)) {}
    void set(std::function<int(int, int)> p) { p_ = std::move(p); }
    int pick(int a, int b) const { return p_(a, b); }
};

struct Smaller { int operator()(int a, int b) const { return a < b ? a : b; } };
struct Larger  { int operator()(int a, int b) const { return a < b ? b : a; } };

int main() {
    Picker picker(Smaller{});
    std::cout << picker.pick(3, 4) << '\n';   // 3
    picker.set(Larger{});
    std::cout << picker.pick(3, 4) << '\n';   // 4
}
```

---

#### Q7
```cpp
// Q: Does this compile? If yes, what does it print?
#include <iostream>

class Task {
public:
    void run() {
        std::cout << "prepare\n";
        work();
        std::cout << "cleanup\n";
    }
    virtual ~Task() = default;
private:
    virtual void work() { std::cout << "base work\n"; }
};

class Upload : public Task {
public:
    void run() { std::cout << "upload run\n"; }
private:
    void work() override { std::cout << "upload work\n"; }
};

int main() {
    Upload u;
    Task& t = u;
    t.run();
    u.run();
}
```

**Answer:**
```
prepare
upload work
cleanup
upload run
```

**Explanation:**
- It compiles: a derived class may override a private virtual function. Access control decides who may call `work()`, not who may override it.
- `t.run()` calls the non-virtual `Task::run` (static type `Task&`), which makes a virtual call to `work()`, dispatching to `Upload::work`.
- `Upload::run` does not override anything (`Task::run` is not virtual); it only hides the base name. `u.run()` calls it directly and skips the skeleton.
- **Key Concept:** NVI: public non-virtual skeleton, private virtual steps; derived classes should not redeclare the skeleton.

---

#### Q8
```cpp
// Q: Two paint commands run, then the last one is undone. Expected "red". Output?
#include <iostream>
#include <memory>
#include <string>
#include <utility>

struct Canvas { std::string color = "white"; };

struct Command {
    virtual ~Command() = default;
    virtual void execute() = 0;
    virtual void undo() = 0;
};

class Paint : public Command {
    Canvas& c_;
    std::string new_, old_;
public:
    Paint(Canvas& c, std::string col) : c_(c), new_(std::move(col)), old_(c.color) {}
    void execute() override { c_.color = new_; }
    void undo() override { c_.color = old_; }
};

int main() {
    Canvas cv;
    auto a = std::make_unique<Paint>(cv, "red");
    auto b = std::make_unique<Paint>(cv, "blue");
    a->execute();
    b->execute();
    b->undo();
    std::cout << cv.color << '\n';
}
```

**Answer:**
```
white
```

**Explanation:**
- `old_` is recorded in the constructor. Both commands were created while the canvas was still white, so both remember "white".
- `b->undo()` restores the value from creation time, skipping the effect of `a`.
- Commands are often created long before they run (queued, scheduled, batched), so this bug appears as soon as a queue is introduced.
- **Key Concept:** Capture undo information inside `execute()`, right before modifying the receiver.

**Fixed Version:**
```cpp
#include <iostream>
#include <memory>
#include <string>
#include <utility>

struct Canvas { std::string color = "white"; };

struct Command {
    virtual ~Command() = default;
    virtual void execute() = 0;
    virtual void undo() = 0;
};

class Paint : public Command {
    Canvas& c_;
    std::string new_, old_;
public:
    Paint(Canvas& c, std::string col) : c_(c), new_(std::move(col)) {}
    void execute() override { old_ = c_.color; c_.color = new_; }   // capture here
    void undo() override { c_.color = old_; }
};

int main() {
    Canvas cv;
    auto a = std::make_unique<Paint>(cv, "red");
    auto b = std::make_unique<Paint>(cv, "blue");
    a->execute();
    b->execute();
    b->undo();
    std::cout << cv.color << '\n';   // red
}
```

---

#### Q9
```cpp
// Q: The visitor has an overload for every shape. What does this print?
#include <iostream>
#include <memory>
#include <vector>

struct Shape;
struct Circle;
struct Square;

struct Visitor {
    void visit(const Shape&)  { std::cout << "generic shape\n"; }
    void visit(const Circle&) { std::cout << "circle\n"; }
    void visit(const Square&) { std::cout << "square\n"; }
};

struct Shape {
    virtual ~Shape() = default;
    virtual void accept(Visitor& v) const { v.visit(*this); }
};

struct Circle : Shape {
    void accept(Visitor& v) const override { v.visit(*this); }
};

struct Square : Shape {};

int main() {
    std::vector<std::unique_ptr<Shape>> shapes;
    shapes.push_back(std::make_unique<Circle>());
    shapes.push_back(std::make_unique<Square>());
    Visitor v;
    for (const auto& s : shapes) s->accept(v);
}
```

**Answer:**
```
circle
generic shape
```

**Explanation:**
- Overload resolution for `v.visit(*this)` uses the static type of `*this` at the place where the call is written.
- `Circle::accept` is compiled with `*this` of type `const Circle&`, so it picks `visit(const Circle&)`.
- `Square` does not override `accept`; it inherits `Shape::accept`, where `*this` is `const Shape&`, so the generic overload is chosen. No warning.
- **Key Concept:** In a classic Visitor every concrete class must implement `accept` itself; making `Shape::accept` pure virtual turns the omission into a compile error (or use `std::variant` + `std::visit`, which checks exhaustiveness).

---

#### Q10
```cpp
// Q: The image is a lazy-loading proxy. How many times is it loaded?
#include <iostream>
#include <optional>
#include <string>
#include <utility>

class LazyImage {
    std::string path_;
    mutable std::optional<std::string> pixels_;
public:
    explicit LazyImage(std::string p) : path_(std::move(p)) {}
    const std::string& pixels() const {
        if (!pixels_) {
            std::cout << "loading " << path_ << '\n';
            pixels_ = "<" + path_ + ">";
        }
        return *pixels_;
    }
};

void show(LazyImage img) { std::cout << img.pixels() << '\n'; }

int main() {
    LazyImage img("cat.png");
    show(img);
    show(img);
    std::cout << img.pixels() << '\n';
}
```

**Answer:**
```
loading cat.png
<cat.png>
loading cat.png
<cat.png>
loading cat.png
<cat.png>
```

**Explanation:**
- `show` takes the proxy by value. Each call copies `img` while its cache is still empty, and the copy loads, caches and is destroyed.
- The original `img` is never filled, so the final call loads a third time.
- A proxy's cache is state; copying the proxy copies the empty state, not a shared handle.
- **Key Concept:** Pass proxies by reference, or make the cache shared (`std::shared_ptr` to the loaded object) if copies must share it.

---

#### Q11
```cpp
// Q: Logging wraps a cache, which wraps the real service. Output of two calls?
#include <iostream>
#include <memory>
#include <optional>
#include <utility>

struct Service {
    virtual ~Service() = default;
    virtual int get() = 0;
};

struct Core : Service {
    int get() override { std::cout << "core computes\n"; return 42; }
};

struct Wrap : Service {
    std::unique_ptr<Service> inner;
    explicit Wrap(std::unique_ptr<Service> s) : inner(std::move(s)) {}
};

struct Cached : Wrap {
    using Wrap::Wrap;
    std::optional<int> v;
    int get() override {
        if (v) { std::cout << "cache hit\n"; return *v; }
        return *(v = inner->get());
    }
};

struct Logged : Wrap {
    using Wrap::Wrap;
    int get() override {
        std::cout << "log in\n";
        int r = inner->get();
        std::cout << "log out " << r << '\n';
        return r;
    }
};

int main() {
    std::unique_ptr<Service> s = std::make_unique<Core>();
    s = std::make_unique<Cached>(std::move(s));
    s = std::make_unique<Logged>(std::move(s));
    s->get();
    s->get();
}
```

**Answer:**
```
log in
core computes
log out 42
log in
cache hit
log out 42
```

**Explanation:**
- The last decorator applied is the outermost: call order is `Logged -> Cached -> Core`.
- The first call misses the cache and reaches `Core`; the second returns from `Cached` without calling inward.
- Swapping the two wrapping lines puts the logger inside the cache: the second call would print only `cache hit`, so cached calls would be invisible in the log.
- **Key Concept:** Decorator order is semantics, not style; decide which layers must see every call.

---

#### Q12
```cpp
// Q: The subject stores shared_ptr observers. The caller resets its handle. Output?
#include <iostream>
#include <memory>
#include <vector>

struct Watcher {
    int id;
    explicit Watcher(int i) : id(i) {}
    ~Watcher() { std::cout << "~Watcher " << id << '\n'; }
    void on(int v) { std::cout << "watcher " << id << " got " << v << '\n'; }
};

struct Feed {
    std::vector<std::shared_ptr<Watcher>> subs;
    void push(int v) {
        for (auto& s : subs) s->on(v);
    }
};

int main() {
    Feed feed;
    auto w = std::make_shared<Watcher>(1);
    feed.subs.push_back(w);
    feed.push(10);
    w.reset();
    std::cout << "after reset\n";
    feed.push(20);
    std::cout << "end of main\n";
}
```

**Answer:**
```
watcher 1 got 10
after reset
watcher 1 got 20
end of main
~Watcher 1
```

**Explanation:**
- `feed.subs` holds a second owning reference, so `w.reset()` only drops the use count from 2 to 1; the watcher stays alive.
- The watcher keeps receiving events it no longer wants and is destroyed only when the feed is destroyed at the end of `main`.
- If `Watcher` held a `shared_ptr<Feed>`, the two would form a cycle and neither would ever be destroyed (Memory and Ownership, topic 09).
- `weak_ptr` mechanics (`lock()`, `expired()`, control block lifetime) are covered in Memory and Ownership, topic 09; this puzzle is about who owns what in the pattern.
- **Key Concept:** Subjects should not own observers: store `std::weak_ptr` and skip expired entries.

**Fixed Version:**
```cpp
#include <iostream>
#include <memory>
#include <vector>

struct Watcher {
    int id;
    explicit Watcher(int i) : id(i) {}
    ~Watcher() { std::cout << "~Watcher " << id << '\n'; }
    void on(int v) { std::cout << "watcher " << id << " got " << v << '\n'; }
};

struct Feed {
    std::vector<std::weak_ptr<Watcher>> subs;
    void push(int v) {
        for (auto& w : subs)
            if (auto s = w.lock()) s->on(v);      // expired: skipped
    }
};

int main() {
    Feed feed;
    auto w = std::make_shared<Watcher>(1);
    feed.subs.push_back(w);
    feed.push(10);           // watcher 1 got 10
    w.reset();               // ~Watcher 1
    std::cout << "after reset\n";
    feed.push(20);           // nothing
    std::cout << "end of main\n";
}
```

---
