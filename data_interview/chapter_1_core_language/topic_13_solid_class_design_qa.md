## TOPIC: SOLID and Class Design

### INTERVIEW_QA: Interview Questions with Detailed Answers

#### Q1: What is SOLID really about, and what is its cost in C++?
**Difficulty:** #beginner
**Category:** #design #solid
**Concepts:** #coupling #cohesion #abstraction_cost

**Answer:**
SOLID is about controlling dependencies so that likely changes stay local: focused classes (S), extension without editing (O), safe substitution (L), small interfaces (I) and dependencies pointing at abstractions (D). In C++ each abstraction has a price: virtual calls that block inlining, heap-allocated implementations, more types and files, and longer compile times for template-based designs.

**Explanation:**
- The five principles reinforce each other: SRP gives focused units, OCP and DIP decide how they connect, LSP and ISP keep the abstractions honest.
- A good answer names the axis of change the design protects ("new data sources are added every quarter").
- ❌ Common wrong answer: "SOLID means every class gets an interface." That multiplies indirection without protecting anything.
- ✅ What a strong answer adds: in performance-critical code apply SOLID at module boundaries, and keep hot loops concrete (templates, `final`, value types).

**Key takeaway:** SOLID manages change; apply it where change is expected and pay its cost knowingly.

---

#### Q2: What does "a class should have one reason to change" mean? How do you know you have split too far?
**Difficulty:** #beginner
**Category:** #design #srp
**Concepts:** #single_responsibility #cohesion

**Answer:**
A reason to change is a source of requirements: a business rule, an output format, a storage technology, a protocol. A class with one reason to change is edited for one kind of request only. You have split too far when several classes always change together for the same request, or when understanding one behaviour requires opening many tiny classes.

**Explanation:**
- Example: report content, report layout and report delivery change for different reasons, so `ReportBuilder`, `Formatter` and `Output` are separate.
- SRP is not "one method per class"; a cohesive class can have many methods that all serve one purpose.
- In C++, focused classes also mean fewer `#include`s, shorter rebuilds, and invariants small enough to protect with one mutex.
- Caveat: splitting shared data across classes with separate mutexes can create invariants that span two locks.
- ❌ Common wrong answer: "A class should do only one thing." Too vague, and leads to anemic one-function classes.
- ✅ What a strong answer adds: the opposite smell, shotgun surgery (one change touches many classes), is evidence of wrong boundaries too.

**Key takeaway:** Split by who or what asks for changes, not by counting methods.

---

#### Q3: How do you achieve the Open/Closed Principle in C++? Is a `switch` on an enum always a violation?
**Difficulty:** #intermediate
**Category:** #design #ocp
**Concepts:** #virtual #templates #variant #registry

**Answer:**
Make the expected kind of extension a matter of adding code: a new derived class (virtual functions), a new type that satisfies a concept (templates), a new callable (`std::function`), a new creator in a registry, or a new visitor over a `std::variant`. A `switch` over a truly fixed set is fine; it is a violation when the set grows and the same `switch` is repeated in many places.

**Explanation:**
- Virtual functions keep the set of types open and operations closed; `std::variant` keeps operations open and types closed. Choose by which axis changes.
- With `enum class` + `switch`, `-Wswitch` warns about unhandled enumerators (if there is no `default`), which makes a closed set safe to extend.
- OCP does not forbid editing code for bug fixes or refactoring.
- ❌ Common wrong answer: "OCP means never modify a class once written."
- ✅ What a strong answer adds: no design is closed against every change; you choose the axis based on the domain's history.

**Key takeaway:** Decide which axis is open; virtual for new types, variant or visitors for new operations.

---

#### Q4: State the Liskov Substitution Principle precisely. Why does `Penguin::fly()` throwing violate it?
**Difficulty:** #intermediate
**Category:** #design #lsp
**Concepts:** #contracts #preconditions #postconditions

