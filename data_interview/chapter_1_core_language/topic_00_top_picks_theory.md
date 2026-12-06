## TOPIC: Top 50: Must-Know Core Language and Object Model Interview Questions

### THEORY_SECTION: Start Here

#### 1. How to use this list
- The 52 highest-value items from this chapter: 26 interview questions and 26 code puzzles.
- Every topic in the chapter is represented, so this list doubles as a fast revision pass before an interview.
- Each item is built around a misconception that many engineers hold. Answer it yourself before revealing the answer.
- Every answer ends with a "Deep dive" pointer to the full topic for more questions on the same idea.
- Interview Q&A tab: conceptual and design questions. Practice Tasks tab: output prediction and bug hunting.

#### 2. Coverage map
| Topic | Interview questions | Code puzzles |
|---|---|---|
| 1. auto, decltype and Type Deduction | 2 | 2 |
| 2. Forwarding References and Perfect Forwarding | 2 | 2 |
| 3. Lambdas, Captures and Closures | 2 | 2 |
| 4. std::function, Function Pointers and Invoke | 2 | 2 |
| 5. Inheritance and Virtual Dispatch | 2 | 2 |
| 6. Object Layout, Multiple and Virtual Inheritance | 2 | 2 |
| 7. Casts, RTTI and Implicit Conversions | 2 | 2 |
| 8. Exceptions and noexcept | 2 | 2 |
| 9. Linkage, ODR and inline | 2 | 2 |
| 10. Undefined Behaviour and Debugging Tools | 2 | 2 |
| 11. Modern C++ Language Features (C++11 to C++23) | 2 | 2 |
| 12. Design Patterns in Modern C++ | 2 | 2 |
| 13. SOLID and Class Design | 2 | 2 |
| **Total** | **26** | **26** |

#### 3. Suggested order
- First pass: the Practice Tasks tab, top to bottom. Predict each output before revealing it.
- Second pass: the Interview Q&A tab. Say each answer out loud in under a minute, then compare.
- Any item you miss: open its Deep dive topic and work through that topic's full question set.

### EDGE_CASES: The Traps That Catch the Most Engineers

#### Edge Case 1: One brace, two meanings
- `auto a = {5};` is `std::initializer_list<int>`, `auto b{5};` is `int`. Same characters, different types.
- `auto c{1, 2};` fails ("direct-list-initialization of 'auto' requires exactly one element"); `auto d = {1, 2.0};` fails (element types conflict).
- Passing `a` to a function expecting `int` fails with a confusing error far from the declaration.
- Rule: write `auto x = 5;` for a value and `std::initializer_list<int> il = {...};` (or a container) when you mean a list.
- Deep dive: Topic 1, auto, decltype and Type Deduction

#### Edge Case 2: Forwarding twice
- `sink(std::forward<T>(s)); sink(std::forward<T>(s));` with an rvalue `std::string` argument: the first call moves the string out, the second receives an empty (moved-from, in practice empty) string.
- With an lvalue argument both calls copy, so the bug hides in tests that pass lvalues.
- Rule: forward only at the last use. Same for loops: forwarding inside a loop body moves on the first iteration.
- Deep dive: Topic 2, Forwarding References and Perfect Forwarding

#### Edge Case 3: Returning a lambda that captures a local by reference
- `auto make() { int count = 0; return [&] { return ++count; }; }` compiles without a warning on GCC 11.
- The closure holds a reference to `count`, which dies when `make` returns: every call is UB.
- Wrapping it in `std::function` does not help: the wrapper owns the closure, not the variables the closure refers to.
- Fix: capture by value (`[count]() mutable`) or `[count = 0]() mutable { return ++count; }`.
- Deep dive: Topic 3, Lambdas, Captures and Closures

#### Edge Case 4: Calling an empty std::function
- `std::function<void()> f; f();` throws `std::bad_function_call` ("bad_function_call" from `what()` in libstdc++).
- Same after `f = nullptr;` and after constructing from a null function pointer.
- Guard with `if (f) f();`, or make the empty state impossible (require a callback in the constructor).
- Contrast: `std::move_only_function` has the same `operator bool`, but calling it empty is UB.
- Deep dive: Topic 4, std::function, Function Pointers and Invoke

