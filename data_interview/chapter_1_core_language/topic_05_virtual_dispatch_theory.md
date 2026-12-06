## TOPIC: Inheritance and Virtual Dispatch

### THEORY_SECTION: Core Concepts

#### 1. Mental model
- Every expression that names an object through a pointer or reference has two types:
  - **Static type**: the type the compiler sees (`Base*`, `const Base&`). Fixed at compile time.
  - **Dynamic type**: the type of the most-derived object actually there (`Derived`). Known only at run time.
- A call `p->f(args)` is resolved in two separate steps:
  1. **Compile time, static type**: name lookup, overload resolution and access checking pick one declared function, for example `Base::f(int)`.
  2. **Run time, dynamic type**: only if that chosen function is virtual, the call goes to its **final overrider** in the dynamic type.
- Consequences of the two-step model (each is an interview trap):
  - A derived function with a different signature never takes part in step 2; it is only found by lookup through the derived type (name hiding).
  - Default arguments are filled in at step 1, so they come from the static type.
  - Access (`private`/`public`) is checked at step 1 against the static type; step 2 ignores access.
- Only pointers and references give polymorphic behaviour. A `Base` object (by value) always has dynamic type `Base`.
- The dynamic type of an object never changes during its lifetime, except while its constructors and destructors run (section 6).

#### 2. Declaring and overriding virtual functions
- A member function is virtual if it is declared `virtual`, or if it overrides a virtual function of a base. `virtual` in the derived class is optional; once virtual, always virtual.
- To override, the derived function must match the base function in: name, parameter types, cv-qualifiers (`const`), ref-qualifiers (`&`, `&&`).
  - Return type must be the same, or **covariant**: pointer or reference to a class derived from the base's return class (`Base*` to `Derived*`).
  - Covariance only works for raw pointers and references. `std::unique_ptr<Derived>` is not covariant with `std::unique_ptr<Base>` (GCC: "invalid covariant return type").
  - Exception specification: if the base function is `noexcept`, the overrider must be `noexcept` too ("looser exception specification on overriding virtual function").
- `override` (C++11): asks the compiler to verify that the function overrides something. A typo, a missing `const` or a different parameter type becomes a compile error: "marked 'override', but does not override".
  - `~Derived() override` is legal and checks that the base destructor is virtual.
- `final` (C++11):
  - On a virtual function: no further class may override it ("overriding final function").
  - On a class (`struct Leaf final : Base`): no class may derive from it.
  - On a destructor (`~Leaf() final`): every derived class has a destructor (implicitly declared if not written), which would override it, so in practice the class cannot be derived from at all.
- Warnings that catch silent mistakes:
  - `-Wsuggest-override` (GCC/Clang): an overriding function without `override`.
  - `-Woverloaded-virtual`: a derived declaration hides a base virtual. GCC 11 needs it explicitly. GCC 13 puts level 1 in `-Wall`, which warns only when the derived class overrides none of the hidden overloads; hiding one overload while overriding another needs `-Woverloaded-virtual` (level 2) even on GCC 13.
  - `-Wdelete-non-virtual-dtor` (in `-Wall`): `delete` through a polymorphic base with a non-virtual destructor.

#### 3. How dispatch is typically implemented (vptr and vtable)
- The standard specifies only the **behaviour** of virtual calls. vptr and vtable are the near-universal implementation; the details below are **GCC 11, x86-64 / Itanium C++ ABI**.
- **vtable**: one read-only table per polymorphic class (not per object). It holds:
  - pointers to the final overriders of every virtual function, in declaration order;
  - the "offset to top" (used for multiple inheritance, see topic 06) and a pointer to the `type_info` (used by `typeid` and `dynamic_cast`);
  - two destructor entries for a virtual destructor ("complete object" and "deleting" destructor).
- **vptr**: a hidden pointer inside every polymorphic object, at offset 0, pointing into its class's vtable.
  - One vptr per polymorphic base subobject, not per virtual function: adding a fifth virtual function does not grow the object.
  - `struct V { virtual void f(); }` is 8 bytes; the same struct without `virtual` is 1 byte (GCC 11, x86-64).
  - Single inheritance: the derived class shares its primary base's vptr and extends the same table.