**Answer:**
Code that works with a base type must keep working, without changes, with any derived type. Concretely: an override must not strengthen preconditions, must not weaken postconditions, must keep the base invariants, and must not introduce failures callers were not told about. `Bird::fly()` promises that any bird can fly; `Penguin::fly()` throwing adds the precondition "not a penguin", so every caller of `Bird::fly()` must now special-case penguins.

**Explanation:**
- The fix is in the hierarchy, not in the override: `Bird` without `fly()`, `FlyingBird : Bird` with `fly()`. A function that needs flight takes `FlyingBird&`, and passing a penguin becomes a compile error.
- Other violations: an override that silently does nothing, one that loses data (practice Q11), one that changes unrelated state (`Square::set_width` changing the height).
- The source example also deleted a `Penguin` through `Bird*` with no virtual destructor: undefined behaviour (topic 05).
- ❌ Common wrong answer: "LSP means the derived class must override every function." Syntax is not the issue; behaviour is.
- ✅ What a strong answer adds: test every derived class against the base class test suite, so contract violations show up as failing tests.

**Key takeaway:** Inheritance is a promise of behavioural compatibility, not a code reuse mechanism.

---

#### Q5: Is a `Square` a `Rectangle`?
**Difficulty:** #intermediate
**Category:** #design #lsp
**Concepts:** #square_rectangle #mutability #invariants

**Answer:**
Mathematically yes, as mutable classes no. `Rectangle` promises that `set_width` changes only the width; `Square` must change both to keep its own invariant, so code that sets width 5 and height 4 on a `Rectangle&` gets area 16 instead of 20. For immutable values the problem disappears, because there are no setters whose contract `Square` could break.

**Explanation:**
- The conflict is between the derived invariant (equal sides) and the base postcondition (independent sides).
- Designs that work:
  - siblings: `Rectangle` and `Square` both implement `Shape` (area, draw), no inheritance between them,
  - immutable types: `Rectangle with_width(int) const` returns a new object, which may legitimately be a non-square rectangle.
- The same pattern appears in real code: `ReadOnlyList : List`, `BoundedQueue : Queue`, `CachedStore : Store` whose writes are delayed.
- ❌ Common wrong answer: "Yes, because every square is a rectangle." IS-A in the domain does not imply substitutability of mutable objects.
- ✅ What a strong answer adds: LSP depends on the operations offered, not on the nouns; adding a mutating method to a base can retroactively break existing subclasses.

**Key takeaway:** Substitutability depends on the base's operations; mutating setters break `Square : Rectangle`.

---

#### Q6: Which parts of LSP does the C++ compiler enforce for virtual functions?
**Difficulty:** #advanced
**Category:** #design #lsp #language
**Concepts:** #override #covariant_return #noexcept

**Answer:**
Signatures (with `override`), return types (identical, or covariant pointers and references to classes), and exception specifications (an override of a `noexcept` function must be `noexcept`). It does not check semantics: preconditions, postconditions, side effects or performance.

**Explanation:**
- `override` makes a mismatched signature (wrong `const`, wrong parameter type) a compile error instead of a silent new function.
- Covariance: `Shape* clone()` may be overridden as `Circle* clone()`; `std::unique_ptr<Circle>` is not covariant with `std::unique_ptr<Shape>` ("invalid covariant return type", topic 05).
- `noexcept`: base `noexcept`, override without it: "looser exception specification" (topic 05). The reverse is allowed.
- Access is not part of the contract check: an override may be private even if the base function is public (calls through the base still work); this is legal but surprising.
- Default arguments are taken from the static type, not the override (topic 05).
- ❌ Common wrong answer: "If it compiles with `override`, the class is substitutable."
- ✅ What a strong answer adds: C++26 contracts (P2900, `pre`, `post`) make preconditions and postconditions checkable, but not on virtual functions in this first version (a `pre`/`post` on a virtual function is ill-formed; virtual-function contracts are left to a follow-up proposal). Put them on the public non-virtual NVI wrapper, or use assertions and documentation.

