## TOPIC: Inheritance and Virtual Dispatch

### INTERVIEW_QA: Interview Questions with Detailed Answers

#### Q1: What is the difference between the static type and the dynamic type of an object?
**Difficulty:** #beginner
**Category:** #oop #polymorphism
**Concepts:** #static_type #dynamic_type #virtual_dispatch

**Answer:**
The static type is the type of the expression as the compiler sees it (`Base*` in `Base* p = new Derived;`). The dynamic type is the type of the most-derived object actually referred to (`Derived`). Lookup, overload resolution, access checks and default arguments use the static type; a virtual call then runs the final overrider for the dynamic type.

**Explanation:**
- `Base* p = new Derived; p->f(1);`:
  - Compile time: look up `f` in `Base`, pick the overload, check access.
  - Run time: if the chosen `Base::f` is virtual, call `Derived::f` (or whichever override is final for `Derived`).
- Objects held by value are not polymorphic: `Base b = Derived{};` has dynamic type `Base`.
- The dynamic type of a complete object is fixed for its lifetime, except during construction and destruction, where it is the class whose constructor/destructor is running.
- ❌ Common wrong answer: "The dynamic type is where the object lives (heap)." Storage location is irrelevant; a stack `Derived` seen through `Base&` has dynamic type `Derived`.
- ✅ What a strong answer adds: "Static type decides which function is called; dynamic type decides which override of it runs."

**Key takeaway:** Static type for lookup and checks; dynamic type for which virtual body runs.

---

#### Q2: Does the C++ standard require compilers to use a vtable? How is dispatch usually implemented?
**Difficulty:** #intermediate
**Category:** #oop #implementation
**Concepts:** #vptr #vtable #itanium_abi

**Answer:**
No. The standard only specifies the observable behaviour of virtual calls. In practice every mainstream compiler uses a per-class vtable (array of function pointers plus RTTI and offset data) and a hidden vptr in each polymorphic object; on x86-64 with the Itanium ABI the vptr is 8 bytes at offset 0.

**Explanation:**
- vtable: one per class, read-only, shared by all objects of that class.
- vptr: one per polymorphic subobject (multiple inheritance can give several, see topic 06), not one per virtual function.
- Call sequence: load vptr from the object, load the slot for the function, indirect call. At -O2 GCC emitted `movq (%rdi), %rax; jmp *16(%rax)`.
- `sizeof(struct { virtual void f(); })` is 8 on GCC 11 x86-64, 1 without `virtual`. These numbers are ABI facts, not language guarantees.
- ❌ Common wrong answer: "Each virtual function adds a pointer to each object." The table is per class; the object only stores one pointer per polymorphic subobject.
- ✅ What a strong answer adds: the vtable also holds `type_info*` (for `typeid`, `dynamic_cast`) and offset-to-top (for `dynamic_cast<void*>` and multiple inheritance).

**Key takeaway:** Say "typically vptr plus vtable" and "the standard does not mandate it" in the same breath.

---

#### Q3: What exactly happens when `Base* p = new Derived; delete p;` runs and `~Base` is not virtual?
**Difficulty:** #beginner
**Category:** #oop #undefined_behavior
**Concepts:** #virtual_destructor #delete #ub

**Answer:**
Undefined behaviour. Deleting an object through a pointer to a base class whose destructor is not virtual is UB when the dynamic type differs. Typically `~Derived` and the destructors of `Derived`'s members are skipped and `operator delete` gets the wrong size, so resources owned by the derived part leak.

**Explanation:**
- Virtuality is per function: other virtual functions in `Base` do not make the destructor virtual.
- Evidence (GCC 11 + ASan): `new-delete-type-mismatch`, "size of the allocated type: 40 bytes; size of the deallocated type: 8 bytes".
- With multiple inheritance, `delete` through a non-first base can pass a pointer that is not the start of the allocation; glibc aborted with `free(): invalid pointer` (topic 06).
- GCC warns with `-Wall`: "deleting object of polymorphic class type 'Message' which has non-virtual destructor might cause undefined behavior". No warning when the `delete` happens inside a library template such as `std::unique_ptr`.
- ❌ Common wrong answer: "Only the base destructor runs, so the derived part leaks." That is the typical symptom, not the rule; once it is UB, nothing is guaranteed.
- ✅ What a strong answer adds: "RAII members of `Derived` cannot help, because their destructors are only run by `~Derived`, which is never entered."

