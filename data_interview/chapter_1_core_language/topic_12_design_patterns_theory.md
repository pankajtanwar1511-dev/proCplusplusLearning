## TOPIC: Design Patterns in Modern C++

### THEORY_SECTION: Core Concepts

#### 1. Mental model
- A design pattern is a **named shape of dependencies**: who knows whom, who owns whom, and which part may change without touching the rest.
- The pattern names (Gang of Four, 1994) describe intent. The C++ implementation is a separate decision with three common options:

| Mechanism | Binding time | Cost | Typical C++ form |
|---|---|---|---|
| Virtual interface + owning pointer | Run time | Indirect call, usually a heap object | `std::unique_ptr<Interface>` member |
| Template parameter (policy) | Compile time | None at run time, inlinable; code bloat; one type per choice | `Logger<FilePolicy>` |
| Value-semantic callable or sum type | Run time | `std::function`: possible allocation + indirect call; `std::variant`: closed set, no heap | `std::function<R(Args...)>`, `std::variant<A, B>` |

- In interviews every pattern answer should cover three things:
  - **Intent**: what changes independently of what.
  - **Ownership and lifetime**: who owns the collaborators, who may outlive whom (C++ specific, often the real question).
  - **Cost and alternatives**: is a lambda, a template or a `std::variant` simpler?
- Patterns are a vocabulary, not a goal. "I used a Strategy because the algorithm is chosen from config at run time" is a good answer; "I used five patterns" is not.

#### 2. Creational patterns: Factory, Factory Method, Abstract Factory, Builder, Prototype
- **Simple factory**: one function (or class) decides which concrete type to build from a key, an enum or a config struct. Callers depend only on the interface.
- **Factory Method** (GoF): a virtual `create()` in a base class; each derived class decides what to build (`Dialog::make_button()`).
- **Abstract Factory**: an interface with several `create_x()` functions that produce a **family** of products that must match (a dark-theme button plus a dark-theme scrollbar). The point is consistency across products, not one product.
- Return type rules:
  - Return `std::unique_ptr<Base>`: it states "you are the sole owner", costs nothing extra and converts implicitly to `std::shared_ptr<Base>` if the caller wants sharing.
  - Returning `std::shared_ptr` forces reference counting on every caller; returning a raw owning pointer forces callers to remember `delete`.
  - Unknown key: return `nullptr`, `std::optional`/`std::expected` style error (C++23 `expected`), or throw. Pick one and document it.
- **Registry factory**: `std::map<std::string, std::function<std::unique_ptr<Base>(Args)>>`. New types register a creator; the factory itself never changes (Open/Closed, see topic 13).
  - Self-registration from global objects in each `.cpp` is fragile (Edge Case 9); prefer explicit registration in one place.
- **Builder**: separates "collect many optional parameters" from "construct a valid object". In modern C++ often replaced by:
  - an aggregate options struct with designated initializers (C++20): `Window w({.width = 800, .title = "x"});`
  - named setter chains returning `*this` by reference (by value silently loses settings, practice Q4), with `build()` validating and returning the object.
- **Prototype**: copy an object through its interface (`virtual std::unique_ptr<Base> clone() const`). Mechanics and the slicing trap are in topic 05.

#### 3. Singleton
- Intent: exactly one instance, globally reachable. Modern form is the Meyers singleton: `static Logger& instance() { static Logger inst; return inst; }`.
- Initialization mechanics (thread-safe "magic statics" since C++11, retry after a throwing constructor, recursive initialization, destruction order, the leaky singleton) are covered in Memory and Ownership, topic 01. Only **construction** is synchronized; later use of shared state still needs a mutex or atomics.
- Delete copy and move, or `auto log = Logger::instance();` silently creates a second object (Edge Case 5, practice Q5).
- Why interviewers push back:
  - Hidden dependency: the function signature does not say "I need a logger".
  - Global mutable state: tests cannot reset it and influence each other.
  - Fixed lifetime and type: no fake in tests, no two configurations in one process.
