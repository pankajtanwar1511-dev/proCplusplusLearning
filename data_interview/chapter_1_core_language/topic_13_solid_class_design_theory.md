## TOPIC: SOLID and Class Design

### THEORY_SECTION: Core Concepts

#### 1. Mental model
- SOLID is five rules for **managing dependencies and change**, not for producing more classes:

| Letter | Principle | One-line meaning |
|---|---|---|
| S | Single Responsibility | A class has one reason to change |
| O | Open/Closed | Add behaviour by adding code, not by editing working code |
| L | Liskov Substitution | A derived object must honour the base class contract |
| I | Interface Segregation | Clients depend only on the operations they use |
| D | Dependency Inversion | High-level policy and low-level details both depend on abstractions |

- The principles form a chain: SRP gives focused units, OCP lets you extend them, LSP makes the extensions safe to substitute, ISP keeps the abstractions small, DIP points dependencies at those abstractions.
- In C++ each principle also has a **cost side**: virtual calls, heap objects, compile time, more files, harder navigation. A good interview answer names both sides.
- C++ gives several abstraction mechanisms, each usable for O, I and D:
  - virtual interfaces (run time, open set of types),
  - templates and concepts (compile time, zero overhead, constraints checked at instantiation),
  - `std::function` and lambdas (one operation, any callable),
  - `std::variant` (closed set of types, open set of operations).

#### 2. Single Responsibility Principle (SRP)
- "One reason to change" means one **source** of change: one stakeholder, one policy, one external format or protocol.
- Symptom: a class whose edits come from unrelated requests (`Report` changes when the layout changes, when the database changes and when the e-mail provider changes).
- Fix: split by reason to change: `ReportBuilder` (content), `HtmlFormatter` (layout), `ReportStore` (persistence). A thin coordinator wires them.
- Not the same as "one function per class". Over-splitting creates classes that always change together, which is just as costly (shotgun surgery).
- C++ specific benefits of a focused class:
  - fewer headers included, shorter rebuilds when one part changes,
  - smaller invariants, so it is easier to make it exception-safe and to make it thread-safe with one mutex.
- C++ caveat: splitting a shared structure into several classes with their own mutexes can create invariants that span two locks (lock ordering, torn updates). Split along data that is really independent (Concurrency, topic 03).

#### 3. Open/Closed Principle (OCP)
- Open for extension, closed for modification: a new kind of thing should be a new class or function, not a new `case` in ten switches.
- Typical violation: `double area(int type) { if (type == 1) ...; if (type == 2) ...; }`.
- C++ mechanisms and what each keeps open:

| Mechanism | New types | New operations | Binding |
|---|---|---|---|
| Virtual functions | Open (new derived class) | Closed (touch every class) | Run time |
| Templates / concepts | Open (any type with the operations) | Open (new function template) | Compile time |
| `std::function` callbacks | Open (any callable) | Closed (one signature) | Run time |
| `std::variant` + `std::visit` | Closed (edit the variant) | Open (new visitor) | Run time, no heap |
| Registry (`map<key, creator>`) | Open (register a creator) | n/a | Run time |

