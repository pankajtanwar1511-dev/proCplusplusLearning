## TOPIC: Inheritance and Virtual Dispatch

### PRACTICE_TASKS: Output Prediction and Bug Hunting

#### Q1
```cpp
// Q: What does this print?
#include <iostream>

struct Base {
    Base() { hello(); }
    virtual ~Base() { hello(); }
    virtual void hello() const { std::cout << "Base\n"; }
};

struct Derived : Base {
    Derived() { hello(); }
    ~Derived() override { hello(); }
    void hello() const override { std::cout << "Derived\n"; }
};

int main() {
    Derived d;
}
```

**Answer:**
```
Base
Derived
Derived
Base
```

**Explanation:**
- `Base()` runs first; during it the object's dynamic type is `Base`, so `hello()` reaches `Base::hello`.
- `Derived()` runs next; now the dynamic type is `Derived`.
- At the end of `main`, `~Derived` runs while the object is still a `Derived`, then `~Base` runs after the derived part is gone, so it is a `Base` again.
- Itanium ABI mechanism: every constructor and destructor stores its own class's vtable into the vptr.
- **Key Concept:** Inside `X`'s constructor or destructor, virtual calls behave as if the object were exactly an `X`.

---

#### Q2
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

---

#### Q3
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

---

#### Q4
```cpp
// Q: What does this print?
#include <iostream>

struct Logger {
    virtual ~Logger() = default;
    virtual void log(int code) { std::cout << "Logger::log(int) " << code << '\n'; }
};

struct FileLogger : Logger {
    using Logger::log;
    void log(double value) { std::cout << "FileLogger::log(double) " << value << '\n'; }
};

int main() {
    FileLogger f;
    f.log(7);
    f.log(7.5);
}
```

**Answer:**
```
Logger::log(int) 7
FileLogger::log(double) 7.5
```

**Explanation:**
- `using Logger::log;` brings `log(int)` into `FileLogger`'s scope, so both overloads are candidates.
- `f.log(7)`: `log(int)` is an exact match and wins over the conversion to `double`.
- `f.log(7.5)`: exact match for `log(double)`.
- The `log(int)` call is still a virtual call on an object whose final overrider is `Logger::log(int)`.
- **Key Concept:** A using-declaration turns hiding back into overloading across the base and derived scopes.

---

#### Q5
```cpp
// Q: What does this print?
#include <iostream>

struct Widget {
    virtual ~Widget() = default;
    virtual const char* name() const { return "Widget"; }
};

struct Button : Widget {
    const char* name() const override { return "Button"; }
};

void by_value(Widget w) { std::cout << w.name() << '\n'; }
void by_ref(const Widget& w) { std::cout << w.name() << '\n'; }

int main() {
    Button b;
    by_value(b);
    by_ref(b);
    Widget copy = b;
    std::cout << copy.name() << '\n';
}
```

**Answer:**
```
Widget
Button
Widget
```

**Explanation:**
- `by_value(b)` constructs a new `Widget` from the `Widget` subobject of `b`: slicing. Its dynamic type is `Widget`.
- `by_ref(b)` binds to the existing `Button`, so dispatch reaches `Button::name`.
- `Widget copy = b;` is the same slicing as the by-value parameter.
- `b` itself is unchanged; slicing creates a new, smaller object.
- **Key Concept:** Polymorphism needs a pointer or reference; a base-class value is just a base.

---

#### Q6
```cpp
// Q: What does this print?
#include <iostream>

struct Point {
    int x = 0;
    virtual ~Point() = default;
    virtual void show() const { std::cout << "Point x=" << x << '\n'; }
};

struct Point3 : Point {
    int z = 0;
    void show() const override { std::cout << "Point3 x=" << x << " z=" << z << '\n'; }
};

int main() {
    Point3 a;  a.x = 1; a.z = 1;
    Point3 b;  b.x = 2; b.z = 2;
    Point& ref = a;
    ref = b;
    a.show();
}
```

**Answer:**
```
Point3 x=2 z=1
```