#### Edge Case 5: A missing `const` silently creates a new function
- Base: `virtual int read() const;`. Derived: `int read();` (no `const`).
- This is a new, unrelated function that hides the base one. Through `const Sensor&`, `s.read()` calls `Sensor::read` and returns `0`.
- With `override`: compile error "'int TempSensor::read()' marked 'override', but does not override". This is why every override should carry `override` (or `final`).
- Same trap with `&` / `&&` qualifiers, `int` vs `long` parameters, and a parameter made `const&` in one class but by value in the other.
- Deep dive: Topic 5, Inheritance and Virtual Dispatch

#### Edge Case 6: Deleting through a second base without a virtual destructor
- `Sized* s = new Image; delete s;` where `Sized` is the second base and nothing is virtual.
- `s` is `allocation + 4`; `delete s` passes that pointer to `operator delete`. Observed: glibc aborts with `free(): invalid pointer`; ASan: "attempting free on address which was not malloc()-ed".
- With a virtual destructor the deleting-destructor thunk adjusts back to the complete object first and everything works.
- This is the MI version of topic 05's "non-virtual destructor is UB": here the symptom is a crash instead of a leak.
- Deep dive: Topic 6, Object Layout, Multiple and Virtual Inheritance

#### Edge Case 7: Implicit operator bool makes nonsense compile
- `struct Handle { operator bool() const { return fd >= 0; } int fd; };`
- `Handle h{3}; int n = h + 1;` compiles and gives `2`. `h == other_handle` compares two `bool`s. `std::cout << h` prints `1`.
- `explicit operator bool()` keeps `if (h)` and `!h` working but rejects all three.
- Deep dive: Topic 7, Casts, RTTI and Implicit Conversions

#### Edge Case 8: Base handler before derived handler
```cpp
try {
    parseConfig();
} catch (const std::exception& e) {        // catches everything derived too
    report(e);
} catch (const std::runtime_error& e) {    // unreachable
    retry();
}
```
- GCC warns (`-Wexceptions`, on by default): "exception of type 'std::runtime_error' will be caught by earlier handler", with a note pointing at the `std::exception` handler.
- Order handlers from most derived to most general, with `catch (...)` last.
- Deep dive: Topic 8, Exceptions and noexcept

#### Edge Case 9: `const` at namespace scope is per TU
- `const int limit = 5;` in a header: each TU has its own `limit` (`nm` shows a local `r` symbol), so `&limit` differs between TUs.
- `extern const int limit;` in another TU fails to link if the definition is a plain `const` (internal): "undefined reference to `limit`".
- C++17 `inline constexpr int limit = 5;`: one object, external linkage.
- Deep dive: Topic 9, Linkage, ODR and inline

#### Edge Case 10: assert with side effects disappears in release
- `assert(load_config());` calls `load_config()` in debug builds only. With `-DNDEBUG` the macro expands to nothing, so the configuration is never loaded.
- Verified: debug build printed `loaded=42`, `-O2 -DNDEBUG` printed `loaded=0`.
- Rule: assertions test conditions; they never perform work. Write `bool ok = load_config(); assert(ok);` (and mark `ok` `[[maybe_unused]]`).
- Deep dive: Topic 10, Undefined Behaviour and Debugging Tools

#### Edge Case 11: The initializer_list constructor wins, or does not
- `std::vector<int>{3, 4}` has 2 elements; `std::vector<int>(3, 4)` has 3.
- `std::vector<std::string>{3}` has **3** empty strings: `3` cannot convert to `std::string`, so the list constructor is not viable and the size constructor is chosen. `std::vector<std::string>{3, "x"}` similarly gives 3 copies of `"x"`.
- So the same braces mean "elements" for `vector<int>` and "count" for `vector<string>`: a refactor that changes the element type silently changes the meaning.
- Generic code is most exposed: `T{args...}` in a factory behaves differently per `T`. Standard factories such as `make_unique` use parentheses for this reason.
- Deep dive: Topic 11, Modern C++ Language Features (C++11 to C++23)

#### Edge Case 12: Subscribing during notification
- `for (auto* o : observers_) o->update();` while some `update()` calls `subject.subscribe(...)`.
- `push_back` may reallocate the vector; the range-for keeps using the old `begin`/`end` iterators: undefined behaviour (ASan: heap-use-after-free, practice Q3).
- Even without reallocation, whether the new observer is called in this round depends on capacity: an unstable rule.
- Fix: iterate over a snapshot copy, or defer subscriptions until the notification ends.
- Deep dive: Topic 12, Design Patterns in Modern C++

