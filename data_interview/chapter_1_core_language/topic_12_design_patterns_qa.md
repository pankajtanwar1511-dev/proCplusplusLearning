## TOPIC: Design Patterns in Modern C++

### INTERVIEW_QA: Interview Questions with Detailed Answers

#### Q1: What is a design pattern, and how does modern C++ change the way you implement the classic ones?
**Difficulty:** #beginner
**Category:** #design_patterns
**Concepts:** #intent #virtual #templates #std_function

**Answer:**
A design pattern is a named, reusable solution shape for a recurring design problem: it describes intent and the dependencies between roles, not code. Modern C++ offers three implementation styles for most patterns: virtual interfaces (run time), templates (compile time) and value types such as `std::function` or `std::variant`.

**Explanation:**
- Strategy and Command often collapse to a lambda stored in `std::function`.
- Visitor and State over a closed set of types often become `std::variant` + `std::visit`.
- Template Method becomes NVI, or CRTP for compile-time customization.
- Ownership is part of the design in C++: every pattern answer should say who owns which object (`unique_ptr`, `weak_ptr`, reference).
- ❌ Common wrong answer: "Patterns are class diagrams you copy." The diagram is one implementation; the intent is the pattern.
- ✅ What a strong answer adds: when not to use a pattern (one stable implementation, no variation point) and what it costs (indirection, heap, harder navigation).

**Key takeaway:** Name the intent, then pick the cheapest C++ mechanism that delivers it.

---

#### Q2: Implement Strategy in C++. When do you use a virtual interface, a template parameter, or `std::function`?
**Difficulty:** #intermediate
**Category:** #design_patterns #strategy
**Concepts:** #runtime_polymorphism #policy #type_erasure

**Answer:**
Use a template parameter when the algorithm is known at compile time (zero overhead, inlinable, but each choice is a different type); a virtual interface held by `unique_ptr` when it is chosen or swapped at run time and has several operations or state; `std::function` when it is a single operation and any callable should fit.

**Explanation:**
- Virtual: `Archiver(std::unique_ptr<Compressor>)`, `set()` to swap. Heterogeneous containers are easy.
- Template: `Archiver<Zip>` and `Archiver<None>` cannot be assigned to each other or stored in one vector.
- `std::function`: no interface class, lambdas welcome; may allocate for large captures; copyable targets only (C++23 `std::move_only_function` for move-only ones).
- Performance: indirect call cost is small; the real differences are inlining, allocation and code size. Compilers can devirtualize when the dynamic type is known.
- ❌ Common wrong answer: "Templates are always better because virtual is slow." They remove run-time flexibility and can bloat code; measure before choosing for speed.
- ✅ What a strong answer adds: a heterogeneous set of strategies without virtual is possible with `std::variant<A, B>` when the set is closed.

**Key takeaway:** When the choice is known decides the mechanism: compile time = template, run time = virtual or `std::function`.

---

#### Q3: Strategy, State and Template Method all vary behaviour. How do you tell them apart?
**Difficulty:** #intermediate
**Category:** #design_patterns
**Concepts:** #strategy #state #template_method

**Answer:**
Strategy: the client chooses an algorithm object and plugs it in (composition). State: the object switches its own behaviour object in response to events (the states know the transitions). Template Method: a base class fixes the algorithm's skeleton and derived classes override steps (inheritance, fixed when the object is created).

**Explanation:**
- Structurally Strategy and State look the same (context holds a pointer to an interface); the intent and who triggers the change differ.
- Strategy typically stays for a long time and states do not know about each other; State objects usually create or select the next state.
- Template Method cannot be swapped at run time without creating a different object.
- ❌ Common wrong answer: "State is Strategy with more classes." The difference is who changes the behaviour and why.
- ✅ What a strong answer adds: the C++ trap in State (replacing the current state from inside its own method destroys `this`) and the `enum` table / `std::variant` alternatives.

**Key takeaway:** Strategy = chosen from outside; State = changes itself; Template Method = fixed skeleton, virtual steps.

---

#### Q4: In the Observer pattern, who owns the observers, and what breaks if you get it wrong?
**Difficulty:** #intermediate
**Category:** #design_patterns #observer
**Concepts:** #ownership #weak_ptr #dangling_pointer