**Explanation:**
- `ref = b;` calls `Point::operator=(const Point&)`: copy assignment is not virtual and the static type of `ref` is `Point&`.
- Only the `Point` part of `a` is overwritten (`x = 2`); `z` keeps `1`.
- `a` now holds a combination that never existed as a value: a silent logic bug.
- Prevention: make the base's copy assignment `protected` or `= delete` in polymorphic hierarchies.
- **Key Concept:** Assignment through a base reference slices the assignment, not just the copy.

---

#### Q7
```cpp
// Q: Does this compile? If not, why, and what would happen without `override`?
#include <iostream>

struct Sensor {
    virtual ~Sensor() = default;
    virtual int read() const { return 0; }
};

struct TempSensor : Sensor {
    int read() override { return 21; }
};

int main() {
    TempSensor t;
    const Sensor& s = t;
    std::cout << s.read() << '\n';
}
```

**Answer:**
```
Compile error: 'int TempSensor::read()' marked 'override', but does not override
```

**Explanation:**
- The base function is `read() const`; the derived one is non-const, so the signatures differ.
- Without `override` the program compiles and prints `0`: `TempSensor::read` is a new function that hides the base one, and `s.read()` calls `Sensor::read`.
- `override` turns a silent run-time bug into a compile error.
- **Key Concept:** Signatures must match exactly, including `const`; write `override` on every override.

**Fixed Version:**
```cpp
#include <iostream>

struct Sensor {
    virtual ~Sensor() = default;
    virtual int read() const { return 0; }
};

struct TempSensor : Sensor {
    int read() const override { return 21; }
};

int main() {
    TempSensor t;
    const Sensor& s = t;
    std::cout << s.read() << '\n';   // 21
}
```

---

#### Q8
```cpp
// Q: Does this compile?
#include <iostream>

struct Base {
    virtual ~Base() = default;
};

struct Leaf : Base {
    ~Leaf() final = default;
};

struct MoreLeaf : Leaf {
    int extra = 0;
};

int main() {
    MoreLeaf m;
    std::cout << m.extra << '\n';
}
```

**Answer:**
```
Compile error: virtual function 'virtual constexpr MoreLeaf::~MoreLeaf()' overriding final function
```

**Explanation:**
- A destructor can be `final` (it is virtual because `~Base` is virtual).
- `MoreLeaf` writes no destructor, but the compiler declares one implicitly, and that implicit destructor overrides `~Leaf`: error.
- So a `final` destructor makes the class impossible to derive from, just like `struct Leaf final`.
- **Key Concept:** Destructors can be `final`; prefer `final` on the class to say the same thing clearly.

---

#### Q9
```cpp
// Q: Which numbered line fails to compile, and why?
#include <iostream>

class Plugin {
protected:
    ~Plugin() = default;
public:
    virtual void run() = 0;
};

class AudioPlugin : public Plugin {
public:
    void run() override { std::cout << "audio\n"; }
};

int main() {
    AudioPlugin a;          // (1)
    a.run();
    Plugin* p = new AudioPlugin;
    p->run();
    delete p;               // (2)
}
```

**Answer:**
```
Line (2): 'constexpr Plugin::~Plugin()' is protected within this context
```

**Explanation:**
- Line (1) is fine: `~AudioPlugin` (implicit, public) calls the protected `~Plugin` as part of destroying its base subobject.
- Line (2): `delete p` needs to call the destructor of the static type `Plugin` from `main`, which has no access.
- GCC also warns first: "deleting object of abstract class type 'Plugin' which has non-virtual destructor will cause undefined behavior".
- This is the "protected non-virtual destructor" design: the base is not meant to own or be deleted through.
- **Key Concept:** A base destructor should be public and virtual, or protected and non-virtual.

---

#### Q10
```cpp
// Q: What does this print?
#include <iostream>
#include <string>

struct Shape {
    virtual ~Shape() = default;
    virtual std::string name() const { return "shape"; }
};

struct Circle : Shape {
    std::string name() const override { return "circle"; }
};

std::ostream& operator<<(std::ostream& os, const Shape& s) {
    return os << "Shape(" << s.name() << ")";
}

std::ostream& operator<<(std::ostream& os, const Circle&) {
    return os << "Circle!";
}

int main() {
    Circle c;
    const Shape& ref = c;
    std::cout << c << ' ' << ref << '\n';
}
```