**Key takeaway:** Polymorphic deletion needs a public virtual destructor; anything else is UB, not "a leak".

---

#### Q4: When should a base class destructor not be virtual?
**Difficulty:** #intermediate
**Category:** #oop #class_design
**Concepts:** #protected_destructor #mixin #crtp

**Answer:**
When the class is not meant to be deleted through a base pointer. The guideline is: a base destructor should be either public and virtual, or protected and non-virtual. A protected destructor makes `delete basePtr;` a compile error while derived objects are destroyed normally.

**Explanation:**
- Protected non-virtual fits mixins, CRTP bases and policy classes: no vptr cost, and misuse cannot compile ("'Base::~Base()' is protected within this context").
- Classes that are never used as bases at all (value types like `std::string`) need no virtual destructor; mark them `final` if derivation would be a mistake.
- A virtual destructor costs a vptr (8 bytes on x86-64) if the class had no other virtual function, and makes the class non-trivially destructible.
- ❌ Common wrong answer: "Always make every destructor virtual to be safe." That penalizes value types, breaks trivial destructibility, and does not fix slicing.
- ✅ What a strong answer adds: "If the class has any virtual function and is public, the destructor should almost always be virtual too."

**Key takeaway:** Public and virtual, or protected and non-virtual.

---

#### Q5: What does `override` guarantee, and what does `final` do?
**Difficulty:** #beginner
**Category:** #oop #modern_cpp
**Concepts:** #override #final #devirtualization

**Answer:**
`override` (C++11) makes the compiler check that the function really overrides a base virtual; otherwise it is an error ("marked 'override', but does not override"). `final` on a function forbids further overriding; on a class it forbids derivation. Both are contextual keywords.

**Explanation:**
- `override` catches: missing `const`, different parameter types, a renamed base function, a non-virtual base function, and on a destructor a non-virtual base destructor.
- `final` on a destructor (`~Leaf() final`) is legal; because any derived class has a destructor that would override it, the class effectively cannot be derived from.
- `final` also helps the optimizer: calls through a `final` class type can be devirtualized and inlined.
- `-Wsuggest-override` flags overrides without the keyword in existing code bases.
- ❌ Common wrong answer: "`override` is required for overriding." It is optional; a matching signature overrides without it. That is exactly why it is valuable: mismatches are otherwise silent.
- ✅ What a strong answer adds: "`final` is a design statement and a performance hint at once."

**Key takeaway:** Put `override` on every override; use `final` to close a hierarchy deliberately.

---

#### Q6: What is name hiding, and how does it interact with virtual functions?
**Difficulty:** #intermediate
**Category:** #oop #name_lookup
**Concepts:** #name_hiding #using_declaration #overloaded_virtual

**Answer:**
If a derived class declares a member with the same name as a base member, lookup through the derived type finds the derived name and stops, so every base overload with that name becomes invisible. A derived `log(double)` hides a base `virtual log(int)` without overriding it. `using Base::log;` brings the base overloads back.

**Explanation:**
- `FileLogger f; f.log(7);` calls `FileLogger::log(double)` with `7.0`.
- `Logger& b = f; b.log(7);` calls `Logger::log(int)`: lookup in `Logger` finds the virtual, and `FileLogger` has no override for it.
- Overriding one overload of a virtual set hides the others: `derived.feed("x")` fails to compile if only `feed(int)` was overridden.
- Warnings: GCC 13 `-Wall` (GCC 11 needs `-Woverloaded-virtual`): "'virtual void Logger::log(int)' was hidden". For the partial case (`feed(int)` overridden, `feed(const char*)` hidden) GCC 13 `-Wall` is silent; it needs `-Woverloaded-virtual` (level 2).
- ❌ Common wrong answer: "The derived function overloads the base one." Overloading only happens within one scope; derived and base are different scopes.
- ✅ What a strong answer adds: "Hiding is a compile-time lookup rule; overriding is a run-time dispatch rule. They are independent."