**Answer:**
Normally nobody in the pattern: the subject stores non-owning references, and observers are owned elsewhere. With raw pointers a destroyed observer leaves a dangling entry (use-after-free on the next notify); with `shared_ptr` the subject keeps observers alive forever. The usual fix is `std::weak_ptr` plus `lock()` during notification, or an RAII subscription token.

**Explanation:**
- Raw pointer + detach in the destructor works single-threaded, but is easy to forget and racy across threads.
- `weak_ptr` makes the lifetime check explicit: `if (auto sp = w.lock()) sp->update();`; expired entries are pruned.
- RAII token: `subscribe()` returns an object whose destructor unsubscribes; destroying the observer destroys the token.
- The dangling raw-pointer case and the `weak_ptr` mechanics (`lock()`, expiry, cycles) are covered in Memory and Ownership, topic 09.
- ❌ Common wrong answer: "Store `shared_ptr<Observer>` so it cannot dangle." It cannot dangle, but it also cannot die: unsubscribe becomes the only way to release it, and cycles appear if the observer also holds the subject.
- ✅ What a strong answer adds: separate the three questions: ownership (who destroys), lifetime (who may outlive whom), thread safety (who touches the list concurrently).

**Key takeaway:** Subjects observe, they do not own: `weak_ptr` or a subscription token.

---

#### Q5: How do you make sure an observer is always unsubscribed, even when someone forgets to call `unsubscribe()`?
**Difficulty:** #intermediate
**Category:** #design_patterns #observer
**Concepts:** #raii #subscription_token #move_only

**Answer:**
Make the subscription itself an RAII object: `subscribe()` returns a move-only token whose destructor unsubscribes. The observer stores the token as a member, so destroying the observer (or leaving the scope) removes the callback automatically. Mark `subscribe()` `[[nodiscard]]`, because a discarded token unsubscribes immediately.

**Explanation:**
- Same idea as `std::lock_guard` or `std::unique_ptr`: pair "acquire" (subscribe) with a destructor that releases it.
- The token must be **move-only**: a copy would unsubscribe twice, or unsubscribe while another copy still expects callbacks. Moved-from tokens hold `nullptr` and do nothing.
- Lifetime rule: the subject must outlive its tokens (declare it first, or make it a longer-lived member). If that cannot be guaranteed, the token holds a `std::weak_ptr` to the subject's registry (mechanics in Memory and Ownership, topic 09).
- Threads: unsubscribing while another thread is inside `publish()` needs the snapshot-and-notify design (Concurrency, topic 02).
- ❌ Common wrong answer: "Call `unsubscribe()` in the observer's destructor." It works only while every class remembers it for every subscription: if the observer's constructor throws after subscribing, its destructor never runs and the subject keeps a dangling callback; a second subscription or a copied observer needs the same manual care. It is the manual `new`/`delete` of callbacks.
- ✅ What a strong answer adds: signal/slot libraries ship exactly this as a "scoped connection" type that disconnects in its destructor; the same token works for timers and file watchers.
```cpp
#include <functional>
#include <iostream>
#include <map>
#include <utility>

class Sensor {
    std::map<int, std::function<void(double)>> subs_;
    int next_ = 0;
public:
    class Subscription {                       // move-only RAII token
        Sensor* s_ = nullptr;
        int id_ = -1;
    public:
        Subscription() = default;
        Subscription(Sensor* s, int id) : s_(s), id_(id) {}
        Subscription(Subscription&& o) noexcept
            : s_(std::exchange(o.s_, nullptr)), id_(o.id_) {}
        Subscription& operator=(Subscription&& o) noexcept {
            if (this != &o) { reset(); s_ = std::exchange(o.s_, nullptr); id_ = o.id_; }
            return *this;
        }
        ~Subscription() { reset(); }
        void reset() { if (s_) s_->subs_.erase(id_); s_ = nullptr; }
    };

    [[nodiscard]] Subscription subscribe(std::function<void(double)> f) {
        subs_[next_] = std::move(f);
        return Subscription(this, next_++);
    }
    void publish(double v) { for (auto& [id, f] : subs_) f(v); }
    std::size_t count() const { return subs_.size(); }
};

int main() {
    Sensor sensor;                             // declared first: outlives the tokens
    auto a = sensor.subscribe([](double v) { std::cout << "display " << v << '\n'; });
    {
        auto b = sensor.subscribe([](double v) { std::cout << "logger " << v << '\n'; });
        sensor.publish(1.5);
    }                                          // b destroyed: unsubscribed
    sensor.publish(2.5);
    std::cout << "subscribers: " << sensor.count() << '\n';
}
```
- Output:
```
display 1.5
logger 1.5
display 2.5
subscribers: 1
```
- Dropping the token (`sensor.subscribe(...);` without storing it) triggers the `[[nodiscard]]` warning; if ignored, the subscription ends at the `;` and the callback never runs.