- A virtual call `p->f()` compiles to roughly: load vptr from `*p`, load the slot for `f`, indirect call with `this = p`. Observed at -O2: `movq (%rdi), %rax` then `jmp *16(%rax)` (slots 0 and 1 are the two destructor entries).
- The standard does not require any of this. Saying "the vtable is mandatory" or "the vptr is always 8 bytes and first" is the classic precision miss.

#### 4. Name hiding vs overriding vs overloading
| Relationship | Where | Requirement | Resolved |
|---|---|---|---|
| Overloading | Same scope | Different parameter lists | Compile time |
| Overriding | Derived vs base | Same signature, base is virtual | Run time (final overrider) |
| Hiding | Derived vs base | Same **name**, anything else | Compile time (lookup stops at the first scope with the name) |
- Name lookup searches the derived class first; if it finds the name there, it **stops** and never looks at the base. All base overloads with that name become invisible through the derived type.
- `struct D : B { void feed(int) override; };` where `B` has `feed(int)` and `feed(const char*)`: `d.feed("x")` fails to compile, because only `D::feed(int)` is visible.
- Fixes:
  - `using Base::feed;` inside the derived class: re-exposes the whole overload set, then override the ones you need.
  - Or call through a base reference, where lookup starts in `Base`.
- A different signature with the same name (`log(double)` vs a base `virtual log(int)`) hides; it does not override. Through `Base&` the base version still runs.

#### 5. Default arguments, access and qualified calls
- **Default arguments are static**: they are part of the call expression, taken from the declaration found through the static type. The body comes from the dynamic type.
  - `Shape::draw(int scale = 1)`, `Circle::draw(int scale = 2)`; through `Shape&` the call runs `Circle::draw(1)`.
  - Rule of thumb: never redefine a default argument in an override (Effective C++ item 37). Or use a non-virtual public function with the default, forwarding to a private virtual.
- **Access is static**: a function `private` in the base and `public` in the derived class (or the reverse) is still overridden.
  - Through `Base&`, access checks use `Base`'s declaration; dispatch then reaches the derived body regardless of its access.
  - This is what makes the NVI idiom work: private virtual functions can be overridden by derived classes but called only by the base.
- **Qualified calls disable dispatch**: `Base::f()` or `p->Base::f()` calls exactly `Base::f`, never an override. This is how an override reuses the base implementation: `void f() override { Base::f(); extra(); }`.

#### 6. Virtual calls during construction and destruction
- Construction order: virtual bases, then direct bases (left to right), then members (declaration order), then the constructor body. Destruction is the exact reverse.
- While a constructor or destructor of class `X` runs, the object behaves as if its dynamic type were `X`:
  - A virtual call from `Base::Base()` reaches `Base::f`, never `Derived::f`: the derived members are not initialized yet.
  - A virtual call from `Base::~Base()` reaches `Base::f`: the derived part is already destroyed.
  - `typeid(*this)` and `dynamic_cast` also see `X`.
- Implementation (Itanium ABI): each constructor stores its own class's vtable address into the vptr before running member initializers and its body; each destructor stores it again on entry. The vtables all exist; the vptr is rewritten per phase.
- Trace for `Derived d;` with `hello()` called in every constructor and destructor: `Base`, `Derived`, `Derived`, `Base`.
- **Pure virtual call**:
  - Calling a pure virtual function from the abstract class's constructor or destructor is UB.
  - Direct call (`Task() { step(); }`): GCC warns "pure virtual called from constructor" and emits a direct call, giving a link error "undefined reference to `Task::step()`" (unless a body exists).
  - Indirect call through a non-virtual helper: compiles and links; at run time the vtable slot points to `__cxa_pure_virtual`, which prints "pure virtual method called" and calls `std::terminate`.
- Design rule: a base constructor cannot delegate work to the derived class. Use a factory function or a two-phase `init()` that runs after construction.

#### 7. Abstract classes and pure virtual functions
- `virtual void f() = 0;` declares a pure virtual function; a class with at least one (declared or inherited and not overridden) is **abstract**.
  - Abstract classes cannot be instantiated, passed by value or returned by value ("cannot declare variable 'c' to be of abstract type").
  - A derived class that does not override every pure virtual is also abstract.
- A pure virtual function **can have a body** (defined outside the class). Uses:
  - A default implementation that derived classes must opt into explicitly: `void flush() override { Codec::flush(); }`.
  - Still forces every concrete class to write the override.