#### Edge Case 13: Shallow const through a pimpl or injected pointer
- `void Widget::render() const { p_->draws++; }` compiles: in a `const` member function `p_` is a `const std::unique_ptr<Impl>`, but `operator->` returns `Impl*`, not `const Impl*`.
- Same for any injected dependency held by pointer: a `const` method can call non-const methods on it.
- Consequence: `const` no longer means "no observable change"; a `const` method may not be safe to call concurrently even though `const` member functions are expected to be thread-safe for reading.
- Fix: private `Impl& impl()` / `const Impl& impl() const` accessors used everywhere, or `std::experimental::propagate_const<std::unique_ptr<Impl>>` (practice Q6).
- Deep dive: Topic 13, SOLID and Class Design

### CODE_EXAMPLES: Patterns Worth Memorizing

#### Example 1: `[this]` vs `[*this]` for a callback that outlives the object
- `[*this]` (C++17) stores a copy of the object, so the callback is safe after the original dies.
```cpp
#include <functional>
#include <iostream>
#include <string>

class Sensor {
    std::string name_;
    double reading_;
public:
    Sensor(std::string n, double r) : name_(std::move(n)), reading_(r) {}
    std::function<void()> reportLater() const {
        return [*this] {                       // copy of the whole Sensor
            std::cout << name_ << " = " << reading_ << '\n';
        };
    }
    void set(double r) { reading_ = r; }
};

int main() {
    std::function<void()> cb;
    {
        Sensor s("temp", 21.5);
        cb = s.reportLater();
        s.set(30.0);                           // not seen by the snapshot
    }                                          // s destroyed, cb still safe
    cb();
}
```
- Output: `temp = 21.5`.
- With `[this]` the same program would read a destroyed object (UB); ASan reports `stack-use-after-scope`.
- Trade-off: `[*this]` copies the whole object (cost, and the snapshot is stale); an init-capture of just the needed fields is often better.
- Deep dive: Topic 3, Lambdas, Captures and Closures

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
- Deep dive: Topic 5, Inheritance and Virtual Dispatch

#### Example 3: Type punning: reinterpret_cast vs memcpy vs std::bit_cast
- Reading the bits of a `float`.
```cpp
#include <bit>
#include <cstdint>
#include <cstring>
#include <iostream>

int main() {
    float f = 1.0f;

    std::uint32_t a;
    std::memcpy(&a, &f, sizeof a);                    // defined, any standard

    auto b = std::bit_cast<std::uint32_t>(f);         // defined, C++20, constexpr

    constexpr auto c = std::bit_cast<std::uint32_t>(2.0f);   // at compile time

    // auto bad = *reinterpret_cast<std::uint32_t*>(&f);    // strict-aliasing UB

    std::cout << std::hex << a << ' ' << b << ' ' << c << '\n';
}
```
- Output: `3f800000 3f800000 40000000`.
- The commented `reinterpret_cast` line usually prints the same value at -O0 but is UB; GCC with `-O2 -Wall` warns "dereferencing type-punned pointer will break strict-aliasing rules".
- `bit_cast` fails to compile if the sizes differ (`bit_cast<std::uint64_t>(f)`).
- Deep dive: Topic 7, Casts, RTTI and Implicit Conversions