**Key takeaway:** Tie each subscription to an owner's lifetime with a move-only RAII token; then forgetting to unsubscribe is impossible.

---

#### Q6: A callback subscribes a new observer while `notify()` iterates a `std::vector` of observers. What happens?
**Difficulty:** #intermediate
**Category:** #design_patterns #observer
**Concepts:** #iterator_invalidation #re_entrancy #ub

**Answer:**
If `push_back` reallocates, the range-for continues with invalidated iterators: undefined behaviour (ASan reports heap-use-after-free). Even when it does not reallocate, whether the new observer is called in the same round depends on the vector's capacity. Iterate over a snapshot or defer modifications.

**Explanation:**
- Range-for evaluates `begin()` and `end()` once, before the loop.
- Erasing during iteration (an observer unsubscribing itself) shifts elements: the next observer is skipped, or the loop runs past `end`.
- Two clean solutions: iterate a copy (Example 3 in the theory file) or record pending add/remove operations and apply them after the loop.
- ❌ Common wrong answer: "It just calls the new observer too." Only by accident.
- ✅ What a strong answer adds: re-entrancy must be designed and documented for any callback API, not only Observer.

**Key takeaway:** A callback can modify the collection you are iterating; design for it.

---

#### Q7: What is the difference between a simple factory, Factory Method and Abstract Factory?
**Difficulty:** #beginner
**Category:** #design_patterns #creational
**Concepts:** #factory #factory_method #abstract_factory

**Answer:**
A simple factory is one function that picks a concrete type from a key or config. Factory Method is a virtual creation function that derived classes override to decide what to create. Abstract Factory is an interface that creates a whole family of related products that must be used together (all dark-theme widgets, all test doubles).

**Explanation:**
- All three hide construction details (constructor arguments, which concrete class) from the caller.
- Abstract Factory guarantees consistency: you cannot accidentally combine a product from one family with a product from another.
- Factories return `std::unique_ptr<Interface>`.
- Danger: a "god factory" that builds everything for the whole program and needs every dependency becomes a coupling hub.
- ❌ Common wrong answer: "Abstract Factory is a factory that is an abstract class." The point is the product family, not the abstractness.
- ✅ What a strong answer adds: a registry factory (`map<string, function<unique_ptr<Base>()>>`) lets new types be added without editing the factory.

**Key takeaway:** One product by key, one product decided by a subclass, or a matching family of products.

---

#### Q8: Why should a factory return `std::unique_ptr` and not `std::shared_ptr` or a raw pointer?
**Difficulty:** #beginner
**Category:** #design_patterns #ownership
**Concepts:** #unique_ptr #shared_ptr #factory

**Answer:**
`unique_ptr` states exactly what happens: the caller becomes the sole owner, with no reference counting cost, and it converts implicitly to `shared_ptr` if the caller needs shared ownership. The opposite conversion does not exist, so returning `shared_ptr` takes the choice away; a raw owning pointer leaks if the caller forgets `delete` or an exception intervenes.

**Explanation:**
```cpp
#include <iostream>
#include <memory>

struct Widget {
    virtual ~Widget() = default;
    virtual int id() const { return 1; }
};

std::unique_ptr<Widget> make_widget() { return std::make_unique<Widget>(); }

int main() {
    auto u = make_widget();                          // sole owner
    std::shared_ptr<Widget> s = make_widget();       // caller chose sharing
    // std::unique_ptr<Widget> back = s;             // does not compile
    std::cout << u->id() << ' ' << s.use_count() << '\n';
}
```
- Output: `1 1`.
- Converting a `unique_ptr` to `shared_ptr` allocates a separate control block (no `make_shared` single allocation); acceptable in almost every case.
- The base class needs a virtual destructor because the `unique_ptr<Base>` deletes through the base (topic 05).
- ❌ Common wrong answer: "`shared_ptr` is more flexible." It is more restrictive: the caller cannot get unique ownership back.
- ✅ What a strong answer adds: if the factory must keep a reference too (cache, registry), then shared ownership is real and `shared_ptr` is correct.