- **Pure virtual destructor**: `virtual ~Interface() = 0;` makes a class abstract when it has no other natural pure virtual function.
  - It **must** be defined (`Interface::~Interface() {}` or `= default` outside the class), because every derived destructor calls it. Missing: link error "undefined reference to `Interface::~Interface()`".
- Interface style in C++: a class with only pure virtual functions and a virtual destructor (often `= default`), no data. Multiple inheritance of such interfaces is cheap and unambiguous (topic 06).

#### 8. Destructors in polymorphic hierarchies
- **Rule**: if objects may be deleted through a pointer to a base, the base destructor must be `public` and `virtual`.
- `Base* p = new Derived; delete p;` with a non-virtual `~Base` is **undefined behaviour**. Not "only `~Base` runs":
  - What typically happens: `~Derived` and the destructors of `Derived`'s members do not run, so RAII members (`std::vector`, `std::unique_ptr`, file handles) leak.
  - The deallocation also gets the wrong size: ASan reports `new-delete-type-mismatch` ("size of the allocated type: 40 bytes; size of the deallocated type: 8 bytes").
  - With multiple inheritance, the pointer passed to `operator delete` may not even be the start of the allocation: a crash (topic 06).
- Having other virtual functions does not make the destructor virtual: virtuality is per function.
- The alternative rule (Herb Sutter): a base destructor should be either **public and virtual**, or **protected and non-virtual**.
  - Protected: `delete basePtr;` from outside does not compile ("'Base::~Base()' is protected within this context"), while derived objects are destroyed normally.
  - Use it for bases that exist for code reuse or static interfaces (mixins, CRTP bases), never deleted polymorphically.
- `std::shared_ptr<Base> p(new Derived)` and `std::make_shared<Derived>()` converted to `shared_ptr<Base>` call `~Derived` even without a virtual destructor (the deleter is captured with the original type). `std::unique_ptr<Base>` does not. Do not rely on this: see Memory & Ownership, topic 07.
- `delete[]` of an array of `Derived` through a `Base*` is UB even if the destructor is virtual: array indexing and `delete[]` use `sizeof(Base)` as the element size.
- A virtual destructor suppresses the implicit move operations; the rule-of-five consequences are covered in Memory & Ownership, topic 02.

#### 9. Slicing and copying polymorphic objects
- **Slicing**: copying a derived object into a base object copies only the base subobject. The result is a genuine `Base`, with dynamic type `Base`.
  - Pass by value: `void process(Base b)` called with a `Derived` creates a new `Base`.
  - Containers: `std::vector<Base>` stores `Base` objects; `push_back(Derived{})` slices. Use `std::vector<std::unique_ptr<Base>>` (or `std::variant` for a closed set of types).
  - Assignment through a base reference: `Base& r = d1; r = d2;` calls `Base::operator=`, so only the base members of `d1` change. The result is a "mixed" object (base part from `d2`, derived part from `d1`).
  - Catching an exception by value slices it (see topic 08).
- Prevention for polymorphic bases:
  - Make copy operations `protected` (derived classes can still copy) or `= delete` them in the base.
  - Abstract bases cannot be sliced into by value at all, since `Base b = d;` does not compile.
- **Virtual copy (clone)**: constructors cannot be virtual, so polymorphic copying uses a virtual `clone()`.
  - `virtual Base* do_clone() const` with covariant overrides `Derived* do_clone() const override` lets callers holding a `Derived` get a `Derived*` without a cast.
  - Wrap in a non-virtual `std::unique_ptr<Base> clone() const` for ownership; covariance does not work with smart pointers.

#### 10. Cost of virtual calls and devirtualization
- Direct costs of a virtual call: two dependent loads (vptr, slot) and an indirect branch. Usually a few cycles when the branch predictor guesses right.
- The bigger costs are indirect:
  - **No inlining** across the call, so no constant propagation or vectorization through it.
  - An indirect branch that mispredicts (many dynamic types interleaved in a hot loop) typically costs on the order of 15 to 20 cycles on current x86 cores (microarchitecture-dependent).
  - An extra pointer per object and, for `vector<unique_ptr<Base>>`, one heap allocation per object and pointer chasing (cache effects: see the systems chapter).