**Key takeaway:** Same name hides; only the same signature overrides; `using Base::name;` restores the set.

---

#### Q7: What happens if you call a virtual function from a constructor or destructor?
**Difficulty:** #intermediate
**Category:** #oop #object_lifetime
**Concepts:** #construction_order #virtual_call #vptr

**Answer:**
The call is dispatched as if the dynamic type were the class whose constructor or destructor is running. From `Base::Base()` or `Base::~Base()`, `f()` calls `Base::f`, never `Derived::f`, because the derived part is not yet constructed or already destroyed.

**Explanation:**
- `Derived d;` with `hello()` in all four: output `Base`, `Derived`, `Derived`, `Base`.
- Implementation (Itanium ABI): each constructor sets the vptr to its own class's vtable before its body runs; each destructor sets it again on entry.
- Pure virtual in that position is UB: GCC turns a direct call into a link error, and an indirect call aborts with "pure virtual method called".
- Design consequence: a base constructor cannot use derived customization. Use a factory (`create()` constructs, then calls `init()`), or pass the customization into the base constructor as data or a callable.
- ❌ Common wrong answer: "The vtable does not exist yet." All vtables exist from program start; the object's vptr simply points to the base's table during that phase.
- ✅ What a strong answer adds: the same rule applies to `typeid(*this)` and `dynamic_cast` inside constructors and destructors.

**Key takeaway:** Inside `X`'s constructor or destructor, the object is an `X`.

---

#### Q8: Can a pure virtual function have a body? Why would a pure virtual destructor need one?
**Difficulty:** #intermediate
**Category:** #oop #abstract_class
**Concepts:** #pure_virtual #abstract_class #destructor

**Answer:**
Yes. `= 0` means "derived classes must override this and the class is abstract", not "there is no implementation". A body (defined outside the class) can be called explicitly as `Base::f()`. A pure virtual destructor must have a body, because every derived destructor calls the base destructor.

**Explanation:**
- `virtual ~Interface() = 0;` without a definition: link error "undefined reference to `Interface::~Interface()`".
- Use a pure virtual destructor to make a class abstract when no other function is naturally pure.
- Pure virtual with a body gives an opt-in default: `void flush() override { Codec::flush(); }`.
- A class that inherits a pure virtual and does not override it is abstract too.
- ❌ Common wrong answer: "Pure virtual functions cannot be defined." They can; only the class becomes non-instantiable.
- ✅ What a strong answer adds: "A call to the pure function through dispatch never reaches the body; only a qualified call does."

**Key takeaway:** `= 0` forces overriding and abstractness; it does not forbid a definition, and a pure destructor requires one.

---

#### Q9: Why are default arguments on virtual functions dangerous?
**Difficulty:** #intermediate
**Category:** #oop #traps
**Concepts:** #default_arguments #static_binding

**Answer:**
Default arguments are bound at compile time from the static type, while the function body is chosen at run time from the dynamic type. With `Shape::draw(int scale = 1)` and `Circle::draw(int scale = 2)`, calling `draw()` through `Shape&` runs `Circle::draw(1)`.

**Explanation:**
- The default value is inserted into the call expression; the virtual mechanism only selects the body.
- Direct calls on the derived type use the derived default: `circle.draw()` gives `Circle 2`.
- GCC 11 gives no warning for differing defaults.
- Fix: declare the default once, in a non-virtual public function that forwards to a virtual without defaults (NVI).
- ❌ Common wrong answer: "The override's default is used because the override runs." Two independent decisions, made at different times.
- ✅ What a strong answer adds: the same "static part, dynamic part" split explains access checks and name hiding.

**Key takeaway:** Never redefine default arguments in overrides.

---

#### Q10: What is object slicing, and how do you prevent it in a polymorphic hierarchy?
**Difficulty:** #beginner
**Category:** #oop #value_semantics
**Concepts:** #slicing #copy_constructor #clone