**Key takeaway:** Return the weakest ownership that is true: `unique_ptr`, upgrade on demand.

---

#### Q9: Decorator vs Proxy vs Adapter vs Facade: what is the difference?
**Difficulty:** #intermediate
**Category:** #design_patterns #structural
**Concepts:** #decorator #proxy #adapter #facade

**Answer:**
Decorator and Proxy keep the same interface as the wrapped object: Decorator adds behaviour and is meant to be stacked; Proxy controls access (lazy creation, caching, permissions, remoting). Adapter converts one interface into a different one that a client expects. Facade puts a new, simpler interface in front of a whole subsystem.

**Explanation:**
- Decorator: `Framed(Bold(Plain))`, each layer owns the next through `unique_ptr<Renderer>`.
- Proxy usually creates or locates the real object itself; a decorator is given its inner object.
- Adapter typically wraps one object; Facade coordinates many.
- ❌ Common wrong answer: "Proxy and Decorator have different structure." The structure is identical; intent and who creates the inner object differ.
- ✅ What a strong answer adds: a remote proxy must expose latency and failure (timeouts, error results) in its interface; pretending a network call is a local call is a design bug.

**Key takeaway:** Same interface + add = Decorator; same interface + control = Proxy; different interface = Adapter; simpler interface over many = Facade.

---

#### Q10: Why use Decorator instead of subclassing for optional features?
**Difficulty:** #beginner
**Category:** #design_patterns #structural
**Concepts:** #composition_over_inheritance #decorator

**Answer:**
Subclassing for every combination explodes: logging, timing and compression already need 7 combinations. Decorators are composed at run time, in any order, from small single-purpose classes, and the original class is never modified.

**Explanation:**
- Each decorator IS-A interface (so it can be used anywhere) and HAS-A interface (the object it forwards to).
- The order of stacking is a feature: a timing decorator outside a cache decorator measures cache hits, inside it measures only misses.
- Costs: one indirect call and one heap object per layer, longer stack traces, object identity is the outer layer.
- The C++ detail: keep the variable as `std::unique_ptr<Interface>`; a `unique_ptr<ConcreteDecorator>` cannot hold the next layer (practice Q2).
- ❌ Common wrong answer: "Decorator modifies the object it wraps." It wraps; the inner object is unchanged.
- ✅ What a strong answer adds: compile-time decorators via templates (`Timed<Logged<FileSink>>`) when the stack is fixed and the call is hot.

**Key takeaway:** Decorator = composition of single-purpose wrappers, chosen at run time, in any order.

---

#### Q11: How do you implement the State pattern safely in C++, and when would you not use it?
**Difficulty:** #advanced
**Category:** #design_patterns #state
**Concepts:** #use_after_free #unique_ptr #state_machine #variant

**Answer:**
Let each state's event handler return the next state (or `nullptr` to stay), and let the context replace the current state after the handler has returned. A state that replaces itself through `context.set_state(...)` and then touches a member is use-after-free. For small machines prefer an `enum class` transition table or `std::variant` + `std::visit`: no allocation and the whole machine in one place.

**Explanation:**
- Problem code: `void Idle::press(Machine& m) { m.set(std::make_unique<Run>()); std::cout << data_; }` (ASan: heap-use-after-free).
- Safe variants:
  - `auto next = state_->on(e); if (next) state_ = std::move(next);`
  - keep the old state alive: `auto keep = std::move(state_);` before calling into it.
- `std::variant<Idle, Running, Done>`: states carry their own data, transitions are assignments, exhaustiveness is compile-checked.
- Embedded and low-latency code avoids per-transition heap allocation: preallocate states or use the table.
- ❌ Common wrong answer: "`unique_ptr` makes it safe." The `unique_ptr` deletes the running object exactly when you assign.
- ✅ What a strong answer adds: entry and exit actions, and where to put them (context calls `exit()` on old and `enter()` on new around the swap).

