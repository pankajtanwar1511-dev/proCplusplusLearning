## TOPIC: Object Layout, Multiple and Virtual Inheritance

### PRACTICE_TASKS: Output Prediction and Bug Hunting

#### Q1
```cpp
// Q: What does this print on x86-64 with GCC or Clang (Itanium ABI)?
#include <iostream>

struct A { virtual void fa() {} int a = 0; };
struct B { virtual void fb() {} int b = 0; };
struct C : A, B {
    void fa() override {}
    void fb() override {}
    int c = 0;
};

int main() {
    C obj;
    A* pa = &obj;
    B* pb = &obj;
    const char* base = reinterpret_cast<const char*>(&obj);
    std::cout << sizeof(A) << ' ' << sizeof(C) << '\n';
    std::cout << reinterpret_cast<const char*>(pa) - base << ' '
              << reinterpret_cast<const char*>(pb) - base << ' '
              << reinterpret_cast<const char*>(&obj.c) - base << '\n';
}
```

**Answer:**
```
16 32
0 16 28
```

**Explanation:**
- `A` = vptr (8) + `int` (4) + 4 bytes tail padding = 16; same for `B`.
- `A` is the primary base at offset 0 and shares `C`'s vptr. `B` follows at 16 with its own vptr.
- `c` goes into `B`'s tail padding at 28, so `C` is 32 bytes, not 40.
- Both GCC 11 and Clang 14 printed the same: they share the Itanium ABI. MSVC lays this out differently.
- **Key Concept:** In multiple inheritance each polymorphic base keeps its own vptr, and a pointer to a non-primary base is offset into the object.

---

#### Q2
```cpp
// Q: Does this compile?
#include <iostream>

struct Device { int id = 0; };
struct Input : Device {};
struct Output : Device {};
struct Terminal : Input, Output {};

int main() {
    Terminal t;
    t.id = 7;
    std::cout << t.id << '\n';
}
```

**Answer:**
```
Compile error: request for member 'id' is ambiguous (reported for both uses of t.id)
```

**Explanation:**
- `Terminal` contains two `Device` subobjects, one through `Input` and one through `Output`, so there are two `id` members.
- Fixes, depending on intent:
  - Two independent ids: name the path, `t.Input::id = 7;`.
  - One shared id: `struct Input : virtual Device {}` and `struct Output : virtual Device {}`.
- `Device* d = &t;` is also an error: "'Device' is an ambiguous base of 'Terminal'".
- **Key Concept:** A plain diamond duplicates the common base; access to it must say which copy.

---

#### Q3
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

---

#### Q4
```cpp
// Q: What does this print?
#include <iostream>

struct Log { Log(const char* s) { std::cout << s << ' '; } };

struct A { Log l{"A"}; };
struct V { Log l{"V"}; };
struct B : A, virtual V { Log l{"B"}; };
struct C : virtual V { Log l{"C"}; };
struct D : B, C { Log l{"D"}; };

int main() {
    D d;
    std::cout << '\n';
}
```

**Answer:**
```
V A B C D 
```

**Explanation:**
- All virtual bases of the complete object are constructed first: `V` (once, shared by `B` and `C`).
- Then direct non-virtual bases in declaration order: `B` (which constructs its own non-virtual base `A`, then its member), then `C`.
- Then `D`'s own member.
- `A` is listed before `V` inside `B`, but virtual bases still come first.
- **Key Concept:** Construction order: virtual bases (depth-first, left to right), then direct bases, then members.

---

#### Q5
```cpp
// Q: Which cast compiles?
#include <iostream>

struct Node { virtual ~Node() = default; };
struct Leaf : virtual Node { int value = 42; };

int main() {
    Leaf leaf;
    Node* n = &leaf;
    Leaf* a = dynamic_cast<Leaf*>(n);
    Leaf* b = static_cast<Leaf*>(n);
    std::cout << a->value << b->value << '\n';
}
```

**Answer:**
```
Compile error on the static_cast: cannot convert from pointer to base class 'Node' to pointer to derived class 'Leaf' because the base is virtual
```

**Explanation:**
- Where the `Node` subobject sits relative to the start of the object depends on the complete type, so no compile-time offset exists for `static_cast` to subtract.
- `dynamic_cast` reads the offsets at run time (it needs `Node` to be polymorphic, which the virtual destructor provides).
- A C-style cast `(Leaf*)n` fails with the same message.
- Removing the `static_cast` line, the program prints `42`.
- **Key Concept:** Downcasting from a virtual base requires `dynamic_cast`.

---

#### Q6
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

---

#### Q7
```cpp
// Q: What happens?
#include <iostream>

struct Named { int name_id = 1; };
struct Sized { int size = 2; };               // no virtual destructor
struct Image : Named, Sized { int pixels = 3; };

int main() {
    Sized* s = new Image;
    std::cout << s->size << '\n';
    delete s;
}
```

**Answer:**
```
Undefined behaviour. Observed (GCC 11, glibc):
2
free(): invalid pointer
(abort, exit status 134)
```