**Answer:**
Slicing is copying a derived object into a base object: only the base subobject is copied, and the result is a genuine `Base` whose virtual calls go to `Base`. It happens with pass-by-value, `std::vector<Base>`, `Base b = derived;` and assignment through `Base&`. Prevent it by passing references or pointers, storing `unique_ptr<Base>`, and making the base's copy operations protected or deleted.

**Explanation:**
- `void process(Base b)` with a `Derived`: prints `Base`. `void process(const Base& b)`: prints `Derived`.
- `std::vector<Shape> v; v.push_back(Square{});` stores a `Shape`, so `v[0].kind()` is `shape`.
- `Base& r = d1; r = d2;` copies only the base members: a mixed object.
- Abstract bases block by-value slicing at compile time; protected copy constructors block `Base b = d;` while letting derived classes copy.
- Polymorphic copying uses `clone()` (Q12).
- ❌ Common wrong answer: "The derived part is removed from the original object." The original is untouched; a new `Base` is constructed from its base part.
- ✅ What a strong answer adds: catching exceptions by value slices too (topic 08).

**Key takeaway:** Polymorphism needs indirection; value copies of a base type are always just the base.

---

#### Q11: Why can't constructors be virtual, and what replaces a "virtual constructor"?
**Difficulty:** #intermediate
**Category:** #oop #design
**Concepts:** #virtual_constructor #factory #clone

**Answer:**
A virtual call needs an existing object whose dynamic type selects the function; a constructor is what creates that object, and the caller always names the exact type to construct. Two idioms replace it: a factory function (creates a type chosen at run time from data) and `clone()` (creates a copy of the same dynamic type).

**Explanation:**
- GCC: "constructors cannot be declared 'virtual'".
- Factory: `std::unique_ptr<Shape> make_shape(std::string_view kind)` returns the right derived type (patterns in topic 12).
- Clone: `virtual Shape* do_clone() const` overridden in each class with `return new Rect(*this);`, wrapped in a non-virtual `std::unique_ptr<Shape> clone() const`.
- Static member functions cannot be virtual either: no `this`, nothing to dispatch on.
- ❌ Common wrong answer: "Because the vptr is not initialized yet." True but secondary; the deeper reason is that there is nothing to dispatch on: the type is the input to construction.
- ✅ What a strong answer adds: "A virtual destructor is the opposite case: the object exists and only a base pointer is known."

**Key takeaway:** Construction needs a known type; `clone()` and factories provide the run-time choice.

---

#### Q12: What are covariant return types, and why can't `clone()` return `std::unique_ptr<Derived>` as an override?
**Difficulty:** #advanced
**Category:** #oop #type_system
**Concepts:** #covariance #clone #unique_ptr

**Answer:**
An override may return a pointer or reference to a class derived from the base function's return class: `Base* clone()` can be overridden by `Derived* clone()`. Covariance applies only to raw pointers and references; `std::unique_ptr<Derived>` is an unrelated class type, so GCC reports "invalid covariant return type".

**Explanation:**
- Covariance lets a caller that statically knows the `Derived` get a `Derived*` without a cast; through `Base` it still gets a `Base*`.
- The compiler may need to adjust the returned pointer (multiple inheritance), which it does in a thunk.
- The derived return class must be complete at the point of the override declaration, or be the class being defined ([class.virtual]): that exception is why `Derived* clone() const override` inside `Derived` compiles. Returning a pointer to some other still-incomplete class gives "invalid covariant return type".
- Common idiom: private virtual `do_clone()` returning a raw covariant pointer, plus non-virtual public `clone()` returning `unique_ptr<Base>`; derived classes may add their own typed `clone_rect()`.
- A non-covariant mismatch like `int` vs `long` is "conflicting return type".
- ❌ Common wrong answer: "Any return type convertible to the base return type is allowed." Only pointer/reference to derived class.
- ✅ What a strong answer adds: "Smart-pointer covariance needs the NVI wrapper trick."

**Key takeaway:** Covariance is for raw pointers and references only; wrap them for ownership.

---

#### Q13: What does a virtual call cost, and when can the compiler remove it?
**Difficulty:** #intermediate
**Category:** #performance #oop
**Concepts:** #devirtualization #indirect_branch #inlining