#### Example 4: Reading an ASan report
- A raw pointer outlives the `unique_ptr` that owned the object.
```cpp
#include <iostream>
#include <memory>

struct Widget { int id = 7; };

int main() {
    Widget* raw = nullptr;
    {
        auto owner = std::make_unique<Widget>();
        raw = owner.get();
    }                                    // owner frees the Widget here
    std::cout << raw->id << '\n';        // heap-use-after-free
}
```
- Build: `g++ -std=c++20 -g -O0 -fsanitize=address uaf.cpp`. Report (trimmed, GCC 11):
```
ERROR: AddressSanitizer: heap-use-after-free on address 0x... at pc 0x...
READ of size 4 at 0x... thread T0
    #0 in main uaf.cpp:12
0x... is located 0 bytes inside of 4-byte region [0x...,0x...)
freed by thread T0 here:
    #0 in operator delete(void*, unsigned long)
    #2 in std::unique_ptr<Widget>::~unique_ptr()
    #3 in main uaf.cpp:11
previously allocated by thread T0 here:
    #0 in operator new(unsigned long)
    #2 in main uaf.cpp:9
SUMMARY: AddressSanitizer: heap-use-after-free uaf.cpp:12 in main
```
- How to read it:
  - Line 1: the bug class (`heap-use-after-free`, `heap-buffer-overflow`, `stack-buffer-overflow`, `global-buffer-overflow`, `stack-use-after-scope`, `double-free`).
  - "READ of size 4" plus the first stack: **where** the bad access happened.
  - "freed by" and "previously allocated by": the object's history, often the real bug location.
  - The shadow byte legend at the end (`fd` freed heap, `fa` heap redzone, `f1`/`f2`/`f3` stack redzones, `f9` global redzone) explains what was touched.
- Deep dive: Topic 10, Undefined Behaviour and Debugging Tools

#### Example 5: Type erasure: polymorphism with value semantics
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
- Deep dive: Topic 12, Design Patterns in Modern C++

### QUICK_REFERENCE: Interview One-Liners for the Whole Chapter

#### auto, decltype and Type Deduction
| Question | Answer |
|---|---|
| What does plain `auto` drop? | Reference, top-level cv; arrays and functions decay |
| `auto` vs `decltype`? | `auto`: type of a new copy; `decltype`: declared type or expression type + category |
| `decltype(x)` vs `decltype((x))`? | Declared type vs `T&` (lvalue expression) |
| `auto x{1}` type? | `int` since C++17; `auto x = {1}` is `initializer_list<int>` |
| Does `auto&& e = 20;` make an object? | Yes, a lifetime-extended temporary |
| What extends a temporary? | Any reference binding directly to it; never through a function return |
| When `decltype(auto)`? | Forwarding wrappers that must return references unchanged |
| Danger of `decltype(auto)`? | `return (local);` returns a dangling reference |
| `auto b = vbool[0];` | A proxy that writes back and can dangle; use `bool` or `static_cast<bool>` |
| `auto [a, b] = p;` | One hidden copy; `a`, `b` name its members |
| Inspect a deduced type? | `static_assert(is_same_v<...>)`, never `typeid` |
| `auto(x)` (C++23)? | Prvalue decay-copy of `x` |
| `void f(auto x)` (C++20)? | An abbreviated function template |

#### Forwarding References and Perfect Forwarding
| Question | Answer |
|---|---|
| Forwarding vs rvalue reference? | `T&&` with `T` deduced by this call, or `auto&&` |
| `T` for an lvalue `int`? | `int&` |
| `T` for `f(10)`? | `int`, parameter `int&&` |
| Can deduction give `T = int&&`? | No, only an explicit template argument |
| Why is `x` an lvalue inside? | It has a name |
| What does `forward` do? | `static_cast<T&&>(x)`; conditional on `T` |
| Why write `forward<T>`? | Parameter is non-deduced on purpose; the category lives in `T` |
| `move` on a forwarding ref? | Bug: moves from caller's lvalues |
| Forwarding ctor problem? | Hijacks copying of non-const lvalues; constrain it |
| Lambda forward? | `std::forward<decltype(x)>(x)` |
| Capture forwarded pack? | `[...a = std::forward<A>(a)]` (C++20) |
| Forward a member like its owner? | `std::forward_like<Self>(self.m)` (C++23) |

#### Lambdas, Captures and Closures
| Question | Answer |
|---|---|
| What is a lambda? | An expression that creates an object of a unique unnamed class with `operator()` |
| When are values captured? | When the lambda expression is evaluated |
| Why `mutable`? | `operator()` is const by default; `mutable` lets the closure change its own copies |
| Does `[=]` copy members? | No, it captures `this` (deprecated implicitly in C++20); use `[*this]` or init-capture |
| Are globals captured? | No, never; the body reads the current value |
| Capturing lambda to function pointer? | Not possible; use a template or `std::function` |
| Move into a lambda? | Init-capture `[p = std::move(p)]` (C++14) |
| Is a closure copyable? | Only if all its captures are |
| Recursive lambda? | `std::function`, self-passing `auto&&`, or deducing `this` (C++23) |
| Why are lambdas fast with algorithms? | Unique type and visible body: the call inlines |
| Generic lambda? | `auto` parameter, call operator is a template (C++14); `[]<class T>` in C++20 |