**Key takeaway:** Never let an object destroy itself mid-call; return the next state.

---

#### Q12: What does a Command object store, and how do you support undo?
**Difficulty:** #intermediate
**Category:** #design_patterns #command
**Concepts:** #command #undo #receiver #lifetime

**Answer:**
A command stores what it needs to perform one request later: a reference or handle to the receiver plus the arguments. For undo it also stores what it needs to reverse the effect, captured at `execute()` time. The receiver owns the real state; the invoker (queue, history) owns the commands.

**Explanation:**
- Undo stack: `vector<unique_ptr<Command>>`; `undo()` calls `back()->undo()` and pops. Redo is a second stack cleared by any new command.
- Capturing undo data in the constructor is a bug when other commands run between creation and execution (practice Q8).
- Lifetime: a command holding `Receiver&` must not outlive the receiver. Deferred queues (other thread, later frame) are where this breaks.
- Cross-thread command queues need a mutex and a condition variable (Concurrency, topic 04).
- ❌ Common wrong answer: "All commands in the queue share one underlying object." Each command is its own object; several may refer to the same receiver.
- ✅ What a strong answer adds: when no undo or introspection is needed, `std::function<void()>` (or C++23 `std::move_only_function<void()>`) is a complete Command implementation.

**Key takeaway:** Command = receiver + arguments + undo data, owned by the invoker, outlived by the receiver.

---

#### Q13: What is the Non-Virtual Interface (NVI) idiom and how does it relate to Template Method?
**Difficulty:** #intermediate
**Category:** #design_patterns #template_method
**Concepts:** #nvi #private_virtual #invariants

**Answer:**
NVI is the C++ form of Template Method: the public function is non-virtual and implements the fixed skeleton (checks, ordering, logging), and it calls private virtual functions that derived classes override. The base class keeps control over every call, and derived classes can only customize the steps.

**Explanation:**
```cpp
#include <iostream>
#include <string>

class Exporter {
public:
    void run(const std::string& data) {          // fixed skeleton, not virtual
        if (data.empty()) { std::cout << "nothing to export\n"; return; }
        std::cout << "begin\n";
        write(data);                             // customization point
        std::cout << "end\n";
    }
    virtual ~Exporter() = default;
private:
    virtual void write(const std::string& data) = 0;
};

class CsvExporter : public Exporter {
    void write(const std::string& data) override { std::cout << "csv:" << data << '\n'; }
};

int main() {
    CsvExporter e;
    e.run("a,b");
    e.run("");
}
```
- Output:
```
begin
csv:a,b
end
nothing to export
```
- A private virtual function can be overridden: access control restricts who may call, not who may override.
- Make the step `protected` only if derived classes must call the base version.
- ❌ Common wrong answer: "Derived classes cannot override private functions."
- ✅ What a strong answer adds: NVI is also the place to add instrumentation, locking or contract checks for every implementation at once; the steps must not be called from the base constructor (topic 05).

**Key takeaway:** Public non-virtual skeleton, private virtual steps.

---

#### Q14: Why does the Visitor pattern exist in C++, and when is `std::variant` + `std::visit` the better choice?
**Difficulty:** #advanced
**Category:** #design_patterns #visitor
**Concepts:** #double_dispatch #overload_resolution #variant #expression_problem

**Answer:**
C++ chooses overloads by static type, so `describe(shape)` with `Shape&` never picks `describe(Circle&)`. Visitor adds a second dispatch: `shape.accept(v)` is virtual on the shape, and inside it `v.visit(*this)` overloads on the now-known concrete type. When the set of types is closed and you own them, `std::variant` + `std::visit` gives the same "easy new operations" property without a hierarchy, heap objects or `accept` boilerplate.

**Explanation:**
- Expression problem: virtual functions make new types easy and new operations hard; Visitor and variant make new operations easy and new types hard.
- Both Visitor and `std::visit` turn a missing case into a compile error when a new type is added.
- Variant elements are values (no heap per object); the size is at least the largest alternative plus room for the index, padding included (exact size is implementation-specific).
- Classic Visitor remains useful for open hierarchies across library boundaries (ASTs, document models) where types are already polymorphic.
- Mechanics of `std::visit` and the `overloaded` idiom: STL and Templates, topic 04.
- ❌ Common wrong answer: "`dynamic_cast` chains are equivalent." They are, until someone adds a type and the chain silently falls through.
- ✅ What a strong answer adds: acyclic visitor and type-switch alternatives, and that `std::visit` with several variants dispatches on all of them (multiple dispatch).