**Answer:**
Directly: a load of the vptr, a load of the slot and an indirect branch, a few cycles when predicted. The larger cost is that the compiler cannot inline across the call and that an unpredictable target mispredicts. The compiler devirtualizes when it can prove the dynamic type: objects of known type, `final` classes or functions, internal classes with LTO, or speculatively.

**Explanation:**
- GCC 11 -O2 evidence: through `const Sensor&`: `jmp *16(%rax)`; through `const Thermo&` with `Thermo final`: `movl $21, %eax; ret`.
- For a non-final class GCC compared the slot to the expected function and inlined it on a match (speculative devirtualization).
- Hot-loop alternatives: CRTP or templates, `std::variant` + `std::visit`, or batching objects by type so each loop runs one function.
- Polymorphic containers add a heap allocation and pointer chase per element, which often costs more than the dispatch itself.
- ❌ Common wrong answer: "Virtual functions are slow, avoid them in C++." Unmeasured; a predictable virtual call in non-hot code is negligible.
- ✅ What a strong answer adds: "Inspect with `-S` or a profiler; use `final` and visible types to help the optimizer before restructuring."

**Key takeaway:** The cost is mostly lost inlining and mispredictions; measure, then use `final` or static polymorphism where it matters.

---

#### Q14: Can a private virtual function be overridden? What is the non-virtual interface (NVI) idiom?
**Difficulty:** #intermediate
**Category:** #oop #class_design
**Concepts:** #access_control #nvi #private_virtual

**Answer:**
Yes. Access control only governs who may name the function; overriding is unaffected. NVI makes the public interface non-virtual and the customization points private virtual: the base controls the sequence, preconditions and postconditions, and derived classes only supply steps.

**Explanation:**
- Through `Renderer&`, `r.render()` calls the private virtual `draw()` from inside the base; the override in `GlRenderer` runs.
- Access is checked against the static type: `GlRenderer` can make `draw` public, and `gl.draw()` compiles, while `r.draw()` through `Renderer&` does not.
- NVI benefits: one place for checks, logging, locking or timing; default arguments live only in the non-virtual function; the interface and the customization contract can evolve separately.
- Make the virtual `protected` instead of private if derived overrides need to call the base implementation.
- ❌ Common wrong answer: "Private members are not inherited, so they cannot be overridden." They are inherited and overridable, only not accessible by name.
- ✅ What a strong answer adds: the pattern-level comparison (Template Method vs Strategy) is in topic 12.

**Key takeaway:** Access is a static check; dispatch ignores it. NVI exploits exactly that.

---

#### Q15: Which member functions can be virtual: templates, static members, `constexpr`, `inline`?
**Difficulty:** #advanced
**Category:** #oop #language_rules
**Concepts:** #member_template #constexpr_virtual #static_member

**Answer:**
Member function templates and static member functions cannot be virtual; constructors cannot either. `inline` functions can be virtual (inlined only when devirtualized). Since C++20, virtual functions can be `constexpr`, and `consteval` virtuals can only override or be overridden by `consteval` functions.

**Explanation:**
- Templates: each instantiation would need its own vtable slot, but the set of instantiations is unbounded and spread across TUs. GCC: "templates may not be 'virtual'".
- A non-template member of a class template can be virtual; each specialization has its own vtable.
- Workarounds for "virtual templates": type erasure, a visitor, or a virtual taking a type-erased argument (`std::any`, a base class).
- C++20 `constexpr` virtual (P1064): a virtual call inside a constant expression dispatches at compile time. Before C++20 it is ill-formed, but GCC 11 with `-std=c++17` accepts it as an extension and only warns under `-Wpedantic` ("can be declared both 'virtual' and 'constexpr' only in '-std=c++20'"); Clang 14 rejects it ("virtual function cannot be constexpr").
- `noexcept` rule: an override of a `noexcept` function must be `noexcept` ("looser exception specification").
- ❌ Common wrong answer: "Inline and virtual contradict each other." `inline` is about ODR and a hint; the call is inlined whenever the target is known.
- ✅ What a strong answer adds: why templates cannot be virtual (unbounded vtable), not just that they cannot.

**Key takeaway:** No virtual templates, statics or constructors; inline and C++20 constexpr virtuals are fine.