**Key takeaway:** The compiler checks the shape of the override; you own its behaviour.

---

#### Q7: What is the Interface Segregation Principle, and how does it apply to templates?
**Difficulty:** #intermediate
**Category:** #design #isp
**Concepts:** #role_interfaces #concepts #fat_interface

**Answer:**
Clients should depend only on operations they use. A fat interface forces implementers to write stubs that throw or do nothing (which then break LSP) and forces clients to recompile when unrelated methods change. Split interfaces by role (`Readable`, `Writable`). For templates, constrain on exactly the operations the function calls, with a C++20 concept.

**Explanation:**
- A class can implement several role interfaces; a function asks for the smallest one: `void dump(Readable&)`.
- Concepts are ISP at compile time: `template <class T> concept HasRead = requires(T t) { t.read(); };` admits any type with `read()`, including types with no base class.
- Over-segregation (one interface per method) makes wiring verbose; group operations that are always used together.
- ❌ Common wrong answer: "Throw `not_implemented` for operations a class does not support." That is the symptom ISP exists to remove.
- ✅ What a strong answer adds: ISP also reduces build coupling in C++: a header with a small interface pulls fewer includes into every client.

**Key takeaway:** Many small role interfaces (or precise concepts) beat one large interface with stubs.

---

#### Q8: Explain the Dependency Inversion Principle. How is it different from dependency injection?
**Difficulty:** #intermediate
**Category:** #design #dip
**Concepts:** #dependency_inversion #dependency_injection #composition_root

**Answer:**
DIP is a principle: high-level policy should not depend on low-level details; both depend on an abstraction that the high-level side defines. Dependency injection is a technique to achieve it: the object receives its dependencies (usually through its constructor) instead of creating them. The concrete objects are created and wired in one place, the composition root (often `main`).

**Explanation:**
- "Inversion": without DIP the policy module includes the detail's header; with DIP the detail module includes the abstraction's header, which belongs to the policy side.
- A class that calls `new PostgresClient` or `Logger::instance()` inside its methods violates DIP even if `PostgresClient` implements an interface.
- C++ needs no framework: a constructor parameter is injection.
- ❌ Common wrong answer: "DIP means using interfaces." An interface owned by the detail module, mirroring its API, inverts nothing.
- ✅ What a strong answer adds: the abstraction should be shaped by what the high-level code needs (`Store::save(Report)`), not by what the low-level library offers (`execute_sql(string)`).

**Key takeaway:** DIP decides the direction of dependencies; DI is how you pass the concrete object in.

---

#### Q9: What are the ways to inject a dependency in C++, and how do you choose?
**Difficulty:** #intermediate
**Category:** #design #dip #ownership
**Concepts:** #unique_ptr #reference_member #template_injection #std_function

**Answer:**
By owning pointer (`std::unique_ptr<I>` constructor parameter), by reference (`I&`, caller owns and guarantees lifetime), by `std::shared_ptr<I>` (genuinely shared), as a template parameter (compile-time choice, zero overhead), or as a `std::function` (single operation). Choose by ownership first, then by whether the choice is made at compile time or run time.