**Explanation:**
- `s` points 4 bytes into the allocation (the `Sized` subobject after `Named`).
- `delete s` with a non-virtual destructor treats `s` as the start of a `Sized` allocation and passes it to `operator delete`, an address `malloc` never returned.
- ASan: "attempting free on address which was not malloc()-ed".
- With `virtual ~Sized()`, the deleting destructor (through a thunk) adjusts back to the start of the `Image` and frees the right block.
- **Key Concept:** In multiple inheritance a missing virtual destructor corrupts deallocation, not just cleanup.

**Fixed Version:**
```cpp
#include <iostream>
#include <memory>

struct Named { virtual ~Named() = default; int name_id = 1; };
struct Sized { virtual ~Sized() = default; int size = 2; };
struct Image : Named, Sized { int pixels = 3; };

int main() {
    std::unique_ptr<Sized> s = std::make_unique<Image>();
    std::cout << s->size << '\n';   // 2, and the Image is destroyed correctly
}
```

---

#### Q8
```cpp
// Q: What does this print?
#include <iostream>

struct Printable { virtual ~Printable() = default; virtual void show() const = 0; };
struct Debuggable { virtual ~Debuggable() = default; virtual void show() const = 0; };

struct Report : Printable, Debuggable {
    void show() const override { std::cout << "Report::show\n"; }
};

int main() {
    Report r;
    Printable& p = r;
    Debuggable& d = r;
    p.show();
    d.show();
}
```

**Answer:**
```
Report::show
Report::show
```

**Explanation:**
- One function with the matching signature overrides `show` in both bases; `Report` is not abstract.
- The call through `Debuggable&` goes through `Report`'s secondary vtable and a thunk that adjusts `this` back to the start of `Report`.
- If the two interfaces meant different things by `show`, there is no syntax to implement them separately; split with intermediate adapter classes.
- **Key Concept:** A single final overrider can satisfy the same virtual function from several bases.

---

#### Q9
```cpp
// Q: Does this compile?
#include <iostream>

struct Timer { void reset() { std::cout << "Timer::reset\n"; } };
struct Counter { void reset(int to) { std::cout << "Counter::reset " << to << '\n'; } };
struct Stopwatch : Timer, Counter {};

int main() {
    Stopwatch s;
    s.reset();
}
```

**Answer:**
```
Compile error: request for member 'reset' is ambiguous
(candidates are: 'void Counter::reset(int)' and 'void Timer::reset()')
```

**Explanation:**
- Name lookup must find `reset` in exactly one class before overload resolution starts. It finds it in two bases: ambiguous, even though only `Timer::reset()` takes zero arguments.
- Fix: put `using Timer::reset; using Counter::reset;` in `Stopwatch`. Both become one overload set in `Stopwatch`'s scope, and `s.reset()` picks `Timer::reset`.
- Or call explicitly: `s.Timer::reset();`.
- **Key Concept:** Lookup ambiguity across bases happens before overload resolution.

**Fixed Version:**
```cpp
#include <iostream>

struct Timer { void reset() { std::cout << "Timer::reset\n"; } };
struct Counter { void reset(int to) { std::cout << "Counter::reset " << to << '\n'; } };
struct Stopwatch : Timer, Counter {
    using Timer::reset;
    using Counter::reset;
};

int main() {
    Stopwatch s;
    s.reset();       // Timer::reset
    s.reset(5);      // Counter::reset 5
}
```

---

#### Q10
```cpp
// Q: What does this print?
#include <iostream>

struct Clock { virtual ~Clock() = default; long ticks = 0; };
struct Alarm { virtual ~Alarm() = default; bool armed = false; };
struct Watch : Clock, Alarm {};

Alarm* as_alarm(Watch* w) { return w; }

int main() {
    Watch w;
    Watch* none = nullptr;
    std::cout << std::boolalpha
              << (as_alarm(&w) == nullptr) << ' '
              << (as_alarm(none) == nullptr) << ' '
              << (static_cast<void*>(as_alarm(&w)) == static_cast<void*>(&w)) << '\n';
}
```

**Answer:**
```
false true false
```

**Explanation:**
- `Alarm` is a secondary base, so `Watch*` to `Alarm*` adds the `Alarm` offset (16 on x86-64).
- For a null `Watch*` the result must be null, not `0x10`: the compiler emits a null check around the addition, so `as_alarm(nullptr) == nullptr`.
- As `void*`, the adjusted pointer differs from `&w`.
- **Key Concept:** Base conversions in multiple inheritance adjust non-null pointers and preserve null.

---

#### Q11
```cpp
// Q: What does this print?
#include <iostream>

struct Device { int id = 0; };
struct Input : Device {};
struct Output : Device {};
struct Terminal : Input, Output {};

int main() {
    Terminal t;
    t.Input::id = 7;
    Device* d = static_cast<Input*>(&t);
    std::cout << t.Output::id << ' ' << d->id << ' ' << sizeof(Terminal) << '\n';
}
```

**Answer:**
```
0 7 8
```

**Explanation:**
- Without virtual inheritance, `Terminal` has two `Device` subobjects; `t.Input::id` and `t.Output::id` are different ints.
- Writing through the `Input` path leaves the `Output` copy at `0`.
- Converting through `Input*` first makes the conversion to `Device*` unambiguous; `d` points to the `Input` copy, which holds `7`.
- `sizeof(Terminal)` is 8: two 4-byte `Device` subobjects (typical x86-64).
- **Key Concept:** Qualified names select one path through a plain diamond; the two copies never synchronize.

---