---

#### Q16: How does a base class call the base implementation of a function that derived classes override?
**Difficulty:** #beginner
**Category:** #oop #dispatch
**Concepts:** #qualified_call #extend_not_replace

**Answer:**
With a qualified call: `Base::f()` (or `this->Base::f()`) suppresses virtual dispatch and calls exactly that function. An override that extends rather than replaces behaviour does `void f() override { Base::f(); extra(); }`.

**Explanation:**
- `void run() { tick(); Base::tick(); }` called on a `Timer`: `Timer::tick` then `Base::tick`.
- From outside: `b->Base::tick()` also calls the base version even if `b` points to a `Timer`.
- Forgetting the qualified call in an override is a common bug: the base bookkeeping silently stops running. NVI avoids this by putting bookkeeping in the non-virtual function.
- A qualified call to a pure virtual without a body is a link error.
- ❌ Common wrong answer: "Cast `this` to `Base*` and call `f()`." The cast changes the static type, but the call still dispatches to the override (infinite recursion if done inside the override).
- ✅ What a strong answer adds: "Qualification, not casting, is what disables dispatch."

**Key takeaway:** `Base::f()` is a direct call; `static_cast<Base*>(this)->f()` is still virtual.

---

#### Q17: What is wrong with passing an array of derived objects to a function taking `Base*`?
**Difficulty:** #advanced
**Category:** #oop #undefined_behavior
**Concepts:** #pointer_arithmetic #arrays #delete_array

**Answer:**
Pointer arithmetic on `Base*` uses `sizeof(Base)`. If `sizeof(Derived)` is larger, `items[1]` points into the middle of the first `Derived`, so its "vptr" is garbage and the call crashes (UB). For the same reason `delete[] basePtr` on a `new Derived[n]` is UB even with a virtual destructor.

**Explanation:**
- The `Derived[3]` to `Base*` conversion is implicit (array decay plus derived-to-base), so nothing warns.
- Observed: segfault at -O0; UBSan reported "member call on address ... which does not point to an object of type 'Base'" and "object has invalid vptr".
- If the derived class adds no bytes (or its members fit in the base's tail padding) the code appears to work, then breaks when a member is added.
- Fixes: `std::span<Derived>`, a template on the element type, or an array of pointers.
- ❌ Common wrong answer: "Virtual functions make this safe." Dispatch works per object; it cannot fix the stride.
- ✅ What a strong answer adds: "Arrays are not polymorphic; only pointers and references to single objects are."

**Key takeaway:** Never treat an array of `Derived` as an array of `Base`.

---

#### Q18: Interface inheritance vs implementation inheritance: what should a polymorphic base look like?
**Difficulty:** #advanced
**Category:** #oop #class_design
**Concepts:** #interface #rule_of_five #non_copyable_base

**Answer:**
A clean polymorphic base has a public virtual destructor, no public copy or move assignment (to prevent slicing), pure virtual or private virtual customization points, and little or no data. Concrete leaves are often `final`. Reuse of implementation is better done by composition or by protected helpers than by deep hierarchies.

**Explanation:**
- Typical shape:
  - `virtual ~Codec() = default;`
  - `Codec(const Codec&) = delete; Codec& operator=(const Codec&) = delete;` (or protected, if derived classes need copying for `clone()`).
  - Public non-virtual API, private virtual steps (NVI), or a pure interface.
- The virtual destructor suppresses implicit moves; whether to default them is a rule-of-five decision (Memory & Ownership, topic 02).
- Deep implementation inheritance couples derived classes to base internals (fragile base class problem). Composition and small interfaces keep coupling low (SOLID in topic 13).
- Alternatives to inheritance for closed sets of types: `std::variant` + `std::visit`; for value semantics with open sets: type erasure (topic 12).
- ❌ Common wrong answer: "Just add `virtual` to everything a derived class might want to change." Each virtual is a public contract that constrains future changes.
- ✅ What a strong answer adds: "A polymorphic object is used through a handle (`unique_ptr`), not copied as a value."

**Key takeaway:** Polymorphic base: virtual destructor, no slicing copies, minimal virtual surface, `final` leaves.

---