**Explanation:**
```cpp
#include <functional>
#include <iostream>
#include <memory>
#include <utility>

struct Store {
    virtual ~Store() = default;
    virtual void save(int v) = 0;
};
struct PrintStore : Store {
    void save(int v) override { std::cout << "saved " << v << '\n'; }
};

class OwningService {                          // owns its dependency
    std::unique_ptr<Store> s_;
public:
    explicit OwningService(std::unique_ptr<Store> s) : s_(std::move(s)) {}
    void run() { s_->save(1); }
};

class BorrowingService {                       // dependency must outlive it
    Store& s_;
public:
    explicit BorrowingService(Store& s) : s_(s) {}
    void run() { s_.save(2); }
};

template <class S>                             // compile-time choice
class StaticService {
    S s_;
public:
    void run() { s_.save(3); }
};

class HookService {                            // one operation as a callable
    std::function<void(int)> save_;
public:
    explicit HookService(std::function<void(int)> f) : save_(std::move(f)) {}
    void run() { save_(4); }
};

int main() {
    OwningService a(std::make_unique<PrintStore>());
    PrintStore shared;
    BorrowingService b(shared);
    StaticService<PrintStore> c;
    HookService d([](int v) { std::cout << "hook " << v << '\n'; });
    a.run();
    b.run();
    c.run();
    d.run();
}
```
- Output:
```
saved 1
saved 2
saved 3
hook 4
```
- Reference members make the class non-assignable and require a lifetime guarantee; reject temporaries (practice Q5 shows the dangling case).
- Avoid setter injection: the object exists in a half-wired state.
- ❌ Common wrong answer: "Always use `shared_ptr` for injected dependencies." It hides who owns what and adds atomic refcounting.
- ✅ What a strong answer adds: a template parameter can be combined with a concept (`template <StoreLike S>`) to give readable errors and still allow fakes in tests.

**Key takeaway:** Ownership decides `unique_ptr` vs reference vs `shared_ptr`; binding time decides virtual vs template.

---

#### Q10: How do you make C++ code testable without a mocking framework?
**Difficulty:** #intermediate
**Category:** #design #testing
**Concepts:** #test_doubles #seams #dependency_injection

**Answer:**
Create seams where a test can substitute behaviour: inject interfaces and pass a hand-written fake, inject a template parameter and instantiate the class with a fake type, or inject `std::function` hooks for things like time and randomness. Remove hidden dependencies (globals, singletons, `std::chrono::system_clock::now()` called inside logic).

**Explanation:**
- Fakes are small classes: `struct FakeClock : Clock { int h; int hour() const override { return h; } };`.
- Template seams cost nothing at run time; the test compiles `Alarm<FakeClock>` while production uses `Alarm<SystemClock>`.
- Link-time seams (linking a fake implementation of the same functions) work for C APIs and legacy code but are invisible in the source.
- Global state shared between tests makes results depend on test order (practice Q9).
- ❌ Common wrong answer: "Make everything virtual so it can be mocked." Seams are needed only at boundaries (I/O, time, network, hardware).
- ✅ What a strong answer adds: pure functions (input in, result out) need no seams at all; move logic into them and keep I/O at the edges.

**Key takeaway:** Testability comes from explicit dependencies; fakes are just another implementation.

---

#### Q11: What does "composition over inheritance" mean, and when is inheritance still right?
**Difficulty:** #beginner
**Category:** #design #class_design
**Concepts:** #composition #inheritance #fragile_base_class

**Answer:**
Reuse code by holding objects as members and forwarding to them, not by deriving from them. Public inheritance couples the derived class to the base's internals and exposes the entire base interface. Inheritance is right when the derived type is substitutable for the base (LSP holds) and is used through the base interface; for pure reuse, compose.

**Explanation:**
- Composition exposes only what you forward, lets you swap the implementation (`vector` to `deque`) without touching clients, and avoids the fragile base class problem.
- Interface inheritance (from an abstract class with no data) is cheap coupling; implementation inheritance (from a concrete class) is the expensive kind.
- Decorator and Strategy (topic 12) are composition-based replacements for subclass hierarchies.
- ❌ Common wrong answer: "Inheritance is for code reuse." That is precisely the use that composition handles better.
- ✅ What a strong answer adds: "inherit the interface, compose the implementation" as a combined rule.

**Key takeaway:** Inherit to be substitutable; compose to reuse.

---

#### Q12: Why should you not publicly inherit from `std::vector` or other standard containers?
**Difficulty:** #intermediate
**Category:** #design #class_design
**Concepts:** #non_virtual_destructor #invariants #standard_containers

**Answer:**
Three reasons: the whole container interface becomes part of your class, so any code can break your invariants (`insert` at the bottom of a stack); the derived object converts implicitly to the container type, so generic helpers can modify it behind your back; and the container's destructor is not virtual, so deleting through a base pointer is undefined behaviour.