#### std::function, Function Pointers and Invoke
| Question | Answer |
|---|---|
| What is `std::function`? | A type-erased, owning, copyable wrapper for any callable with a given signature |
| Does it allocate? | Implementation-defined; small trivially-copyable targets usually not |
| Empty call? | Throws `bad_function_call` |
| Template vs `std::function` for callbacks? | Template inlines; `std::function` is storable and uniform, costs indirection and maybe allocation |
| Why not `void*` + function pointer? | Need type-specific copy, move, destroy and invoke operations |
| Move-only lambda into `std::function`? | Compile error; `std::move_only_function` |
| What is `std::invoke` for? | One call syntax for functions, functors and member pointers |
| `std::bind` vs lambda? | Prefer lambdas: explicit captures, no silent copies or ignored arguments, better inlining |
| Pointer to member function size? | Implementation-specific; 16 bytes on Itanium ABI |
| Overloaded function to a template? | Wrap in a lambda |

#### Inheritance and Virtual Dispatch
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

#### Object Layout, Multiple and Virtual Inheritance
| Question | Answer |
|---|---|
| Why can a `Base*` differ from the `Derived*`? | It points to the base subobject, which may not be at offset 0 |
| What is a thunk? | A tiny stub in a secondary vtable that adjusts `this` before jumping to the override |
| How many vptrs with MI? | One per polymorphic base subobject that is not the primary base (plus the primary) |
| Diamond problem? | Two copies of the common base: ambiguous members and conversions |
| What does virtual inheritance change? | One shared base subobject, located at run time through the vtable |
| Who constructs a virtual base? | The most-derived class; intermediate initializers are ignored |
| `static_cast` from a virtual base? | Does not compile; use `dynamic_cast` |
| Safe use of `void*`? | Convert back only to the exact type that was erased |
| Same complete object through two bases? | `dynamic_cast<void*>` both and compare |
| Two interfaces with the same virtual function? | One override in the derived class satisfies both |
| Does `virtual` break standard-layout? | Yes, and trivially copyable and aggregate too |

#### Casts, RTTI and Implicit Conversions
| Question | Answer |
|---|---|
| `static_cast` vs `dynamic_cast` downcast? | Unchecked (UB if wrong) vs runtime-checked (`nullptr` / `bad_cast`) |
| What does `dynamic_cast` need? | Polymorphic source type, RTTI enabled |
| `dynamic_cast<void*>`? | Address of the most-derived object |
| Is `const_cast` UB? | Only when writing to an object defined const |
| Why not `reinterpret_cast` to pun? | Strict aliasing; use `bit_cast` / `memcpy` |
| C-style cast danger? | Silently falls back to `const_cast` / `reinterpret_cast` |
| `typeid` dynamic or static? | Dynamic only for polymorphic glvalues |
| `-1 < 1u`? | `false` |
| `uint8_t + uint8_t` type? | `int` |
| `int x{3.9}`? | Compile error (narrowing) |
| How many user-defined conversions implicitly? | At most one |
| `explicit operator bool` in `if`? | Allowed (contextual) |
| `explicit(bool)`? | C++20 conditional explicit, used by `pair` / `optional` |
| `T x = v;` needs a copy ctor? | Not since C++17; before, accessible copy/move required |

#### Exceptions and noexcept
| Question | Answer |
|---|---|
| Exception escapes `noexcept`? | `std::terminate`, not UB; unwinding is implementation-defined |
| `throw;` vs `throw e;`? | Rethrow original vs throw a sliced copy |
| Why catch by reference? | No slicing, no copy, `what()` stays virtual |
| What does `noexcept(expr)` do? | Compile-time check of declared specifications; does not evaluate |
| Are destructors noexcept? | Implicitly yes, unless a member or base destructor is `noexcept(false)` |
| Are lambdas noexcept? | No, unless declared |
| Is `noexcept` part of the type? | Yes since C++17 |
| Cost of exceptions? | Zero instructions on the happy path; microseconds per throw; bigger binaries |
| Move exception to another thread? | `std::exception_ptr` + `std::rethrow_exception` |
| Detect "running during unwinding"? | `std::uncaught_exceptions()` count comparison (C++17) |
| Why mark move constructors `noexcept`? | So `std::vector` moves instead of copying on reallocation |