**Key takeaway:** Visitor emulates double dispatch; for closed sets, `std::variant` is the modern Visitor.

---

#### Q15: Is the Meyers singleton thread-safe?
**Difficulty:** #intermediate
**Category:** #design_patterns #singleton
**Concepts:** #magic_statics #static_local #data_race

**Answer:**
Its initialization is: since C++11 a block-scope static is initialized exactly once, and concurrent callers wait for it. Its use is not: any member function that modifies shared state still needs a mutex or atomics, exactly like any other shared object.

**Explanation:**
- If the constructor throws, the static stays uninitialized and the next call retries.
- Recursive entry into the same initialization (constructor calls `instance()`) is UB; with GCC 11 / glibc 2.35 it throws `__gnu_cxx::recursive_init_error` in a still single-threaded process and deadlocks once any thread has been started.
- Destruction happens at exit in reverse order of construction; a global destructor that uses an already-destroyed singleton is the destruction-order fiasco (Memory and Ownership, topic 01). The leaky singleton `static T& t = *new T;` avoids it.
- `-fno-threadsafe-statics` removes the locking (`__cxa_guard_acquire`/`release`); only a plain "already initialized" flag check remains (sometimes used in embedded builds), so initialization is not thread-safe.
- Delete copy and move: otherwise `auto s = T::instance();` copies the singleton (practice Q5).
- ❌ Common wrong answer: "Use double-checked locking with a static pointer." That was the pre-C++11 workaround and is broken without atomics; a function-local static does it correctly.
- ✅ What a strong answer adds: `std::call_once` is the alternative when initialization needs arguments or the flag must be a member.

**Key takeaway:** Construction is thread-safe since C++11; every use still needs its own synchronization.

---

#### Q16: Why are singletons considered an anti-pattern, and what do you use instead?
**Difficulty:** #intermediate
**Category:** #design_patterns #singleton #testing
**Concepts:** #global_state #dependency_injection #testability

**Answer:**
A singleton is a global variable with a nicer name: it hides dependencies (function signatures do not show them), it carries global mutable state between tests, and it fixes both the type and the lifetime, so you cannot substitute a fake or run two configurations. Instead, create one instance at the top (in `main`, the composition root) and pass references to the classes that need it.

**Explanation:**
```cpp
#include <iostream>
#include <string>
#include <vector>

struct Sink {                                  // what the service needs
    virtual ~Sink() = default;
    virtual void write(const std::string& s) = 0;
};
struct ConsoleSink : Sink {
    void write(const std::string& s) override { std::cout << s << '\n'; }
};
struct MemorySink : Sink {                     // test double
    std::vector<std::string> lines;
    void write(const std::string& s) override { lines.push_back(s); }
};

class Uploader {
    Sink& log_;                                // dependency is visible and replaceable
public:
    explicit Uploader(Sink& log) : log_(log) {}
    void upload(const std::string& file) { log_.write("uploaded " + file); }
};

int main() {
    ConsoleSink console;                       // one instance, created in main
    Uploader prod(console);
    prod.upload("a.txt");

    MemorySink fake;
    Uploader test(fake);
    test.upload("b.txt");
    std::cout << "captured: " << fake.lines.size() << ' ' << fake.lines[0] << '\n';
}
```
- Output:
```
uploaded a.txt
captured: 1 uploaded b.txt
```
- "Exactly one instance" is usually a property of the application, not of the class; `main` can guarantee it.
- ❌ Common wrong answer: "Singletons are fine if they are thread-safe." Thread safety does not fix hidden coupling or test pollution.
- ✅ What a strong answer adds: when a singleton accessor already exists, make classes take the reference in their constructor anyway (`Uploader(Sink& s = Logger::instance())`), which opens a testing seam without a big refactor.

**Key takeaway:** Make the dependency a constructor parameter; let `main` decide there is only one.

---

#### Q17: What is type erasure, and when is it better than an inheritance hierarchy?
**Difficulty:** #advanced
**Category:** #design_patterns #type_erasure
**Concepts:** #value_semantics #concept_model #std_function