- **Devirtualization**: the compiler calls the target directly (and may inline it) when it can prove the dynamic type:
  - The object is a local or member of known type (`Derived d; d.f();`).
  - The class or the function is `final`: `const Thermo& t; t.read()` compiled to `movl $21, %eax; ret` at -O2 (GCC 11).
  - Speculative devirtualization: for a non-final class at -O2, GCC compared the vtable slot to the expected function and inlined the likely target, falling back to the indirect call otherwise.
  - Whole-program knowledge: `-flto`, `-fwhole-program`, or classes in an anonymous namespace (no other TU can derive from them).
- Alternatives when dispatch is too expensive in a hot path: CRTP or templates (static polymorphism, see STL & Templates, topic 10), `std::variant` + `std::visit`, or grouping objects by type so each loop calls one function.
- Interview framing: "A virtual call costs an indirect branch and blocks inlining; measure before replacing it, and `final` plus visible types often let the compiler remove it."

#### 11. What can and cannot be virtual
| Function | Virtual? | Note |
|---|---|---|
| Constructor | ❌ | "constructors cannot be declared 'virtual'"; use clone or a factory |
| Destructor | ✅ | Must be, for polymorphic deletion |
| Static member function | ❌ | No `this`, so no object to dispatch on |
| Member function template | ❌ | "templates may not be 'virtual'"; the vtable would need unbounded slots |
| Non-template member of a class template | ✅ | Each specialization has its own vtable |
| `inline` function | ✅ | Inlined only when the call is devirtualized |
| `constexpr` function | ✅ (C++20) | Before C++20, virtual and constexpr were incompatible |
| `consteval` function | ✅ (C++20) | May only override or be overridden by `consteval` |
| Operators (`operator==`, `operator<<`) | ✅ for members | Common pattern: non-virtual friend `operator<<` calling a virtual `print` |
- Template Method / NVI as a design pattern (fixed skeleton, virtual steps) is covered in topic 12; this topic owns the language mechanics behind it (private virtuals, qualified calls, construction rules).

#### 12. Misconceptions to unlearn
- ❌ "A base pointer calls the base function, then the runtime redirects to the derived one." ✅ The compiler emits one indirect call; the base function is never entered.
- ❌ "The standard requires a vtable." ✅ It requires dispatch behaviour; vptr/vtable is the usual implementation.
- ❌ "Non-virtual destructor: only `~Base` runs, the rest leaks." ✅ Undefined behaviour; that is merely the typical symptom.
- ❌ "One virtual function makes all functions virtual." ✅ Virtuality is per function, the destructor included.
- ❌ "A derived function with the same name overrides." ✅ Only the same signature overrides; a different signature hides.
- ❌ "Default arguments follow the dynamic type." ✅ They follow the static type.
- ❌ "A private virtual cannot be overridden." ✅ It can; access only affects who may call it by name.
- ❌ "In a constructor, `this->f()` reaches the most-derived override." ✅ It reaches the override of the class being constructed.
- ❌ "Destructors cannot be `final`." ✅ They can; it effectively makes the class non-derivable.
- ❌ "Virtual functions are slow, avoid them." ✅ The cost is mostly lost inlining in hot loops; compilers devirtualize often.
- ❌ "`unique_ptr<Derived>` is a covariant return type." ✅ Only raw pointers and references are covariant.

### EDGE_CASES: Traps and Misconceptions

#### Edge Case 1: Default arguments come from the static type
- `virtual void draw(int scale = 1)` in `Shape`, `void draw(int scale = 2) override` in `Circle`.
- `const Shape& s = circle; s.draw();` prints `Circle 1`: the body is `Circle`'s, the argument is `Shape`'s.
- `circle.draw();` prints `Circle 2`.
- No warning from GCC 11 with `-Wall -Wextra`. Clang-tidy's `google-default-arguments` flags default arguments on virtual functions; the clean fix is to keep defaults only in a non-virtual wrapper.

#### Edge Case 2: A missing `const` silently creates a new function
- Base: `virtual int read() const;`. Derived: `int read();` (no `const`).
- This is a new, unrelated function that hides the base one. Through `const Sensor&`, `s.read()` calls `Sensor::read` and returns `0`.
- With `override`: compile error "'int TempSensor::read()' marked 'override', but does not override". This is why every override should carry `override` (or `final`).
- Same trap with `&` / `&&` qualifiers, `int` vs `long` parameters, and a parameter made `const&` in one class but by value in the other.