**Explanation:**
- Practice Q7: a helper taking `std::vector<int>&` inserts a sentinel at the bottom of a `Stack`, and the pop order becomes `3 2 1 99`.
- Standard containers are designed as value types, not polymorphic bases.
- `std::stack`, `std::queue` and `std::priority_queue` are container adapters: they compose an underlying container (the protected member `c`), exactly the recommended design.
- Private inheritance plus `using std::vector<int>::size;` is an acceptable compact alternative when you want to expose a few members.
- ❌ Common wrong answer: "It's fine as long as you add no data members." The invariant and interface problems remain.
- ✅ What a strong answer adds: free functions operating on a container (`push_unique(std::vector<int>&, int)`) are often better than a wrapper class at all.

**Key takeaway:** Standard containers are members, not bases.

---

#### Q13: What rules should a polymorphic interface class follow?
**Difficulty:** #intermediate
**Category:** #design #class_design
**Concepts:** #virtual_destructor #slicing #override #final

**Answer:**
Public virtual destructor if objects are deleted through the base (protected non-virtual if they never are); copy and move disabled or protected to prevent slicing (with `clone()` if polymorphic copies are needed); no data members in a pure interface; `override` on every override and `final` where further overriding is wrong; and preferably NVI when the interface has invariants to enforce.

**Explanation:**
```cpp
#include <iostream>
#include <memory>

class Codec {                                  // interface type, not a value type
public:
    virtual ~Codec() = default;
    Codec(const Codec&) = delete;              // no slicing copies
    Codec& operator=(const Codec&) = delete;
    virtual int encode(int v) const = 0;
protected:
    Codec() = default;
};

class Doubler final : public Codec {           // leaf: cannot be derived further
public:
    int encode(int v) const override { return v * 2; }
};

int main() {
    std::unique_ptr<Codec> c = std::make_unique<Doubler>();
    std::cout << c->encode(21) << '\n';
    // Codec copy = *c;                        // error: abstract type (copy deleted too)
}
```
- Output: `42`.
- Mechanics behind these rules (non-virtual delete UB, slicing, clone, devirtualization through `final`) are in topic 05; special member rules are in Memory and Ownership, topic 02.
- ❌ Common wrong answer: "Every class should have a virtual destructor." Value types and `final` classes not used polymorphically do not need one; adding it adds a vptr.
- ✅ What a strong answer adds: keep interface types and value types separate; a class that is both copyable and polymorphic invites slicing.

**Key takeaway:** Interfaces: virtual (or protected) destructor, no copying, no data, `override`/`final`.

---

#### Q14: What is the pimpl idiom good for from a design point of view, and what does it cost?
**Difficulty:** #intermediate
**Category:** #design #class_design
**Concepts:** #pimpl #compile_firewall #abi_stability

**Answer:**
Pimpl moves all private members into an `Impl` struct defined in the `.cpp`, leaving only a `std::unique_ptr<Impl>` in the header. Benefits: changes to private details recompile one file (compile firewall), the class layout seen by clients never changes (stable ABI for shared libraries), and heavy headers stay out of the public header. Costs: a heap allocation per object, an extra indirection per access, no inlining of private parts, and boilerplate.

**Explanation:**
- The destructor and move operations must be defined in the `.cpp` where `Impl` is complete (mechanics: Memory and Ownership, topic 06).
- Constness is shallow through the pointer: a `const` member function can modify `p_->x` (practice Q6). Use const accessors or `std::experimental::propagate_const`.
- Copying needs an explicit deep-copy constructor if the class should be copyable.
- Pimpl vs abstract interface + factory: pimpl keeps value semantics and a single implementation; an interface allows multiple implementations but forces pointers.
- ❌ Common wrong answer: "Pimpl is for hiding code from users." Hiding is a side effect; the main value is build time and binary compatibility.
- ✅ What a strong answer adds: in hot paths the extra indirection and lost inlining matter; pimpl suits coarse-grained objects (a connection, a document), not small values.