**Answer:**
Type erasure hides many concrete types behind one regular value type: internally a private interface ("concept") and a template implementation ("model") wrap any `T` with the required operations. Users get run-time polymorphism with value semantics: copyable objects stored by value, and unrelated types that never inherit from a common base. `std::function` and `std::any` are standard examples.

**Explanation:**
- Benefits: no `unique_ptr<Base>` in user code, no intrusive base class, works with third-party and built-in types, copy means copy (the model is cloned).
- Costs: one allocation per object unless a small buffer is used, one indirect call per operation, more complex library code.
- Choose inheritance when objects have identity (not copied), the hierarchy is yours, and many operations belong together; choose type erasure for value-like things in containers (shapes in a document, callbacks, tasks).
- ❌ Common wrong answer: "Type erasure means `void*`." `void*` loses the type with no safe way back; type erasure keeps the operations type-safe through the model template.
- ✅ What a strong answer adds: small-buffer optimization makes small models allocation-free (the reason `std::function` is often allocation-free for small lambdas, topic 04).

**Key takeaway:** Type erasure = inheritance hidden inside a value type; users see values, not pointers.

---

#### Q18: How would you build an object with many optional parameters? Is a Builder needed in C++?
**Difficulty:** #intermediate
**Category:** #design_patterns #creational
**Concepts:** #builder #designated_initializers #aggregates

**Answer:**
Often not: an options struct with default member values plus C++20 designated initializers gives named, optional parameters with no extra class. Use a Builder when construction needs validation across fields, a multi-step process, or must produce an immutable object.

**Explanation:**
```cpp
#include <iostream>
#include <string>
#include <utility>

struct WindowOptions {
    int width = 640;
    int height = 480;
    std::string title = "untitled";
    bool resizable = true;
};

class Window {
    WindowOptions o_;
public:
    explicit Window(WindowOptions o) : o_(std::move(o)) {}
    void print() const {
        std::cout << o_.title << ' ' << o_.width << 'x' << o_.height
                  << (o_.resizable ? " resizable" : " fixed") << '\n';
    }
};

int main() {
    Window a({.width = 800, .title = "editor"});   // C++20, order must follow declaration
    Window b({});
    a.print();
    b.print();
}
```
- Output:
```
editor 800x480 resizable
untitled 640x480 resizable
```
- Designated initializers must appear in declaration order and the struct must be an aggregate (no user-declared constructors).
- Fluent builders returning `Builder&`: do not keep a reference to a builder temporary (`auto& b = Builder{}.title("x");` dangles after the full expression).
- ❌ Common wrong answer: "Telescoping constructors with default arguments." They make call sites like `Window(800, 480, "", true)` unreadable and fragile.
- ✅ What a strong answer adds: `build()` returning `std::expected<Window, Error>` (C++23) when validation can fail.

**Key takeaway:** Options struct + designated initializers first; a Builder only when construction has rules.

---

#### Q19: How do patterns look with static polymorphism (CRTP and policies)?
**Difficulty:** #advanced
**Category:** #design_patterns #templates
**Concepts:** #crtp #policy_based_design #static_polymorphism

**Answer:**
Template Method becomes CRTP: `template <class D> struct Pipeline { void run() { static_cast<D*>(this)->step(); } };`, with no virtual call. Strategy becomes a policy template parameter (`Cache<LruEviction>`). Decorators become nested templates (`Timed<Logged<Sink>>`). Everything is resolved at compile time and inlinable, at the cost of run-time flexibility, longer compile times and one instantiation per combination.

**Explanation:**
- Different instantiations are unrelated types: they cannot be stored in one container without a common base, `std::variant`, or type erasure.
- Errors surface at instantiation, so constrain policies with C++20 concepts to get readable messages.
- CRTP mechanics and C++23 deducing `this` as its replacement: STL and Templates, topic 10.
- ❌ Common wrong answer: "CRTP is just faster virtual functions." It is a different design: no run-time choice, no base pointer to a heterogeneous set.
- ✅ What a strong answer adds: hybrid designs: a virtual interface at module boundaries and templates inside hot loops.

**Key takeaway:** Static patterns trade run-time flexibility for inlining; choose per variation point.

---