#### Linkage, ODR and inline
| Question | Answer |
|---|---|
| What is a translation unit? | One source file after preprocessing |
| Internal vs external linkage? | Private to one TU vs same entity across TUs |
| `static` vs unnamed namespace? | Both internal; only the namespace works for types; prefer it |
| Why is a header `const int` fine but `int` is not? | `const` has internal linkage: one copy per TU, no clash |
| What is the ODR? | One definition per TU; one per program for non-inline odr-used functions/variables; identical definitions for inline/classes/templates |
| What does `inline` mean today? | May be defined in multiple TUs; all definitions are one entity |
| Inline functions with different bodies? | IFNDR; linker keeps one copy; results depend on inlining |
| Inline variable? | C++17: header-defined global or static member, one object |
| `extern "C"`? | No mangling, no overloading, callable from C |
| `constinit` static member in a class? | Needs `inline` (or an out-of-class definition) |
| Does `constinit` order initialization? | No; it only rejects non-constant initializers |
| Detect ODR violations? | `-flto -Wodr`, ASan odr-violation, `nm`; prevent with unnamed namespaces |
| Include guards vs ODR? | Guards stop double inclusion in one TU only |

#### Undefined Behaviour and Debugging Tools
| Question | Answer |
|---|---|
| What is UB? | No requirements on the whole execution; the optimizer assumes it never happens |
| UB vs unspecified vs implementation-defined? | Anything / one of several valid outcomes / documented choice |
| Why did my null check vanish? | Dereference before the check told the compiler the pointer is non-null |
| Is unsigned overflow UB? | No, it wraps modulo 2^N; signed overflow is UB |
| Is `i = i++ + 1` UB? | Not since C++17; `i++ + i++` still is |
| Is function argument order defined? | No, unspecified (indeterminately sequenced since C++17) |
| ASan vs Valgrind? | ASan: recompile, ~2x, catches stack/global overflows; Valgrind: no recompile, 20x+, finds uninitialized reads |
| Can ASan and TSan run together? | No, separate builds |
| MSan on GCC? | No, Clang only |
| Why does gdb say `<optimized out>`? | `-O2` keeps values in registers or removes them; use `-Og -g` |
| No core file? | Check `ulimit -c` and `/proc/sys/kernel/core_pattern` (apport, systemd-coredump) |
| What does `-DNDEBUG` change? | Removes `assert` entirely, including side effects |
| Cheapest bounds checks for `std::vector`? | `-D_GLIBCXX_ASSERTIONS` (libstdc++) |

#### Modern C++ Language Features (C++11 to C++23)
| Question | Answer |
|---|---|
| `vector<int>{3, 4}` vs `(3, 4)`? | 2 elements vs 3 elements |
| Why `nullptr`? | Has pointer type `nullptr_t`; `NULL` is an integer and breaks overloads and templates |
| `enum class` vs `enum`? | Scoped names, no implicit int conversion, fixed underlying type, forward declarable |
| Are structured bindings references? | Aliases into a hidden object, which is a copy unless declared `auto&` |
| Scope of an `if` initializer? | Whole `if` statement including `else` |
| Is `[[nodiscard]]` an error? | Warning; reason string since C++20 |
| What does defaulted `<=>` give? | All six comparisons, memberwise in declaration order |
| Does a custom `<=>` give `==`? | No; default `==` separately |
| Designated initializer rules? | Aggregates only, declaration order, no mixing |
| Are views lazy? | Yes: they compute on iteration, every iteration |
| Why can't I iterate a `const` filter view? | It caches `begin()`, so `begin()` is non-const |
| `std::format` advantage? | Type-safe, extensible, compile-time checked format strings |
| `source_location` trick? | `current()` as a default argument records the caller |
| Deducing `this` use? | One member template replaces const/non-const/rvalue overloads; recursive lambdas |
| What makes a function a coroutine? | `co_await`, `co_yield` or `co_return` in its body |
| Relaxed constexpr version? | C++14, not C++17 |

#### Design Patterns in Modern C++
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

#### SOLID and Class Design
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