**Key takeaway:** Pimpl trades one allocation and one indirection for a compile firewall and a stable ABI.

---

#### Q15: What is the Law of Demeter, and when is a method chain not a violation?
**Difficulty:** #beginner
**Category:** #design #coupling
**Concepts:** #law_of_demeter #encapsulation

**Answer:**
A method should talk only to its close collaborators: its own members, its parameters, objects it creates. Navigating chains like `order.customer().address().city()` couples the caller to the internal structure of three other classes. Chains are fine when each call returns a value of the same abstraction (fluent builders, `std::string` operations, range pipelines), because no foreign object graph is being navigated.

**Explanation:**
- Fix: ask the direct collaborator (`order.shipping_city()`), or pass in the value the function actually needs.
- Benefit: classes can restructure their internals without breaking distant callers; tests need fewer nested fakes.
- Cost of applying it blindly: wrapper methods that only forward (`order.customer_address_city()`) everywhere.
- ❌ Common wrong answer: "Any line with more than one dot violates it."
- ✅ What a strong answer adds: getters that return references to internals (`std::vector<Item>& items()`) are a common Demeter and encapsulation leak in C++.

**Key takeaway:** Do not navigate other objects' internals; ask your direct collaborator for what you need.

---

#### Q16: When is abstraction over-engineering? How do you argue it in a code review?
**Difficulty:** #intermediate
**Category:** #design #trade_offs
**Concepts:** #kiss #yagni #virtual_cost

**Answer:**
When it protects against a change nobody expects, at a real cost. Signals: an interface with exactly one implementation and no test double, a factory that only calls `new`, layers that just forward, a change that must touch five files to add one field. In C++ the cost is concrete: indirect calls that block inlining, heap objects and pointer chasing, slower builds and harder navigation.

**Explanation:**
- KISS: the simplest design that meets today's requirements. YAGNI: add the extension point when the second implementation arrives; with good tests the refactoring is cheap.
- Keep abstractions where they buy something: module boundaries, I/O, time, hardware, plugin points, test seams.
- Hot path: concrete types, `final` classes (enables devirtualization), templates, contiguous `std::vector<Concrete>` instead of `std::vector<std::unique_ptr<Base>>`.
- DRY is about knowledge, not text: two similar-looking functions with different reasons to change should stay separate.
- ❌ Common wrong answer: "More abstraction is always more maintainable."
- ✅ What a strong answer adds: measure; a virtual call that the compiler devirtualizes or that is not in a hot loop costs nothing worth arguing about.

**Key takeaway:** Every abstraction needs a reason to exist; "we might need it" is not one.

---

#### Q17: Private inheritance or composition: when would you choose private inheritance?
**Difficulty:** #advanced
**Category:** #design #class_design
**Concepts:** #private_inheritance #ebo #implemented_in_terms_of

**Answer:**
Both mean "implemented in terms of" (no IS-A to the outside). Choose private inheritance only when you need something composition cannot give: overriding a virtual function of the helper class, accessing its protected members, or (before C++20) the empty base optimization for an empty helper. Otherwise prefer composition: it is clearer and keeps coupling lower.

**Explanation:**
- Outside the class the base is inaccessible: converting `Car&` to `Engine&` is a compile error ("inaccessible base", practice Q10).
- `using Base::member;` re-exposes selected members of a privately inherited base.
- C++20 `[[no_unique_address]]` gives a member the same space savings as EBO (layout details: topic 06).
- Private inheritance still makes the class depend on the base's internals and virtual call graph.
- ❌ Common wrong answer: "Private inheritance means the derived class cannot use the base members." It can; only outside code cannot.
- ✅ What a strong answer adds: protected inheritance exists too and is almost never the right choice.

**Key takeaway:** Prefer composition; use private inheritance for overriding a helper's virtuals or reaching protected members.

---