- Alternatives: create one instance in `main` (the composition root) and pass it by reference; or keep the accessor but inject the reference through constructors so tests can pass another object.
- Legitimate uses: truly unique, read-mostly process-wide resources (a type registry, a memory pool's allocator).

#### 4. Strategy
- Intent: make an algorithm interchangeable; the client (or config) picks it, the context uses it through a fixed interface.
- Three implementations:
  - **Runtime**: `class Archiver { std::unique_ptr<Compressor> c_; };`. Switchable at run time, heterogeneous containers possible, one indirect call per use.
  - **Compile time (policy)**: `template <class Compressor> class Archiver`. Inlinable and zero overhead, but `Archiver<Zip>` and `Archiver<None>` are unrelated types: no swapping at run time, no common container without another layer.
  - **Callable**: `std::function<std::string(const std::string&)>`. No interface class, any lambda works, one indirect call and possibly a heap allocation for large captures (topic 04).
- Choose by asking "when is the algorithm known?": compile time, use a template; run time, use virtual or `std::function`.
- A virtual call is not automatically slow: the compiler devirtualizes when it can see the dynamic type (for example after `final`, or when the object is created in the same function), and the call itself is a few cycles. The bigger costs are lost inlining and the heap allocation.

#### 5. Observer
- Intent: a subject notifies a changing set of observers without knowing their concrete types.
- The C++ questions are not the class diagram, they are:
  - **Ownership**: the subject usually must not own observers. It stores non-owning references.
  - **Lifetime**: an observer destroyed while still registered leaves a dangling pointer (raw pointer version: see Memory and Ownership, topic 09). Options:
    - the observer detaches in its destructor (correct only if detach and notify cannot race),
    - store `std::weak_ptr<Observer>` and `lock()` before each call; expired entries are skipped and pruned,
    - return an RAII subscription token whose destructor unsubscribes.
  - **Re-entrancy**: a callback may call `subscribe()` or `unsubscribe()` on the same subject while the subject is iterating. `push_back` during a range-for over the same `std::vector` can reallocate and invalidate the loop's iterators: undefined behaviour.
  - **Locking**: calling observers while holding the subject's `std::mutex` self-deadlocks when a callback unsubscribes (Edge Case 4), and a slow observer blocks every publisher.
- Standard fix, sometimes called snapshot-then-notify:
  1. Lock, copy the list (as `shared_ptr`s from `weak_ptr::lock()`), prune expired entries, unlock.
  2. Call observers on the snapshot with no lock held.
  - Consequence: an observer removed during a notification may still receive that one notification; a newly added one receives the next notification, not the current one. State this rule in the API.
- Cross-thread delivery (queue per observer, executor) is a concurrency design question: see Concurrency, topics 02 and 03.

#### 6. Structural patterns: Decorator, Proxy, Adapter, Facade, Composite
- All of them wrap something; the difference is intent.

| Pattern | Same interface as the wrapped object? | Intent | Stackable? |
|---|---|---|---|
| Decorator | Yes | Add behaviour (logging, timing, compression) | Yes, by design |
| Proxy | Yes | Control access: lazy creation, caching, permission checks, remote call | Rarely |
| Adapter | No (converts interface A to interface B) | Make an existing class fit an expected interface | No |
| Facade | No (new, simpler interface over a subsystem) | Hide many classes behind a few calls | No |
| Composite | Yes (leaf and group share an interface) | Treat a tree of objects like one object | Tree |

- **Decorator in C++**:
  - Each decorator IS-A `Interface` and HAS-A `std::unique_ptr<Interface>`; it forwards and adds behaviour before or after.
  - Stack with one variable of the interface type: `std::unique_ptr<Renderer> r = ...; r = std::make_unique<Bold>(std::move(r));`. The variable must be `unique_ptr<Interface>`, not `unique_ptr<Bold>` (Edge Case 2).
  - Decorators replace the combinatorial explosion of subclasses (`LoggingTimingCompressingRenderer`).
  - Order matters: a timing decorator outside a logging decorator also times the logging.
- **Proxy in C++**:
  - Lazy (virtual) proxy: create the expensive object on first use. If several threads may make the first call, the lazy creation needs `std::call_once` or a function-local static; a plain `if (!obj_) obj_ = ...;` is a data race.
  - Protection proxy: check permissions, then forward.
  - Remote proxy: the local object hides serialization and network calls; the interface must then expose latency and failure (timeouts, error results), otherwise callers assume a cheap local call.
  - Smart pointers are proxies in the broad sense: `operator->` controls access to the pointee.
- **Adapter**: usually composition (`class LegacyAdapter : public Sink { LegacyLogger& impl_; }`). A lambda is often enough when the expected interface is a single function.

#### 7. State and Command
- **State**: an object changes behaviour when its internal state changes. Each state is a class; the context forwards events to the current state object.
  - State vs Strategy: Strategy is chosen from outside and usually stays; State changes from inside, as a result of events.
  - The C++ trap: a state that calls `context.set_state(std::make_unique<Next>())` from inside its own member function destroys `*this` while that function is still running. Touching any member afterwards is use-after-free (Edge Case 1). Fix: the state returns the next state and the context swaps after the call returns.
  - Alternatives:
    - `enum class` plus a `switch` or a transition table: no allocation, the whole machine visible in one place, ideal for small or embedded machines.
    - `std::variant<Idle, Running, Done>` plus `std::visit`: states can carry data, no heap, the compiler checks every state is handled.
    - State classes win when each state has many behaviours and its own data.
- **Command**: turn a request into an object so it can be queued, logged, retried or undone.
  - Roles: Command (`execute()`, maybe `undo()`), Receiver (the object that does the real work and owns the real state), Invoker (stores and runs commands: a queue, a menu, an undo stack), Client (creates commands).
  - A command stores the receiver reference plus the arguments, and for undo it stores what it needs to reverse its effect (captured at `execute()` time, not at construction time).
  - Lifetime: a command holding `Receiver&` must not outlive the receiver. A queue that drains later, on another thread, makes that easy to break. Choose reference, `shared_ptr` or `weak_ptr` deliberately.
  - Modern form: `std::function<void()>` (copyable callables) or `std::move_only_function<void()>` (C++23, for callables that own `unique_ptr`s). Use command classes when you need undo, serialization or introspection.

#### 8. Template Method and Non-Virtual Interface (NVI)
- Template Method: the base class fixes the skeleton of an algorithm (pre-checks, ordering, logging, post-checks); derived classes customize individual steps.
- In C++ it is written as NVI: a public non-virtual skeleton calling private (or protected) virtual steps. The language mechanics (overriding a private virtual, no virtual steps from the base constructor) are in topic 05; a derived class redeclaring the skeleton is practice Q7.
- Design view:
  - The base class enforces invariants and instrumentation in one place on every call; interface and customization points evolve separately.
  - Template Method uses inheritance (the variation is fixed when the object is created); Strategy uses composition (a separate object that can be swapped at run time).
  - Static version: CRTP (`template <class D> class Pipeline { void run() { static_cast<D*>(this)->step(); } };`), mechanics in STL and Templates, topic 10.

#### 9. Visitor, std::variant and type erasure
- **Classic Visitor**: double dispatch. `Shape::accept(Visitor&)` is virtual (dispatch 1 on the shape) and calls `v.visit(*this)`, where overload resolution on the static type of `*this` picks the right `visit` (dispatch 2).
- Why it exists: C++ overload resolution uses the **static** type. `print(Shape&)` and `print(Circle&)` overloads called with a `Shape&` that refers to a circle always pick `print(Shape&)`.
- Expression problem trade-off (virtual functions vs Visitor vs `std::variant`: which axis is easy to extend) is tabulated in topic 13, section 3. In short: Visitor and `std::variant` make new operations easy and new types hard.
- `std::variant` + `std::visit` is the modern replacement for a closed set of types: no base class, no heap, exhaustiveness checked at compile time. Mechanics and the `overloaded` idiom: STL and Templates, topic 04.
- **Type erasure** (`std::function`, `std::any`, or a hand-written Sean Parent style "concept/model" class) gives run-time polymorphism with **value semantics**:
  - the user stores `Drawable` objects by value in a `std::vector<Drawable>`,
  - unrelated types (that never inherit from anything) become drawable if they provide a `draw()` free function or member,
  - copy semantics are explicit (the wrapper clones the model), no `unique_ptr` noise at call sites.
  - Cost: one heap allocation per object unless small-buffer optimized, one indirect call per operation.

#### 10. Misconceptions to unlearn
- ❌ "Patterns require inheritance." ✅ Many are a lambda (`std::function` Strategy and Command), a template (policy Strategy) or a `std::variant` (State, Visitor) in modern C++.
- ❌ "The Meyers singleton is thread-safe." ✅ Its construction is thread-safe (C++11); every later use of shared mutable state still needs synchronization.
- ❌ "The subject should own its observers with `shared_ptr`." ✅ That makes a subscription keep the observer alive forever; store `weak_ptr` or non-owning handles.
- ❌ "Snapshotting raw observer pointers fixes lifetime." ✅ It fixes iterator invalidation and lock re-entrancy; a raw pointer in the snapshot can still dangle. Snapshot `shared_ptr`s.
- ❌ "Decorator and Proxy are different structures." ✅ Same structure; Decorator adds behaviour and stacks, Proxy controls access.
- ❌ "Factories should return `shared_ptr` to be flexible." ✅ Return `unique_ptr`; it converts to `shared_ptr` when needed, never the other way.
- ❌ "Private virtual functions cannot be overridden." ✅ They can; access controls calling, not overriding.
- ❌ "A template strategy is always faster than a virtual one." ✅ Usually it enables inlining, but devirtualization often removes the difference, and template bloat can cost instruction cache.
- ❌ "Changing state from inside the state object is fine because `unique_ptr` manages it." ✅ The assignment destroys the running object; any later member access is use-after-free.

### EDGE_CASES: Traps and Misconceptions

#### Edge Case 1: The state object that deletes itself
- Typical State code: `void Idle::press(Machine& m) { m.set_state(std::make_unique<Running>()); log(name_); }`.
- `set_state` assigns to the `unique_ptr` that owns `*this`; the old `Idle` is destroyed inside its own member function.
- Any access to members after that line (`name_`, a virtual call, even an implicit `this->`) is use-after-free. It often "works" in testing because the freed memory still holds old bytes.
- ASan reports `heap-use-after-free` (verified, practice Q1).
- Fixes:
  - the event handler returns `std::unique_ptr<State>` (or a state id) and the context performs the swap after the handler returned,
  - or the context keeps the old state alive until the end of `handle()` (`auto keep = std::move(state_);`),
  - or use an `enum class` / `std::variant` machine with no per-state heap objects.

#### Edge Case 2: A decorator stack held in the wrong pointer type
- `auto r = std::make_unique<Bold>(std::make_unique<Plain>());` deduces `std::unique_ptr<Bold>`.
- `r = std::make_unique<Border>(std::move(r));` does not compile: there is no conversion from `unique_ptr<Border>` to `unique_ptr<Bold>` (siblings, not base and derived). GCC: "no match for 'operator='".
- Re-declaring `auto r = ...` again in the same scope is a redeclaration error.
- Fix: declare the variable as `std::unique_ptr<Renderer> r` (the interface) once, and reassign it for each layer.

#### Edge Case 3: Subscribing during notification
- `for (auto* o : observers_) o->update();` while some `update()` calls `subject.subscribe(...)`.
- `push_back` may reallocate the vector; the range-for keeps using the old `begin`/`end` iterators: undefined behaviour (ASan: heap-use-after-free, practice Q3).
- Even without reallocation, whether the new observer is called in this round depends on capacity: an unstable rule.
- Fix: iterate over a snapshot copy, or defer subscriptions until the notification ends.

#### Edge Case 4: Notifying while holding the subject's lock
- `notify()` holds the subject's `std::mutex` while calling observers; an observer that unsubscribes itself re-locks it in the same thread: undefined behaviour, a hang with glibc.
- `std::recursive_mutex` hides the hang but brings back Edge Case 3. Fix: snapshot under the lock, call outside it. The full deadlock analysis is in Concurrency, topic 02.

#### Edge Case 5: A copy of the singleton
- If copy is not deleted, `auto cfg = Config::instance();` deduces `Config` (auto drops the reference) and silently copies the singleton; writes go to the copy (practice Q5).
- Fix: delete copy construction and assignment, so the `auto` line fails to compile; write `auto& cfg = Config::instance();`.

#### Edge Case 6: Lazy proxy without synchronization
- `Image& get() { if (!img_) img_ = std::make_unique<Image>(path_); return *img_; }` is fine single-threaded.
- Two threads making the first call race on `img_`: both may load, one `unique_ptr` assignment destroys an object the other thread is using. It is a data race, so undefined behaviour.
- Fix: `std::call_once` with a `std::once_flag` member, or a function-local static if one instance per process is enough. Double-checked locking with a plain pointer is wrong; it needs an atomic with acquire/release (Concurrency, topic 06).

#### Edge Case 7: Commands that outlive their receiver
- `struct Save : Command { Document& doc_; ... };` pushed into a queue that is drained later.
- If the document is closed (destroyed) before the queue runs, `execute()` uses a dangling reference.
- Same problem with `std::function` commands that capture `[&doc]` or `[this]`.
- Fix options: the queue's lifetime is nested inside the receiver's (document owns its queue); capture `std::weak_ptr<Document>` and skip if expired; or capture `shared_ptr` if the command should keep the document alive.

#### Edge Case 8: Undo state captured at the wrong time
- A `SetFont` command that stores "previous font" in its constructor records the font at creation time.
- If other commands run between creation and `execute()`, `undo()` restores a stale value.
- Rule: capture undo information inside `execute()`, immediately before changing the receiver (practice Q8).

#### Edge Case 9: Self-registering factories that never register
- Pattern: each `circle.cpp` has `static bool reg = Factory::add("circle", ...);`.
- Two failure modes:
  - the factory's map is a global in another translation unit and may not be constructed yet (static initialization order fiasco); fix: function-local static map,
  - the object file is in a static library and nothing references it, so the linker never pulls it in and the registration code never runs.
- Prefer explicit registration in `main` or an init function, which is also easier to test.

### CODE_EXAMPLES: Practical Demonstrations

#### Example 1: Strategy three ways
- Runtime interface, compile-time policy and `std::function` solve the same problem with different binding times.
```cpp
#include <functional>
#include <iostream>
#include <memory>
#include <string>
#include <utility>

// 1. Runtime strategy: interface + owning pointer
struct Formatter {
    virtual ~Formatter() = default;
    virtual std::string format(const std::string& s) const = 0;
};
struct Plain : Formatter {
    std::string format(const std::string& s) const override { return s; }
};
struct Quoted : Formatter {
    std::string format(const std::string& s) const override { return '"' + s + '"'; }
};
class Logger {
    std::unique_ptr<Formatter> f_;
public:
    explicit Logger(std::unique_ptr<Formatter> f) : f_(std::move(f)) {}
    void set(std::unique_ptr<Formatter> f) { f_ = std::move(f); }   // swap at run time
    void log(const std::string& s) const { std::cout << f_->format(s) << '\n'; }
};

// 2. Compile-time strategy: a policy type, no virtual call
struct Bracketed {
    std::string format(const std::string& s) const { return "[" + s + "]"; }
};
template <class Policy>
struct StaticLogger {
    Policy p;
    void log(const std::string& s) const { std::cout << p.format(s) << '\n'; }
};

// 3. Callable strategy: any lambda works, no interface class
struct FnLogger {
    std::function<std::string(const std::string&)> fmt;
    void log(const std::string& s) const { std::cout << fmt(s) << '\n'; }
};

int main() {
    Logger a(std::make_unique<Plain>());
    a.log("start");
    a.set(std::make_unique<Quoted>());
    a.log("start");
    StaticLogger<Bracketed>{}.log("start");
    FnLogger f{[](const std::string& s) { return s + "!"; }};
    f.log("start");
}
```
- Output:
```
start
"start"
[start]
start!
```
- `StaticLogger<Bracketed>` cannot switch to another policy later: that would be a different type.

#### Example 2: Registry factory returning unique_ptr
- New shapes register a creator; `create` never changes (Open/Closed). The caller decides whether to share.
```cpp
#include <functional>
#include <iostream>
#include <map>
#include <memory>
#include <string>
#include <utility>

struct Shape {
    virtual ~Shape() = default;
    virtual std::string name() const = 0;
};
struct Circle : Shape { std::string name() const override { return "circle"; } };
struct Square : Shape { std::string name() const override { return "square"; } };

class ShapeFactory {
public:
    using Creator = std::function<std::unique_ptr<Shape>()>;
    void add(std::string key, Creator c) { reg_[std::move(key)] = std::move(c); }
    std::unique_ptr<Shape> create(const std::string& key) const {
        auto it = reg_.find(key);
        return it == reg_.end() ? nullptr : it->second();   // documented: unknown -> null
    }
private:
    std::map<std::string, Creator> reg_;
};

int main() {
    ShapeFactory f;
    f.add("circle", [] { return std::make_unique<Circle>(); });
    f.add("square", [] { return std::make_unique<Square>(); });
    for (const char* key : {"circle", "hexagon"}) {
        auto shape = f.create(key);
        std::cout << key << ": " << (shape ? shape->name() : "unknown") << '\n';
    }
    std::shared_ptr<Shape> shared = f.create("square");    // unique_ptr -> shared_ptr
    std::cout << shared->name() << " use_count " << shared.use_count() << '\n';
}
```
- Output:
```
circle: circle
hexagon: unknown
square use_count 1
```
- The lambda's `unique_ptr<Circle>` converts to the `std::function`'s `unique_ptr<Shape>` return type.

#### Example 3: Observer with weak_ptr, snapshot and re-entrant subscribe
- The subject never owns observers, prunes expired ones, and calls them with no lock held, so a callback can subscribe or unsubscribe safely.
```cpp
#include <iostream>
#include <memory>
#include <mutex>
#include <string>
#include <utility>
#include <vector>

struct Listener {
    virtual ~Listener() = default;
    virtual void on_value(double v) = 0;
};

class Sensor {
    std::mutex m_;
    std::vector<std::weak_ptr<Listener>> subs_;
public:
    void subscribe(const std::shared_ptr<Listener>& l) {
        std::lock_guard<std::mutex> g(m_);
        subs_.push_back(l);
    }
    void publish(double v) {
        std::vector<std::shared_ptr<Listener>> live;
        {
            std::lock_guard<std::mutex> g(m_);
            std::erase_if(subs_, [](const auto& w) { return w.expired(); });  // C++20
            for (auto& w : subs_)
                if (auto sp = w.lock()) live.push_back(std::move(sp));
        }                                        // lock released here
        for (auto& l : live) l->on_value(v);     // callbacks run without the lock
    }
};

struct Display : Listener {
    std::string id;
    explicit Display(std::string i) : id(std::move(i)) {}
    void on_value(double v) override { std::cout << id << " shows " << v << '\n'; }
};

struct Spawner : Listener {                      // subscribes from inside a callback
    Sensor& s;
    std::shared_ptr<Listener> late;
    explicit Spawner(Sensor& s) : s(s) {}
    void on_value(double) override {
        if (!late) s.subscribe(late = std::make_shared<Display>("late"));   // no deadlock
    }
};

int main() {
    Sensor sensor;
    auto a = std::make_shared<Display>("a");
    auto spawner = std::make_shared<Spawner>(sensor);
    sensor.subscribe(a);
    sensor.subscribe(spawner);
    {
        auto temp = std::make_shared<Display>("temp");
        sensor.subscribe(temp);
    }                                            // temp destroyed, entry expires
    sensor.publish(1.5);   // "late" is added during this round, called next round
    sensor.publish(2.5);
}
```
- Output:
```
a shows 1.5
a shows 2.5
late shows 2.5
```
- The expired `temp` entry is pruned during the first `publish` and never called; `late`, added during round one, is first called in round two.
- The snapshot holds `shared_ptr`s, so no observer can be destroyed in the middle of its own callback.
- `weak_ptr` itself (`lock()`, `expired()`, why the control block outlives the object) is covered in Memory and Ownership, topic 09.

#### Example 4: Decorator stack held through the interface
- Each decorator IS-A `Renderer` and HAS-A `unique_ptr<Renderer>`; one variable of the interface type is re-assigned per layer.
```cpp
#include <iostream>
#include <memory>
#include <string>
#include <utility>

struct Renderer {
    virtual ~Renderer() = default;
    virtual std::string draw(const std::string& text) = 0;
};

struct Plain : Renderer {
    std::string draw(const std::string& t) override { return t; }
};

class Decorator : public Renderer {            // IS-A Renderer, HAS-A Renderer
protected:
    std::unique_ptr<Renderer> inner_;
public:
    explicit Decorator(std::unique_ptr<Renderer> r) : inner_(std::move(r)) {}
};

struct Bold : Decorator {
    using Decorator::Decorator;
    std::string draw(const std::string& t) override {
        return "<b>" + inner_->draw(t) + "</b>";
    }
};

struct Framed : Decorator {
    using Decorator::Decorator;
    std::string draw(const std::string& t) override {
        return "[" + inner_->draw(t) + "]";
    }
};

int main() {
    std::unique_ptr<Renderer> r = std::make_unique<Plain>();
    r = std::make_unique<Bold>(std::move(r));     // variable type stays Renderer
    r = std::make_unique<Framed>(std::move(r));
    std::cout << r->draw("hi") << '\n';
}
```
- Output:
```
[<b>hi</b>]
```
- `Framed` is outermost, so the brackets wrap the bold tags; order is semantics (practice Q11).
- A Proxy has the same structure but controls access instead of adding behaviour: a lazy proxy creates `Plain` on the first `draw` (practice Q10; thread safety in Edge Case 6).

#### Example 5: State machine: state classes that return the next state, and an enum table
- The handler returns the next state; the context swaps only after the handler has returned, so no state object is destroyed while running.
- The same machine as an `enum class` transition table needs no heap at all.
```cpp
#include <array>
#include <iostream>
#include <memory>
#include <utility>

enum class Event { Open, Close, Lock, Unlock };

struct DoorState {
    virtual ~DoorState() = default;
    virtual const char* name() const = 0;
    virtual std::unique_ptr<DoorState> on(Event e) = 0;   // nullptr: stay
};
struct Opened : DoorState {
    const char* name() const override { return "opened"; }
    std::unique_ptr<DoorState> on(Event e) override;
};
struct Locked : DoorState {
    const char* name() const override { return "locked"; }
    std::unique_ptr<DoorState> on(Event e) override;
};
struct Closed : DoorState {
    const char* name() const override { return "closed"; }
    std::unique_ptr<DoorState> on(Event e) override {
        if (e == Event::Open) return std::make_unique<Opened>();
        if (e == Event::Lock) return std::make_unique<Locked>();
        return nullptr;
    }
};
std::unique_ptr<DoorState> Opened::on(Event e) {
    return e == Event::Close ? std::make_unique<Closed>() : nullptr;
}
std::unique_ptr<DoorState> Locked::on(Event e) {
    return e == Event::Unlock ? std::make_unique<Closed>() : nullptr;
}

class Door {
    std::unique_ptr<DoorState> state_ = std::make_unique<Closed>();
public:
    void handle(Event e) {
        auto next = state_->on(e);           // current state finishes first
        if (next) state_ = std::move(next);  // then it is replaced
    }
    const char* state() const { return state_->name(); }
};

// Same machine as data: rows = state, columns = event
enum class S { Closed, Opened, Locked };
constexpr const char* kName[] = {"closed", "opened", "locked"};
constexpr std::array<std::array<S, 4>, 3> kNext{{
    //  Open       Close      Lock       Unlock
    {{S::Opened, S::Closed, S::Locked, S::Closed}},   // Closed
    {{S::Opened, S::Closed, S::Opened, S::Opened}},   // Opened
    {{S::Locked, S::Locked, S::Locked, S::Closed}},   // Locked
}};

int main() {
    Door d;
    S s = S::Closed;
    for (Event e : {Event::Lock, Event::Open, Event::Unlock, Event::Open}) {
        d.handle(e);
        s = kNext[static_cast<int>(s)][static_cast<int>(e)];
        std::cout << d.state() << ' ' << kName[static_cast<int>(s)] << '\n';
    }
}
```
- Output:
```
locked locked
locked locked
closed closed
opened opened
```
- "Open" while locked is ignored by both versions: the class version returns `nullptr`, the table maps the state to itself.
- The table makes every transition reviewable; the class version scales better when each state has a lot of behaviour.

#### Example 6: Command with undo stack
- Commands store the receiver and arguments; undo data is captured in `execute()`, not in the constructor.
```cpp
#include <iostream>
#include <memory>
#include <string>
#include <utility>
#include <vector>

struct Document { std::string text; };     // receiver: owns the real state

struct Command {
    virtual ~Command() = default;
    virtual void execute() = 0;
    virtual void undo() = 0;
};

class Append : public Command {
    Document& doc_;
    std::string s_;
    std::size_t at_ = 0;                   // undo data, captured at execute time
public:
    Append(Document& d, std::string s) : doc_(d), s_(std::move(s)) {}
    void execute() override { at_ = doc_.text.size(); doc_.text += s_; }
    void undo() override { doc_.text.erase(at_, s_.size()); }
};

class Editor {                             // invoker: never knows what a command does
    std::vector<std::unique_ptr<Command>> done_;
public:
    void run(std::unique_ptr<Command> c) { c->execute(); done_.push_back(std::move(c)); }
    void undo() {
        if (done_.empty()) return;
        done_.back()->undo();
        done_.pop_back();
    }
};

int main() {
    Document doc;
    Editor ed;
    for (const char* s : {"Hello", ", world", "!"})
        ed.run(std::make_unique<Append>(doc, s));
    std::cout << doc.text << '\n';
    ed.undo();
    ed.undo();
    ed.run(std::make_unique<Append>(doc, " again"));
    std::cout << doc.text << '\n';
}
```
- Output:
```
Hello, world!
Hello again
```
- `Document& doc_` makes the rule explicit: the document must outlive the editor's history (Edge Case 7).
- For fire-and-forget work without undo, `std::vector<std::function<void()>>` is enough.

#### Example 7: Type erasure: polymorphism with value semantics
- `Drawable` accepts any type with a `draw()` member, no common base class. Copies are real copies.
```cpp
#include <iostream>
#include <memory>
#include <string>
#include <utility>
#include <vector>

class Drawable {
    struct Concept {                           // internal interface
        virtual ~Concept() = default;
        virtual void draw() const = 0;
        virtual std::unique_ptr<Concept> clone() const = 0;
    };
    template <class T>
    struct Model : Concept {                   // wraps any T with draw()
        T obj;
        explicit Model(T t) : obj(std::move(t)) {}
        void draw() const override { obj.draw(); }
        std::unique_ptr<Concept> clone() const override {
            return std::make_unique<Model>(*this);
        }
    };
    std::unique_ptr<Concept> p_;
public:
    template <class T>
    Drawable(T t) : p_(std::make_unique<Model<T>>(std::move(t))) {}
    Drawable(const Drawable& o) : p_(o.p_->clone()) {}
    Drawable(Drawable&&) noexcept = default;
    Drawable& operator=(Drawable o) noexcept { p_ = std::move(o.p_); return *this; }
    void draw() const { p_->draw(); }
};

struct Label {                                 // knows nothing about Drawable
    std::string text;
    void draw() const { std::cout << "label " << text << '\n'; }
};
struct Icon { int id; void draw() const { std::cout << "icon " << id << '\n'; } };

int main() {
    std::vector<Drawable> scene{Label{"title"}, Icon{7}};
    Drawable copy = scene[0];                  // deep copy through clone()
    scene[0] = Icon{8};                        // replaces the element, copy unaffected
    for (const auto& d : scene) d.draw();
    copy.draw();
}
```
- Output:
```
icon 8
icon 7
label title
```
- `Label` and `Icon` never inherit from anything; a new drawable type needs no change to `Drawable`.
- One by-value `operator=` serves both copy and move assignment (copy-and-swap style).
- `std::function` is the same technique for "callable with this signature"; `std::any` for "any copyable type". Production versions add a small buffer to avoid the heap allocation for small models.
- Visitor vs `std::variant` in code: topic 13, Example 2 (and STL and Templates, topic 04, for `std::visit` mechanics).

### QUICK_REFERENCE: Cheat Sheet

#### Pattern to modern C++ form
| Pattern | Classic form | Modern C++ alternative |
|---|---|---|
| Strategy | Interface + `unique_ptr` member | Template policy (compile time), `std::function` (run time) |
| Command | Command classes in a queue | `std::function<void()>`, `std::move_only_function<void()>` (C++23) |
| Observer | `vector<Observer*>` | `vector<weak_ptr<Observer>>` + snapshot, or RAII subscription tokens |
| State | State class hierarchy | `enum class` + table, `std::variant` + `std::visit` |
| Visitor | `accept` / `visit` double dispatch | `std::variant` + `std::visit` (closed set) |
| Template Method | Virtual steps | NVI (private virtuals), CRTP for compile time |
| Factory | `create()` returning `Base*` | Return `std::unique_ptr<Base>`; registry of `std::function` creators |
| Builder | Builder class | Options struct + designated initializers (C++20) |
| Singleton | Static pointer + lock | Function-local static (C++11), or better: pass a reference |
| Prototype | `virtual clone()` | Type-erased value class whose copy constructor clones |

#### Ownership defaults
| Relationship | Store as |
|---|---|
| Context owns its strategy / decorator owns wrapped object | `std::unique_ptr<Interface>` |
| Subject knows observers it does not own | `std::weak_ptr<Observer>` (or non-owning + guaranteed detach) |
| Command uses a receiver that outlives the queue | `Receiver&` |
| Command may outlive the receiver | `std::weak_ptr<Receiver>`, check before use |
| Factory output | `std::unique_ptr<Product>` |

#### Interview one-liners
| Question | Answer |
|---|---|
| Strategy vs State? | Strategy chosen from outside; State changes itself on events |
| Strategy vs Template Method? | Composition (swappable object) vs inheritance (virtual steps in a fixed skeleton) |
| Decorator vs Proxy? | Same shape; Decorator adds behaviour and stacks, Proxy controls access |
| Adapter vs Facade? | Adapter converts one interface to another; Facade simplifies a subsystem |
| Factory vs Abstract Factory? | One product by key vs a family of matching products |
| Why `unique_ptr` from a factory? | Sole ownership, zero overhead, converts to `shared_ptr` |
| Is a Meyers singleton thread-safe? | Construction yes (C++11), use no |
| Why avoid singletons? | Hidden dependency, global state, untestable, fixed lifetime |
| Observer lifetime fix? | `weak_ptr` + `lock()`, or RAII subscription |
| Notify under the lock? | No: snapshot under the lock, call outside |
| Visitor vs `std::variant`? | Both: easy new operations, hard new types; variant needs no hierarchy or heap |
| What is NVI? | Public non-virtual skeleton, private virtual steps |
| Template strategy cost? | No run-time switch, one type per choice; enables inlining |
| What is type erasure? | Value-semantic polymorphism: concept/model hidden behind a regular class |