- "Closed" is relative to an expected axis of change. Pick the axis you expect to change (new shapes, or new operations on shapes); no design is closed against everything.
- A `switch` over an `enum class` is not automatically an OCP violation: if the set is truly fixed (days of the week, a protocol's message types) it is the simplest correct design, and `-Wswitch` flags missing cases.

#### 4. Liskov Substitution Principle (LSP)
- Any code written against `Base&` must keep working, unchanged, when it receives a `Derived`.
- It is about **behaviour** (the contract), not syntax. The compiler checks signatures; you must check the contract:
  - **Preconditions** must not be stronger in the derived class (it must accept everything the base accepts).
  - **Postconditions** must not be weaker (it must deliver everything the base promises).
  - **Invariants** of the base must be preserved.
  - **Exceptions**: a derived override must not throw new kinds of errors that callers of the base were never told about.
- Classic violations:
  - `Penguin::fly()` throws "cannot fly": callers of `Bird::fly()` are broken. Fix the hierarchy: `Bird` without `fly`, `FlyingBird : Bird` with `fly`.
  - `Square : Rectangle` where `set_width` also changes the height: code that sets width 5 and height 4 and expects area 20 gets 16 (practice Q1).
  - An override that does nothing (`void save() override {}`) when callers rely on the data being saved.
- What the language enforces for you:
  - **Signatures**: `override` turns a mismatched signature into a compile error.
  - **Covariant return types**: an override may return `Derived*` or `Derived&` where the base returns `Base*` or `Base&` (pointers and references to classes only; `std::unique_ptr<Derived>` is not covariant with `std::unique_ptr<Base>`).
  - **noexcept**: if the base function is `noexcept`, an override that is potentially-throwing is ill-formed (GCC: "looser exception specification"). The reverse (base may throw, override is `noexcept`) is allowed: a stronger guarantee is substitutable.
- What it does not enforce: semantics, preconditions, side effects, performance expectations. Document them (comments, contracts, assertions) and test derived classes against the base class test suite.
- Inheritance means "is substitutable for", not "reuses code of". For code reuse, prefer composition.

#### 5. Interface Segregation Principle (ISP)
- A fat interface forces implementers to write stubs (`charge() override {}`, or `throw "not supported"`), which then violate LSP, and forces clients to recompile when unrelated methods change.
- Split by client need (role interfaces): `Readable`, `Writable`, `Seekable` instead of one `Stream` with fourteen virtuals. A class may implement several.
- A function should ask for the smallest interface it needs: `void dump(const Readable& r)`.
- With templates, ISP becomes "constrain on exactly the operations you call": a C++20 concept such as `template <class T> concept Readable = requires(T t) { t.read(); };` documents and checks the minimal requirement.
- Do not over-split: an interface per method makes wiring code verbose and hides which operations belong together.

#### 6. Dependency Inversion Principle (DIP) and dependency injection
- DIP: high-level policy code (`Car`, `ReportService`) should not name low-level details (`PetrolEngine`, `PostgresClient`). Both depend on an abstraction (`Engine`, `Store`), and the abstraction is owned by the high-level side (it is shaped by what the policy needs, not by what the detail happens to offer).
- Dependency injection (DI) is the technique: the dependency is passed in instead of created inside.
- C++ injection styles:

| Style | Example | Ownership | Cost and notes |
|---|---|---|---|
| Constructor + `unique_ptr` | `Car(std::unique_ptr<Engine> e)` | Car owns the engine | Heap object, virtual call |
| Constructor + reference | `Service(Logger& log)` | Caller owns; must outlive the service | No allocation; dangling risk |
| Constructor + `shared_ptr` | `Cache(std::shared_ptr<Store> s)` | Shared | Refcount; only when sharing is real |
| Template parameter | `template <class Clock> class Timer` | Held by value (a test double is copied, practice Q3) | Zero overhead; type changes per choice |
| `std::function` | `Retry(std::function<bool()> op)` | Holds a copy of the callable | One operation, any callable |
| Setter injection | `set_logger(Logger*)` | Varies | Object may be used before it is fully wired: avoid |

- Hold an abstraction by pointer or reference: an abstract class cannot be a by-value member ("cannot declare field to be of abstract type"), and a concrete by-value member would slice and fix the type (practice Q4).
- **Composition root**: one place (often `main`) creates the concrete objects and wires them. Everything else receives dependencies.
- Testing seams in C++, from heaviest to lightest:
  - virtual interface + fake implementation (most common, works across libraries),
  - template parameter + fake type (no virtual call, test code instantiates a different type),
  - `std::function` hooks (time source, random source),
  - link-time substitution (link a fake `.o` that defines the same functions): powerful, invisible in code, use rarely.
- DIP is not "make an interface for every class". Value types (`Point`, `Money`), stable utilities and the standard library need no abstraction.

#### 7. Composition over inheritance
- Public inheritance creates the strongest coupling C++ has: derived classes depend on base internals (protected members, call order of virtuals), and every base change can break them (fragile base class, practice Q2).
- Use public inheritance only for substitutability (LSP holds, the class is used through `Base&`).
- Use composition for reuse: hold the helper as a member and forward the few operations you want to expose.
- Classic mistake: `class Stack : public std::vector<int>`. Every vector operation (`insert`, `erase`, `operator[]`) becomes part of `Stack`'s interface, so clients can break the stack invariant (practice Q7). Also `std::vector` has a non-virtual destructor and is not designed as a base.
- Private inheritance is "implemented in terms of", like composition, but:
  - the conversion `Derived*` to `Base*` is inaccessible outside the class,
  - useful to override a virtual function of the helper, to access its protected members, or to get the empty base optimization (C++20 alternative: `[[no_unique_address]]` member, topic 06).
- Mixed approach: inherit the interface, compose the implementation (`class Renderer : public IRenderer { Rasterizer r_; };`).

#### 8. Rules for polymorphic interface classes (design view)
- A class meant to be used through a base pointer is an **interface type**, not a value type. Checklist:
  - **Destructor**: public and virtual if objects are deleted through the base (`unique_ptr<Base>` does this); protected and non-virtual if they never are. A public non-virtual destructor on a polymorphic base invites UB (topic 05).
  - **Copying**: disable copy and move on the base (`Base(const Base&) = delete;`, or make them protected) to prevent slicing; provide `clone()` if polymorphic copying is needed (topic 05).
  - **No data in pure interfaces**: data belongs in implementations, otherwise the interface carries a layout and constructors that every implementer inherits.
  - **`override` on every override** and `-Wsuggest-override`; `final` on leaf classes or functions that must not be overridden further (also helps devirtualization).
  - **NVI** for interfaces with invariants (topic 12): public non-virtual entry, private virtual steps.
- The opposite kind, value types (`std::string`, `Point`): regular copy semantics, no virtual functions, no inheritance. Do not mix the two in one class.
- Rule of zero / five mechanics are in Memory and Ownership, topic 02.

#### 9. Pimpl as a compile firewall (design view)
- Pimpl ("pointer to implementation"): the header declares `class Widget { struct Impl; std::unique_ptr<Impl> p_; ... };` and all private members live in `Impl` in the `.cpp`.
- What it buys:
  - **Compilation firewall**: changing private members or their headers recompiles one `.cpp`, not every client.
  - **ABI stability**: the class size and layout seen by clients never change, so a shared library can evolve without breaking binaries.
  - **Header hygiene**: heavy or platform headers stay out of the public header.
- What it costs: one heap allocation per object, one pointer indirection per access, no inlining of private parts, more boilerplate (out-of-line destructor and move operations).
- Const trap: a `const` member function can still modify `p_->member`, because constness is shallow through a pointer (`const unique_ptr<Impl>` points to a non-const `Impl`). Add const overloads (`const Impl& impl() const`) or use `std::experimental::propagate_const` (Library Fundamentals TS v2, available in libstdc++).
- Why the destructor must be defined in the `.cpp` (incomplete type with `unique_ptr`): Memory and Ownership, topic 06.
- Pimpl vs interface + factory: pimpl keeps value-like usage (stack objects, copyable if you implement it); an abstract interface forces heap and pointers but allows several implementations.

#### 10. Law of Demeter, KISS, YAGNI and the cost of abstraction
- **Law of Demeter** ("talk to your friends, not to strangers"): a method should call members of `this`, its parameters, objects it creates and its direct members, not reach through chains like `order.customer().address().city()`.
  - Chains couple the caller to the whole object graph; one change in the middle breaks distant code.
  - Fix: ask the direct collaborator for what you need (`order.shipping_city()`), or pass the needed value in.
  - Fluent interfaces and value accessors (`s.substr(1).size()`) are not violations: there is no hidden navigation of other objects' internals.
- **KISS**: the simplest design that meets today's needs. **YAGNI**: do not add extension points for requirements nobody has. **DRY**: one authoritative place for each piece of knowledge (not "never write similar-looking code").
- Cost of abstraction in C++:
  - virtual call: an indirect call (typically around a nanosecond or a few when predicted; hardware-dependent) and, more importantly, no inlining unless devirtualized,
  - heap-allocated implementations: allocation cost, pointer chasing, worse cache locality than a `std::vector<Concrete>`,
  - code navigation: "go to definition" lands on the interface.
- Signals of over-abstraction: an interface with exactly one implementation and no test double; factories that only call `new`; a change that touches five layers to add one field.
- Hot-path guidance: keep abstractions at module boundaries; inside tight loops use concrete types, templates or `final` classes.

#### 11. Misconceptions to unlearn
- ❌ "SRP means a class should do one thing / have one method." ✅ One reason to change; a cohesive class can have many methods.
- ❌ "OCP means never edit existing code." ✅ It means the expected kind of extension needs no edits; bugs and refactoring still change code.
- ❌ "If it compiles with `override`, LSP holds." ✅ LSP is about behaviour; the compiler checks only signatures, covariance and `noexcept`.
- ❌ "Throwing `not_supported` from an override is fine." ✅ That strengthens the precondition: a classic LSP violation that signals a wrong hierarchy or a fat interface.
- ❌ "DIP means an interface for every class." ✅ Only at boundaries where the implementation varies or must be faked in tests.
- ❌ "Dependency injection needs a framework." ✅ In C++ it is a constructor parameter.
- ❌ "Inheriting from `std::vector` is a quick way to make a container." ✅ It leaks the whole vector interface and breaks invariants; compose instead.
- ❌ "A `const` member function of a pimpl class cannot change state." ✅ Constness does not propagate through the pointer.
- ❌ "Abstractions are free in C++." ✅ Templates are free at run time but not at compile time; virtual interfaces cost inlining and usually a heap object.

### EDGE_CASES: Traps and Misconceptions

#### Edge Case 1: Square is not a Rectangle (for mutable objects)
- Geometry says every square is a rectangle; code says `Rectangle` promises "`set_width` changes only the width".
- `Square` overrides `set_width` to keep sides equal, so a function `resize(Rectangle& r)` that sets 5 by 4 and checks area 20 gets 16 (practice Q1).
- The relationship holds for **immutable** shapes (a `Square` value that is never resized is a valid `Rectangle`). Mutating operations are what break substitutability.
- Fixes: no inheritance between them (both implement `Shape`), or immutable types with factory functions.

#### Edge Case 2: An override that "only" adds an exception
- Base: `virtual void flush() noexcept;` Derived: `void flush() override;` (no `noexcept`).
- Ill-formed: an overrider of a non-throwing function must be non-throwing. GCC 11: "looser exception specification on overriding virtual function" (mechanics in topic 05).
- Without `noexcept` on the base, the same override compiles, and the LSP violation (callers assuming `flush` cannot fail) is only visible in behaviour.

#### Edge Case 3: Covariant returns stop at raw pointers and references
- `virtual Shape* clone() const;` can be overridden as `Circle* clone() const override;`.
- `virtual std::unique_ptr<Shape> clone() const;` cannot be overridden as `std::unique_ptr<Circle> clone() const override;`: `unique_ptr<Circle>` is a different class, not derived from `unique_ptr<Shape>`. GCC: "invalid covariant return type" (topic 05).
- Workaround: a public non-virtual `clone()` returning `unique_ptr` over a private covariant virtual hook (code in topic 05, Example 5).

#### Edge Case 4: Abstraction held by value
- `class Car { Engine engine_; };` with `Engine` abstract does not compile ("cannot declare field 'Car::engine_' to be of abstract type 'Engine'").
- With a concrete `Engine` base, it compiles but fixes the type: assigning a `PetrolEngine` to it slices off the derived part.
- DIP needs indirection: `std::unique_ptr<Engine>`, `Engine&`, or a template parameter.

#### Edge Case 5: Injected reference bound to a temporary
- `class Service { const Logger& log_; public: explicit Service(const Logger& l) : log_(l) {} };`
- `Service s(Logger{"app"});` compiles: the temporary binds to the constructor parameter, then dies at the end of the full expression. `log_` dangles from the next statement (practice Q5). ASan with GCC 11: for a short prefix such as `"app"` (stored inline by the small-string optimization) it reports `stack-use-after-scope` on the temporary; for the long prefix in practice Q5 it reports `heap-use-after-free` on the destroyed string's buffer.
- Lifetime extension does not apply to a reference member initialized from a constructor parameter.
- Fixes: take `Logger&` (non-const lvalue reference rejects temporaries), add a deleted overload `Service(Logger&&) = delete;`, or own the dependency (`unique_ptr` or by value).

#### Edge Case 6: Shallow const through a pimpl or injected pointer
- `void Widget::render() const { p_->draws++; }` compiles: in a `const` member function `p_` is a `const std::unique_ptr<Impl>`, but `operator->` returns `Impl*`, not `const Impl*`.
- Same for any injected dependency held by pointer: a `const` method can call non-const methods on it.
- Consequence: `const` no longer means "no observable change"; a `const` method may not be safe to call concurrently even though `const` member functions are expected to be thread-safe for reading.
- Fix: private `Impl& impl()` / `const Impl& impl() const` accessors used everywhere, or `std::experimental::propagate_const<std::unique_ptr<Impl>>` (practice Q6).

#### Edge Case 7: Public inheritance from a standard container
- `class Stack : public std::vector<int> { public: void push(int); int pop(); };`
- Clients can call `insert`, `erase`, `front`, `clear`, `operator[]`: the "only the top is accessible" invariant is gone (practice Q7).
- Deleting a `Stack` through `std::vector<int>*` is UB: the vector destructor is not virtual.
- Fix: composition (`std::vector<int> data_;`) or `std::stack` (an adapter built exactly this way).

#### Edge Case 8: A fat interface forces fake implementations
- `struct Device { virtual void print() = 0; virtual void scan() = 0; virtual void fax() = 0; };`
- A simple printer must implement `scan` and `fax`; it throws or does nothing. Code that iterates `Device&` and calls `scan()` now fails at run time for some devices.
- ISP fix: `Printer`, `Scanner`, `Fax` interfaces; a multifunction device implements all three; clients ask only for what they use.
- An ISP violation tends to produce an LSP violation as a side effect.

#### Edge Case 9: Hidden dependencies through globals and singletons
- `double Pricing::total() const { return base_ * Config::instance().tax(); }` has a dependency that its constructor and signature do not show.
- Tests cannot vary the tax without mutating a global, and tests that do so affect each other (order-dependent results; practice Q9).
- Fix: inject the dependency (constructor parameter), even if production code passes the singleton.

### CODE_EXAMPLES: Practical Demonstrations

#### Example 1: SRP: split by reason to change
- `Report` content, formatting and output change for different reasons, so each lives in its own class; a small function wires them.
```cpp
#include <iostream>
#include <sstream>
#include <string>
#include <utility>
#include <vector>

struct Report {                                // data: changes when content rules change
    std::string title;
    std::vector<std::pair<std::string, int>> rows;
};

class ReportBuilder {                          // reason to change: what goes in a report
public:
    Report build(const std::vector<int>& daily) const {
        Report r{"weekly totals", {}};
        int sum = 0;
        for (std::size_t i = 0; i < daily.size(); ++i) {
            sum += daily[i];
            r.rows.push_back({"day " + std::to_string(i + 1), daily[i]});
        }
        r.rows.push_back({"total", sum});
        return r;
    }
};

class TextFormatter {                          // reason to change: layout
public:
    std::string format(const Report& r) const {
        std::ostringstream out;
        out << "== " << r.title << " ==\n";
        for (const auto& [k, v] : r.rows) out << k << ": " << v << '\n';
        return out.str();
    }
};

class ConsoleOutput {                          // reason to change: destination
public:
    void send(const std::string& text) const { std::cout << text; }
};

void publish_weekly(const std::vector<int>& daily) {   // thin coordinator
    ReportBuilder builder;
    TextFormatter fmt;
    ConsoleOutput out;
    out.send(fmt.format(builder.build(daily)));
}

int main() { publish_weekly({3, 5, 2}); }
```
- Output:
```
== weekly totals ==
day 1: 3
day 2: 5
day 3: 2
total: 10
```
- An HTML layout is a new formatter; a file destination is a new output class; neither touches `ReportBuilder`.
- Three tiny classes are only worth it when the three reasons to change are real. For a one-off tool, one function is fine (KISS).

#### Example 2: OCP: open for new types (virtual) vs open for new operations (variant)
- The virtual version adds shapes without touching `total_area`; the variant version adds operations without touching the shapes.
```cpp
#include <iostream>
#include <memory>
#include <variant>
#include <vector>

// Open set of types: new shape = new class, no edits elsewhere
struct Shape {
    virtual ~Shape() = default;
    virtual double area() const = 0;
};
struct Circle : Shape {
    double r;
    explicit Circle(double r) : r(r) {}
    double area() const override { return 3 * r * r; }
};
struct Rect : Shape {
    double w, h;
    Rect(double w, double h) : w(w), h(h) {}
    double area() const override { return w * h; }
};

double total_area(const std::vector<std::unique_ptr<Shape>>& v) {
    double t = 0;
    for (const auto& s : v) t += s->area();
    return t;
}

// Closed set of types: new operation = new visitor, no edits to the types
struct VCircle { double r; };
struct VRect { double w, h; };
using VShape = std::variant<VCircle, VRect>;

struct Perimeter {
    double operator()(const VCircle& c) const { return 6 * c.r; }
    double operator()(const VRect& r) const { return 2 * (r.w + r.h); }
};

int main() {
    std::vector<std::unique_ptr<Shape>> shapes;
    shapes.push_back(std::make_unique<Circle>(1));
    shapes.push_back(std::make_unique<Rect>(2, 3));
    std::cout << "area " << total_area(shapes) << '\n';

    std::vector<VShape> vs{VCircle{1}, VRect{2, 3}};
    double p = 0;
    for (const auto& s : vs) p += std::visit(Perimeter{}, s);
    std::cout << "perimeter " << p << '\n';
}
```
- Output:
```
area 9
perimeter 16
```
- (pi rounded to 3 to keep the output short.)
- Ask which axis changes more often in your system, and make that axis the open one.

#### Example 3: LSP: fixing the hierarchy instead of throwing
- The broken design is described in comments; the fixed design puts `fly` only where it is part of the contract.
```cpp
#include <iostream>
#include <memory>
#include <string>
#include <vector>

// Broken design (not compiled here):
//   struct Bird { virtual void fly() = 0; };
//   struct Penguin : Bird {
//       void fly() override { throw std::logic_error("cannot fly"); }
//   };
// Every caller of Bird::fly must now know about penguins.

struct Bird {
    virtual ~Bird() = default;
    virtual std::string name() const = 0;
};

struct FlyingBird : Bird {
    virtual int max_altitude() const = 0;      // contract: can fly, altitude > 0
};

struct Eagle : FlyingBird {
    std::string name() const override { return "eagle"; }
    int max_altitude() const override { return 3000; }
};

struct Penguin : Bird {
    std::string name() const override { return "penguin"; }
};

void plan_flight(const FlyingBird& b) {        // only accepts birds that can fly
    std::cout << b.name() << " flies up to " << b.max_altitude() << " m\n";
}

int main() {
    Eagle e;
    Penguin p;
    std::vector<const Bird*> zoo{&e, &p};
    for (const Bird* b : zoo) std::cout << "in zoo: " << b->name() << '\n';
    plan_flight(e);
    // plan_flight(p);   // compile error: a penguin is not a FlyingBird
}
```
- Output:
```
in zoo: eagle
in zoo: penguin
eagle flies up to 3000 m
```
- The bad call moved from a run-time exception to a compile error: the type system now encodes the contract.
- `Bird` has a virtual destructor; the original source example omitted it, which makes `delete` through `Bird*` UB (topic 05).

#### Example 4: ISP with role interfaces and with a concept
- Clients ask for the smallest interface; the template version states the same requirement as a C++20 concept.
```cpp
#include <concepts>
#include <iostream>
#include <string>

struct Readable {
    virtual ~Readable() = default;
    virtual std::string read() = 0;
};
struct Writable {
    virtual ~Writable() = default;
    virtual void write(const std::string& s) = 0;
};

class MemoryFile : public Readable, public Writable {   // implements both roles
    std::string data_;
public:
    std::string read() override { return data_; }
    void write(const std::string& s) override { data_ += s; }
};

class Keyboard : public Readable {                       // read-only, no stubs
public:
    std::string read() override { return "typed text"; }
};

void dump(Readable& r) { std::cout << "dump: " << r.read() << '\n'; }

// Template form: require exactly what is used
template <class T>
concept HasRead = requires(T t) {
    { t.read() } -> std::convertible_to<std::string>;
};

template <HasRead T>
void dump_static(T& r) { std::cout << "static dump: " << r.read() << '\n'; }

struct Sensor {                                          // no base class at all
    std::string read() const { return "21.5 C"; }
};

int main() {
    MemoryFile f;
    f.write("abc");
    Keyboard k;
    dump(f);
    dump(k);
    Sensor s;
    dump_static(s);
    // int n = 0; dump_static(n);   // error: constraints not satisfied
}
```
- Output:
```
dump: abc
dump: typed text
static dump: 21.5 C
```
- `Keyboard` never had to fake a `write`; `dump` does not recompile when `Writable` changes.

#### Example 5: DIP: three injection styles and a test fake
- `Alarm` depends on a `Clock` abstraction. Production passes the real clock, tests pass a fake. The template and `std::function` variants show the same seam without virtual calls.
```cpp
#include <functional>
#include <iostream>
#include <memory>
#include <utility>

struct Clock {                      // abstraction owned by the high-level side
    virtual ~Clock() = default;
    virtual int hour() const = 0;
};

struct FixedClock : Clock {                     // test double
    int h;
    explicit FixedClock(int h) : h(h) {}
    int hour() const override { return h; }
};

// 1. Constructor injection, owning
class Alarm {
    std::unique_ptr<Clock> clock_;
public:
    explicit Alarm(std::unique_ptr<Clock> c) : clock_(std::move(c)) {}
    bool should_ring() const { return clock_->hour() == 7; }
};

// 2. Template injection: no virtual call, type fixed at compile time
template <class C>
class StaticAlarm {
    C clock_;
public:
    explicit StaticAlarm(C c) : clock_(std::move(c)) {}
    bool should_ring() const { return clock_.hour() == 7; }
};

// 3. std::function injection: one operation, any callable
class FnAlarm {
    std::function<int()> hour_;
public:
    explicit FnAlarm(std::function<int()> h) : hour_(std::move(h)) {}
    bool should_ring() const { return hour_() == 7; }
};

int main() {
    std::cout << std::boolalpha;
    Alarm a(std::make_unique<FixedClock>(7));
    StaticAlarm<FixedClock> b(FixedClock(9));
    FnAlarm c([] { return 7; });
    std::cout << a.should_ring() << ' ' << b.should_ring() << ' '
              << c.should_ring() << '\n';
}
```
- Output: `true false true`.
- In production, `main` (the composition root) would pass a system clock; `Alarm` never names it.
- `Alarm` owns its clock (`unique_ptr`); a shared clock would be passed by reference with a documented lifetime instead.

#### Example 6: Composition over inheritance: a stack that keeps its invariant
- The stack exposes three operations and nothing else; the vector is an implementation detail that can be swapped for `std::deque` without touching clients.
```cpp
#include <iostream>
#include <stdexcept>
#include <vector>

class IntStack {
    std::vector<int> data_;                     // HAS-A, not IS-A
public:
    void push(int v) { data_.push_back(v); }
    int pop() {
        if (data_.empty()) throw std::out_of_range("pop on empty stack");
        int v = data_.back();
        data_.pop_back();
        return v;
    }
    bool empty() const { return data_.empty(); }
};

int main() {
    IntStack s;
    s.push(1);
    s.push(2);
    s.push(3);
    // s.insert(...);  // does not exist: the invariant cannot be bypassed
    while (!s.empty()) std::cout << s.pop() << ' ';
    std::cout << '\n';
    try {
        s.pop();
    } catch (const std::out_of_range& e) {
        std::cout << e.what() << '\n';
    }
}
```
- Output:
```
3 2 1 
pop on empty stack
```
- Compare with practice Q7, where `public std::vector<int>` lets a client insert at the bottom.

#### Example 7: Pimpl compile firewall with const-correct access
- Header part and source part are shown in one file for compilation; in a real project the `Impl` definition lives only in the `.cpp`.
```cpp
#include <iostream>
#include <memory>
#include <string>
#include <utility>

// ---- widget.h (what clients include) ----
class Widget {
public:
    explicit Widget(std::string name);
    ~Widget();                                  // defined where Impl is complete
    Widget(Widget&&) noexcept;
    Widget& operator=(Widget&&) noexcept;
    void render() const;
    void rename(const std::string& n);
    int renders() const;
private:
    struct Impl;                                // private details hidden from clients
    std::unique_ptr<Impl> p_;
    Impl& impl() { return *p_; }                // const-correct access paths
    const Impl& impl() const { return *p_; }
};

// ---- widget.cpp ----
struct Widget::Impl {
    std::string name;
    mutable int renders = 0;                    // explicit: a cache-like counter
};

Widget::Widget(std::string name) : p_(std::make_unique<Impl>()) {
    p_->name = std::move(name);
}
Widget::~Widget() = default;
Widget::Widget(Widget&&) noexcept = default;
Widget& Widget::operator=(Widget&&) noexcept = default;

void Widget::render() const {
    const Impl& i = impl();                     // const view of the implementation
    ++i.renders;                                // allowed only because it is mutable
    std::cout << "render " << i.name << '\n';
    // i.name = "x";                            // error: i is const
}
void Widget::rename(const std::string& n) { impl().name = n; }
int Widget::renders() const { return impl().renders; }

// ---- client ----
int main() {
    Widget w("button");
    w.render();
    w.rename("slider");
    w.render();
    Widget moved = std::move(w);
    std::cout << "renders: " << moved.renders() << '\n';
}
```
- Output:
```
render button
render slider
renders: 2
```
- Changing `Impl` (adding a member, including a heavy header) recompiles only `widget.cpp`; `sizeof(Widget)` stays the size of one pointer (`unique_ptr` with the default deleter on mainstream implementations).
- Going through `impl()` restores deep constness, which a raw `p_->name = ...` in a `const` function would silently bypass (Edge Case 6).

### QUICK_REFERENCE: Cheat Sheet

#### SOLID in one table
| Principle | Smell | C++ fix |
|---|---|---|
| SRP | One class edited for unrelated requests | Split by reason to change; thin coordinator |
| OCP | `switch (type)` repeated in many places | Virtual functions, registry, templates, or `std::variant` for a closed set |
| LSP | Override throws "not supported", does nothing, or needs extra checks | Fix the hierarchy; smaller interfaces; test derived classes with the base tests |
| ISP | Implementers write stub methods | Role interfaces; concepts that require only what is used |
| DIP | High-level class does `new ConcreteDetail` or calls a singleton | Inject an abstraction: `unique_ptr`, reference, template, `std::function` |

#### What the compiler enforces for overrides
| Rule | Result |
|---|---|
| Signature mismatch with `override` | Compile error |
| Covariant return `Derived*` / `Derived&` | Allowed |
| `unique_ptr<Derived>` vs `unique_ptr<Base>` return | Compile error (not covariant) |
| Base `noexcept`, override potentially-throwing | Compile error ("looser exception specification") |
| Base may throw, override `noexcept` | Allowed (stronger guarantee) |
| Stronger precondition, weaker postcondition | Not checked: your responsibility |

#### Injection styles
| Style | Use when |
|---|---|
| `std::unique_ptr<I>` constructor parameter | Object owns its dependency; implementation chosen at run time |
| `I&` constructor parameter | Dependency owned elsewhere and outlives the object |
| Template parameter (with a concept) | Choice fixed at compile time; hot path |
| `std::function<R(Args...)>` | Dependency is a single operation (clock, id generator) |
| `std::shared_ptr<I>` | Ownership is genuinely shared |

#### Class design checklist
| Item | Rule |
|---|---|
| Polymorphic base destructor | Public virtual, or protected non-virtual |
| Polymorphic base copy | Deleted or protected; `clone()` if needed |
| Every override | `override`; `final` where further overriding is wrong |
| Reuse without substitutability | Composition (or private inheritance) |
| Standard containers | Never as public bases |
| Heavy private members in a widely included header | Pimpl |
| `const` through pointers | Shallow; use const accessors or `propagate_const` |
| Reference members from constructor parameters | Reject temporaries (`T&&` overload deleted) |

#### Interview one-liners
| Question | Answer |
|---|---|
| SRP in one sentence? | One reason to change, not one method |
| OCP in C++? | Extend with new classes, template arguments, callables or visitors instead of editing switches |
| LSP in one sentence? | Derived must honour the base contract: no stronger preconditions, no weaker postconditions |
| Is `Square : Rectangle` OK? | Not with mutating setters; fine for immutable values |
| ISP with templates? | Constrain on exactly the operations you call (concepts) |
| DIP vs DI? | DIP is the principle (depend on abstractions); DI is the technique (pass dependencies in) |
| Why not inherit from `std::vector`? | Leaks its interface, breaks invariants, non-virtual destructor |
| Composition vs private inheritance? | Prefer composition; private inheritance to override a helper's virtuals or for EBO |
| What does pimpl buy? | Compile firewall, stable ABI, clean headers; costs a heap allocation and an indirection |
| When is an interface over-engineering? | One implementation, no test double, no boundary |
| Law of Demeter? | Do not navigate chains of other objects' internals; ask your direct collaborator |