#### Edge Case 3: Overriding one overload hides the rest
- Base has `feed(int)` and `feed(const char*)`, both virtual. Derived overrides only `feed(int)`.
- `derived.feed("{}")` does not compile: "invalid conversion from 'const char*' to 'int'". Lookup found `feed` in `Derived` and stopped.
- Through `Parser&` it still compiles and calls `Parser::feed(const char*)`.
- Fix: `using Parser::feed;` in the derived class. `-Woverloaded-virtual` (GCC 11; level 2 on GCC 13) warns "'virtual void Parser::feed(const char*)' was hidden". GCC 13 plain `-Wall` stays silent here, because `feed(int)` is overridden (level 1 only reports a name with no override at all).

#### Edge Case 4: Pure virtual call through a helper
- `Task() { start(); }` where non-virtual `start()` calls pure virtual `step()`.
- Compiles and links. During `Task::Task()` the vptr points to `Task`'s vtable, whose `step` slot is `__cxa_pure_virtual`.
- Run (GCC 11, libstdc++): prints `pure virtual method called`, then `terminate called without an active exception`, then aborts.
- Formally UB. The direct call `Task() { step(); }` is caught at build time instead (warning plus link error).

#### Edge Case 5: Arrays of derived objects through a base pointer
- `Derived arr[3]; sum(arr, 3);` where `sum(const Base* items, int n)` uses `items[i]`.
- `items[i]` advances by `sizeof(Base)`, not `sizeof(Derived)`. If the sizes differ, `items[1]` points into the middle of `arr[0]`: garbage vptr, crash.
- Silent when the sizes happen to match (for example when the derived member fits into the base's tail padding), which hides the bug until a member is added.
- `Base* p = new Derived[3]; delete[] p;` is UB even with a virtual destructor.
- Fix: `std::span<Derived>`, a container of pointers, or a template.

#### Edge Case 6: A `final` destructor forbids derivation
- `struct Leaf : Base { ~Leaf() final = default; };`
- `struct MoreLeaf : Leaf { int extra = 0; };` fails even though `MoreLeaf` writes no destructor: its implicit destructor overrides `~Leaf`. GCC: "virtual function 'virtual constexpr MoreLeaf::~MoreLeaf()' overriding final function".
- Equivalent in effect to `struct Leaf final`. Prefer `final` on the class: it states the intent and also enables devirtualization of every call through `Leaf`.

#### Edge Case 7: Partial assignment through a base reference
- `Point3 a{x=1,z=1}, b{x=2,z=2}; Point& ref = a; ref = b;` calls `Point::operator=` (not virtual).
- `a` becomes `x=2 z=1`: a mixed object that never existed as a value.
- Virtual `operator=` does not fix it cleanly (the parameter type would have to be `const Base&`).
- Fix: make the base's copy assignment `protected` or `= delete`; use `clone()` for polymorphic copies.

#### Edge Case 8: Deleting through a base with a protected destructor
- `class Plugin { protected: ~Plugin() = default; ... };`
- `AudioPlugin a;` compiles: `~AudioPlugin` may call the protected base destructor.
- `Plugin* p = new AudioPlugin; delete p;` does not compile: "'constexpr Plugin::~Plugin()' is protected within this context".
- This is a feature: the base says "I am not an owner handle". GCC still warns about the non-virtual destructor in an abstract class before the access error.

### CODE_EXAMPLES: Practical Demonstrations

#### Example 1: Static type for lookup, dynamic type for virtual calls
- `sound()` is virtual and dispatches; `kind()` is non-virtual and is chosen by the static type.
- `typeid(*p)` on a polymorphic type reports the dynamic type.
```cpp
#include <iostream>
#include <memory>
#include <typeinfo>

struct Animal {
    Animal() { std::cout << "Animal()\n"; }
    virtual ~Animal() { std::cout << "~Animal\n"; }
    virtual const char* sound() const { return "..."; }
    const char* kind() const { return "animal"; }      // non-virtual
};

struct Dog : Animal {
    Dog() { std::cout << "Dog()\n"; }
    ~Dog() override { std::cout << "~Dog\n"; }
    const char* sound() const override { return "woof"; }
    const char* kind() const { return "dog"; }         // hides, does not override
};

int main() {
    std::unique_ptr<Animal> p = std::make_unique<Dog>();   // static type Animal
    std::cout << p->sound() << ' ' << p->kind() << '\n';
    std::cout << std::boolalpha << (typeid(*p) == typeid(Dog)) << '\n';
}
```
- Output:
```
Animal()
Dog()
woof animal
true
~Dog
~Animal
```
- The `unique_ptr<Animal>` destroys the `Dog` correctly only because `~Animal` is virtual.

#### Example 2: The dynamic type during construction and destruction
- A non-virtual helper in the base reports what a virtual call sees in each phase.
```cpp
#include <iostream>
#include <typeinfo>

struct Base {
    Base() { report("Base()"); }
    virtual ~Base() { report("~Base"); }
    void report(const char* where) const {
        std::cout << where << ": dynamic type = " << name() << '\n';
    }
    virtual const char* name() const { return "Base"; }
};

struct Middle : Base {
    Middle() { report("Middle()"); }
    ~Middle() override { report("~Middle"); }
    const char* name() const override { return "Middle"; }
};

struct Leaf : Middle {
    Leaf() { report("Leaf()"); }
    ~Leaf() override { report("~Leaf"); }
    const char* name() const override { return "Leaf"; }
};

int main() {
    Leaf obj;
    std::cout << "-- fully constructed: " << obj.name() << '\n';
}
```
- Output:
```
Base(): dynamic type = Base
Middle(): dynamic type = Middle
Leaf(): dynamic type = Leaf
-- fully constructed: Leaf
~Leaf: dynamic type = Leaf
~Middle: dynamic type = Middle
~Base: dynamic type = Base
```
- The object "grows" its dynamic type during construction and "shrinks" it during destruction. Each phase can only reach overrides whose members are alive.

#### Example 3: Hiding an overload set and restoring it with `using`
- `JsonParser` overrides one overload and loses the other; `XmlParser` re-exposes the set first.
```cpp
#include <iostream>

struct Parser {
    virtual ~Parser() = default;
    virtual void feed(int byte)          { std::cout << "Parser::feed(int) " << byte << '\n'; }
    virtual void feed(const char* text)  { std::cout << "Parser::feed(text) " << text << '\n'; }
};

// Bad: overrides one overload and hides the other.
struct JsonParser : Parser {
    void feed(int byte) override { std::cout << "JsonParser::feed(int) " << byte << '\n'; }
};

// Good: re-expose the whole overload set, then override what you need.
struct XmlParser : Parser {
    using Parser::feed;
    void feed(int byte) override { std::cout << "XmlParser::feed(int) " << byte << '\n'; }
};

int main() {
    JsonParser j;
    j.feed(65);
    // j.feed("{}");   // error: invalid conversion from 'const char*' to 'int'
    static_cast<Parser&>(j).feed("{}");   // through the base: visible, and not overridden

    XmlParser x;
    x.feed(66);
    x.feed("<a/>");                // visible again thanks to using Parser::feed
}
```
- Output:
```
JsonParser::feed(int) 65
Parser::feed(text) {}
XmlParser::feed(int) 66
Parser::feed(text) <a/>
```
- Uncommenting `j.feed("{}")` gives "invalid conversion from 'const char*' to 'int'": the only candidate is `JsonParser::feed(int)`.

#### Example 4: The virtual destructor that makes `unique_ptr<Base>` correct
- The derived class owns a 4 KB buffer; only a virtual base destructor gets it freed.
```cpp
#include <iostream>
#include <memory>
#include <vector>

struct Connection {
    virtual ~Connection() { std::cout << "~Connection\n"; }     // the one line that matters
    virtual void open() = 0;
};

struct TcpConnection : Connection {
    std::vector<char> buffer = std::vector<char>(4096);         // owned resource
    ~TcpConnection() override { std::cout << "~TcpConnection (buffer freed)\n"; }
    void open() override { std::cout << "tcp open\n"; }
};

int main() {
    std::unique_ptr<Connection> c = std::make_unique<TcpConnection>();
    c->open();
}   // unique_ptr<Connection> calls delete through Connection*
```
- Output:
```
tcp open
~TcpConnection (buffer freed)
~Connection
```
- Remove `virtual` from `~Connection`:
  - `~TcpConnection() override` now fails to compile ("marked 'override', but does not override"): `override` on a destructor is a cheap guard.
  - Without that `override`, it compiles with no warning (the `delete` is inside the `<memory>` system header) and prints only `tcp open` and `~Connection`. Under `-fsanitize=address`: `new-delete-type-mismatch`, "size of the allocated type: 32 bytes; size of the deallocated type: 8 bytes" (GCC 11, x86-64). The buffer leaks.

#### Example 5: Virtual copy with covariant returns
- A private covariant `do_clone()` plus a public non-virtual `clone()` returning `unique_ptr`.
- Copy assignment is deleted in the base so slicing assignment cannot compile.
```cpp
#include <iostream>
#include <memory>
#include <vector>

class Shape {
public:
    virtual ~Shape() = default;
    std::unique_ptr<Shape> clone() const { return std::unique_ptr<Shape>(do_clone()); }
    virtual double area() const = 0;
protected:
    Shape() = default;
    Shape(const Shape&) = default;              // derived classes may copy
    Shape& operator=(const Shape&) = delete;    // no slicing assignment
private:
    virtual Shape* do_clone() const = 0;        // covariant hook
};

class Rect final : public Shape {
public:
    Rect(double w, double h) : w_(w), h_(h) {}
    double area() const override { return w_ * h_; }
    std::unique_ptr<Rect> clone_rect() const { return std::unique_ptr<Rect>(do_clone()); }
private:
    Rect* do_clone() const override { return new Rect(*this); }   // covariant: Rect*
    double w_, h_;
};

class Circle final : public Shape {
public:
    explicit Circle(double r) : r_(r) {}
    double area() const override { return 3.0 * r_ * r_; }
private:
    Circle* do_clone() const override { return new Circle(*this); }
    double r_;
};

int main() {
    std::vector<std::unique_ptr<Shape>> shapes;
    shapes.push_back(std::make_unique<Rect>(2, 3));
    shapes.push_back(std::make_unique<Circle>(1));

    std::vector<std::unique_ptr<Shape>> copies;
    for (const auto& s : shapes) copies.push_back(s->clone());   // deep, type-preserving
    for (const auto& c : copies) std::cout << c->area() << ' ';
    std::cout << '\n';

    Rect r(1, 5);
    std::unique_ptr<Rect> r2 = r.clone_rect();    // no cast needed
    std::cout << r2->area() << '\n';
    // Shape s = r;  // error: Shape is abstract (and copy ctor is protected)
}
```
- Output:
```
6 3 
5
```
- `Rect::do_clone` returns `Rect*` although the base declares `Shape*`: legal covariance. Declaring it as `std::unique_ptr<Rect>` would fail with "invalid covariant return type".
- Raw `new` is confined to one line per class and immediately wrapped.

#### Example 6: Private virtual functions: access is static, dispatch is dynamic
- A base member calls a **private** virtual; the derived class overrides it (here even as public). Access is checked on the static type of the call, dispatch ignores access.
```cpp
#include <iostream>
#include <string>

class Exporter {
public:
    virtual ~Exporter() = default;
    std::string run(const std::string& doc) const { return "[" + body(doc) + "]"; }
private:
    virtual std::string body(const std::string& doc) const { return doc; }
};

class HtmlExporter : public Exporter {
public:                                    // the override may even be public
    std::string body(const std::string& doc) const override {
        return "<p>" + doc + "</p>";
    }
};

int main() {
    HtmlExporter html;
    const Exporter& base = html;
    std::cout << base.run("hi") << '\n';   // base member calls the private virtual
    std::cout << html.body("hi") << '\n';  // OK: access checked on HtmlExporter
    // base.body("hi");                    // error: 'body' is private within this context
}
```
- Output:
```
[<p>hi</p>]
<p>hi</p>
```
- Overriding a private virtual is legal: access controls who may **name** the function, not who may override it.
- `html.body("hi")` compiles because lookup uses `HtmlExporter`, where `body` is public; through `const Exporter&` the same call fails: "'virtual std::string Exporter::body(const string&) const' is private within this context".
- Changing access in an override is legal but confusing; keep the override private unless callers really need it.
- This is the mechanism behind the non-virtual interface idiom; the pattern itself (Template Method, NVI design) is in topic 12.

#### Example 7: `final` lets the compiler remove the dispatch
- Three functions that each call `read()`; the generated code differs only because of what the compiler can prove about the dynamic type.
```cpp
#include <iostream>

struct Sensor {
    virtual ~Sensor() = default;
    virtual int read() const = 0;
};

struct Thermo final : Sensor {               // final: no further overrider can exist
    int read() const override { return 21; }
};

struct Hygro : Sensor {                       // not final
    int read() const override { return 55; }
};

[[gnu::noinline]] int read_any(const Sensor& s) { return s.read(); }      // must dispatch
[[gnu::noinline]] int read_thermo(const Thermo& t) { return t.read(); }   // provably Thermo::read
[[gnu::noinline]] int read_hygro(const Hygro& h) { return h.read(); }     // could be a subclass

int main() {
    Thermo t;
    Hygro h;
    std::cout << read_any(t) + read_thermo(t) + read_hygro(h) << '\n';
}
```
- Output: `97`.
- `g++ -O2 -S` (GCC 11, x86-64):
  - `read_any`: `movq (%rdi), %rax` then `jmp *16(%rax)`: load vptr, indirect jump through slot 2.
  - `read_thermo`: `movl $21, %eax; ret`: devirtualized and inlined because `Thermo` is `final`.
  - `read_hygro`: loads the slot, compares it with `Hygro::read`, returns `55` inline if equal, otherwise jumps indirectly: speculative devirtualization.
- Optimizer output is compiler- and flag-specific; the language guarantee is only that the result is `97`.

### QUICK_REFERENCE: Cheat Sheet

#### Override checklist
| Must match | Example of a silent mismatch |
|---|---|
| Name | `Draw` vs `draw` |
| Parameter types | `int` vs `long`, `T` vs `const T&` |
| `const` / `volatile` | `f() const` vs `f()` |
| Ref-qualifier | `f() &` vs `f()` |
| Return type (or covariant pointer/reference) | `int` vs `long` is a hard error |
| `noexcept` (base noexcept requires overrider noexcept) | hard error |
- Always write `override` (or `final`) on overrides, including destructors.

#### What is decided statically vs dynamically
| Aspect | Decided by |
|---|---|
| Which name is found (hiding) | Static type |
| Overload resolution | Static type |
| Access check | Static type |
| Default arguments | Static type |
| Body of a virtual function | Dynamic type (final overrider) |
| `typeid` / `dynamic_cast` on polymorphic types | Dynamic type |
| Qualified call `Base::f()` | Static (no dispatch) |
| Calls inside a constructor/destructor of `X` | Dynamic type is `X` |

#### Destructor rules
| Base destructor | `delete basePtr` from outside | Use for |
|---|---|---|
| public virtual | Correct | Polymorphic owners (`unique_ptr<Base>`) |
| protected non-virtual | Compile error | Mixins, CRTP bases, "not an owner" bases |
| public non-virtual | Compiles, UB if derived | Only non-polymorphic value types |
| pure virtual `= 0` | Needs a definition anyway | Abstract class with no other pure function |

#### Implementation facts (GCC 11, x86-64 / Itanium ABI, not guaranteed)
| Fact | Value |
|---|---|
| vptr size / position | 8 bytes, offset 0 of each polymorphic subobject |
| `sizeof(struct{ virtual void f(); })` | 8 (1 without `virtual`) |
| vtable | One per class, read-only; slots for each virtual, offset-to-top, `type_info*` |
| Virtual destructor slots | Two: complete-object and deleting destructor |
| Pure virtual slot | `__cxa_pure_virtual`: "pure virtual method called", then terminate |
| vptr during construction | Rewritten by each constructor/destructor to its own class's vtable |

#### Interview one-liners
| Question | Answer |
|---|---|
| Static vs dynamic type? | Compile-time type of the expression vs type of the most-derived object |
| Does C++ require a vtable? | No; it specifies dispatch behaviour only |
| What does `override` guarantee? | Compile error if the function does not override a base virtual |
| `final` uses? | Stop further overriding or derivation; enables devirtualization |
| Non-virtual destructor + `delete basePtr`? | Undefined behaviour; typically derived cleanup is skipped |
| Virtual call in a constructor? | Reaches the override of the class being constructed, never more derived |
| Pure virtual with a body? | Legal; derived classes can call `Base::f()` explicitly |
| Pure virtual destructor? | Legal, but must be defined |
| Default argument on a virtual? | Taken from the static type |
| Why can't constructors be virtual? | No object (and no dynamic type) exists yet; use clone or a factory |
| Virtual member template? | Not allowed |
| Slicing? | Copying a derived object into a base object keeps only the base part |
| Cost of a virtual call? | Indirect branch plus lost inlining; devirtualized when the type is provable |