**Answer:**
```
Circle! Shape(circle)
```

**Explanation:**
- `operator<<` is a free function, so the overload is chosen by overload resolution on the **static** type of the argument. `c` is a `Circle`: the `Circle` overload wins. `ref` is a `const Shape&`: the `Shape` overload is chosen, even though the object is a `Circle`.
- Inside the `Shape` overload, `s.name()` is a virtual call, so it still reaches `Circle::name`: the same object prints through two different code paths.
- Only member functions declared `virtual` dispatch on the dynamic type; free functions, operators and overloads never do.
- Idiom: one `operator<<` for the whole hierarchy that calls a virtual `print(std::ostream&)`; derived classes override `print`, never the operator.
- **Key Concept:** Overloads are picked at compile time from the static type; put the polymorphism in a virtual member that the single operator calls.

**Fixed Version:**
```cpp
#include <iostream>
#include <string>

struct Shape {
    virtual ~Shape() = default;
    virtual void print(std::ostream& os) const { os << "Shape"; }
    friend std::ostream& operator<<(std::ostream& os, const Shape& s) {
        s.print(os);                       // one operator, virtual hook inside
        return os;
    }
};

struct Circle : Shape {
    void print(std::ostream& os) const override { os << "Circle!"; }
};

int main() {
    Circle c;
    const Shape& ref = c;
    std::cout << c << ' ' << ref << '\n';   // Circle! Circle!
}
```

---

#### Q11
```cpp
// Q: What does this print? Is it correct?
#include <iostream>

struct Base {
    int id = 1;
    virtual ~Base() = default;
    virtual int value() const { return id; }
};

struct Derived : Base {
    long extra = 100;
    int value() const override { return id + static_cast<int>(extra); }
};

int sum(const Base* items, int n) {
    int total = 0;
    for (int i = 0; i < n; ++i) total += items[i].value();
    return total;
}

int main() {
    Derived arr[3];
    std::cout << sum(arr, 3) << '\n';
}
```

**Answer:**
```
Undefined behaviour. Observed (GCC 11, x86-64): segmentation fault, nothing printed.
```

**Explanation:**
- `arr` decays to `Derived*`, then converts to `const Base*` without any warning.
- `items[i]` steps by `sizeof(Base)` (16), but the elements are `sizeof(Derived)` (24) apart (typical x86-64), so `items[1]` points into the middle of `arr[0]`.
- The "vptr" read there is `arr[0].extra`, so the virtual call jumps to garbage. UBSan: "member call on address ... which does not point to an object of type 'Base'", "object has invalid vptr".
- With `int extra` instead of `long`, the member fits into `Base`'s tail padding, both sizes are 16, and the program printed `303`: the bug hides until the layout changes.
- **Key Concept:** Arrays are not polymorphic; pass `std::span<const Derived>` or an array of pointers.

---

#### Q12
```cpp
// Q: What happens when this runs?
#include <iostream>

struct Task {
    Task() { start(); }
    virtual ~Task() = default;
    void start() { std::cout << "starting\n"; step(); }
    virtual void step() = 0;
};

struct PrintTask : Task {
    void step() override { std::cout << "step\n"; }
};

int main() {
    PrintTask t;
    std::cout << "done\n";
}
```

**Answer:**
```
Undefined behaviour. Observed (GCC 11, libstdc++):
starting
pure virtual method called
terminate called without an active exception
(abort, exit status 134)
```

**Explanation:**
- During `Task()` the dynamic type is `Task`, whose `step` is pure. The call goes through the vtable, whose slot holds `__cxa_pure_virtual`, which prints the message and terminates.
- Calling `step()` directly in the constructor would instead give a warning "pure virtual 'virtual void Task::step()' called from constructor" and a link error, because GCC emits a direct call to the undefined `Task::step`.
- The indirect version gets past the compiler and the linker, which is why it shows up in production.
- **Key Concept:** A base constructor cannot use derived behaviour; construct first, then call the virtual (factory or two-phase init).

**Fixed Version:**
```cpp
#include <iostream>
#include <memory>

struct Task {
    virtual ~Task() = default;
    void start() { std::cout << "starting\n"; step(); }
    virtual void step() = 0;
};

struct PrintTask : Task {
    void step() override { std::cout << "step\n"; }
};

template <class T>
std::unique_ptr<T> make_started() {
    auto t = std::make_unique<T>();   // fully constructed first
    t->start();                       // now dispatch reaches T::step
    return t;
}

int main() {
    auto t = make_started<PrintTask>();
    std::cout << "done\n";
}
```

---

#### Q13
```cpp
// Q: Does this compile? If yes, what does it print?
#include <iostream>

class Renderer {
public:
    virtual ~Renderer() = default;
    void render() { draw(); }
private:
    virtual void draw() { std::cout << "Renderer::draw\n"; }
};

class GlRenderer : public Renderer {
public:
    void draw() override { std::cout << "GlRenderer::draw\n"; }
};

int main() {
    GlRenderer gl;
    Renderer& r = gl;
    r.render();
    gl.draw();
}
```

**Answer:**
```
GlRenderer::draw
GlRenderer::draw
```

**Explanation:**
- A private virtual can be overridden; access controls naming, not overriding.
- `r.render()` is public; inside it `draw()` dispatches to `GlRenderer::draw`.
- `gl.draw()` compiles because access is checked against the static type `GlRenderer`, where `draw` is public.
- `r.draw()` would not compile: "'virtual void Renderer::draw()' is private within this context".
- **Key Concept:** Access is checked statically on the static type; dispatch ignores access. This is what NVI relies on.

---

#### Q14
```cpp
// Q: What does this print?
#include <iostream>

struct Base {
    virtual ~Base() = default;
    virtual void tick() { std::cout << "Base::tick\n"; }
    void run() { tick(); Base::tick(); }
};

struct Timer : Base {
    void tick() override { std::cout << "Timer::tick\n"; }
};

int main() {
    Timer t;
    Base* b = &t;
    b->run();
    b->Base::tick();
}
```

**Answer:**
```
Timer::tick
Base::tick
Base::tick
```

**Explanation:**
- Unqualified `tick()` inside `run` is a virtual call: `Timer::tick`.
- `Base::tick()` is a qualified name: no dispatch, exactly `Base::tick`.
- `b->Base::tick()` is the same from outside the class.
- Casting instead (`static_cast<Base*>(this)->tick()`) would still dispatch to `Timer::tick`.
- **Key Concept:** Qualification, not the pointer type, turns off virtual dispatch.

---

#### Q15
```cpp
// Q: What does this print?
#include <iostream>
#include <memory>
#include <vector>

struct Shape {
    virtual ~Shape() = default;
    virtual const char* kind() const { return "shape"; }
};
struct Square : Shape {
    const char* kind() const override { return "square"; }
};

int main() {
    std::vector<Shape> values;
    values.push_back(Square{});
    std::vector<std::unique_ptr<Shape>> owners;
    owners.push_back(std::make_unique<Square>());
    std::cout << values[0].kind() << ' ' << owners[0]->kind() << '\n';
}
```

**Answer:**
```
shape square
```

**Explanation:**
- `std::vector<Shape>` stores `Shape` objects; `push_back(Square{})` copy-constructs a `Shape` from the temporary's base part: slicing, no diagnostic.
- `std::vector<std::unique_ptr<Shape>>` stores pointers to complete `Square` objects, so dispatch works.
- Trade-off: one heap allocation and one pointer indirection per element; for a closed set of types `std::vector<std::variant<...>>` keeps values contiguous.
- Making `Shape` abstract (a pure virtual) would turn the first container into a compile error, which is often what you want.
- **Key Concept:** Containers of a polymorphic base type by value always slice.

---
