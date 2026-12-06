## TOPIC: Object Layout, Multiple and Virtual Inheritance

### THEORY_SECTION: Core Concepts

#### 1. Mental model
- A **complete object** (the most-derived object) contains **subobjects**: one per base class (base class subobjects) and one per non-static data member (member subobjects).
- A pointer or reference to a base always points at that base's **subobject**, not necessarily at the start of the complete object.
- The language fixes the rules (which subobjects exist, construction order, what conversions do); the **byte layout** is the ABI's choice. Everything numeric in this topic is **GCC 11, x86-64 / Itanium C++ ABI** (also used by Clang on Linux and macOS); MSVC differs.
- Three ideas carry the whole topic:
  - **Pointer adjustment**: converting `Derived*` to `Base*` may add an offset; converting back subtracts it.
  - **One vptr per polymorphic subobject** that does not share its primary base's vptr.
  - **Virtual inheritance**: the offset to a shared base is not a compile-time constant, so it is looked up at run time.
- Padding and alignment rules are in Memory & Ownership, topic 12; virtual dispatch itself is in topic 05; the named casts in detail are in topic 07.

#### 2. Layout of a polymorphic class under single inheritance
- A class with virtual functions gets a vptr, placed at offset 0 (Itanium ABI).
  - `struct Poly { virtual ~Poly(); int a; };`: vptr at 0, `a` at 8, size 16 (4 bytes of tail padding).
- A derived class **shares** its primary base's vptr (one pointer, one extended vtable) and places its members after the base:
  - `struct PolyChild : Poly { int b; };` is still 16 bytes: `b` sits at offset 12, inside `Poly`'s tail padding.
  - Tail-padding reuse happens because `Poly` is not "POD for the purpose of layout" (it is polymorphic). See Memory & Ownership, topic 12, for the general rule.
- In the common case `Derived*` and `Base*` have the same numeric value. Not guaranteed, and false in a frequent case:
  - **Non-polymorphic base under a polymorphic derived class**: `struct Data { int x; }; struct Wrapper : Data { virtual ~Wrapper(); int y; };`
  - The vptr must be first in `Wrapper`, and `Data` has no vptr to share, so `Data` is placed at **offset 8**. `static_cast<Data*>(&w)` is `&w + 8`.
  - So even single inheritance can adjust pointers; code that assumes `(Data*)(void*)&w` works is broken.
- An **empty** base costs nothing (EBO) and sits at offset 0 when no other subobject of the same type is there.

#### 3. Layout under multiple inheritance
- `struct File : Reader, Writer { int f; };` where both bases are polymorphic and each has an `int`:
  - `Reader` subobject at offset 0 (the **primary base**); its vptr is also `File`'s vptr.
  - `Writer` subobject at offset 16, with **its own vptr** pointing into a **secondary vtable** of `File`.
  - `f` at offset 28 (in `Writer`'s tail padding); `sizeof(File) == 32`.
- Base subobjects are laid out in declaration order (`Reader` before `Writer`), followed by the derived class's own members. The order of base subobjects is ABI-chosen except that the primary base comes first.
- Each vtable (primary and secondary) starts with:
  - **offset-to-top**: how far this subobject is from the start of the complete object (0 for the primary, -16 for `Writer`-in-`File`);
  - a `type_info*` for the complete type (used by `typeid` and `dynamic_cast`);
  - then the function pointers.
- One vptr per polymorphic base subobject: a class with N polymorphic non-virtual bases carries N vptrs in every object (the first is shared with the derived class as its primary vptr; each further base adds one).

#### 4. Pointer conversions and `this` adjustment
- **Upcast** `File*` to `Writer*`: the compiler adds 16. Implicit, done at the conversion site, no run-time lookup (for non-virtual bases).
- **Downcast** `static_cast<File*>(writer_ptr)`: subtracts 16. Correct only if the object really is a `File` (otherwise UB, topic 07).
- **Null pointers stay null**: converting a null `File*` to `Writer*` must give null, not `0x10`. The compiler emits a null check around the adjustment, so pointer conversions in MI are not entirely free.
- **Comparisons** convert first: `pw == pf` converts `pf` to `Writer*` and compares the adjusted values, so it is `true` even though the raw addresses differ. Compare through `void*` and they are not equal.
- **`void*` is a type-erasing hole**:
  - `File*` to `void*` keeps the address of the complete object; `static_cast<Writer*>(void_ptr)` then treats offset 0 (the `Reader` part) as a `Writer`: wrong subobject, UB.
  - The only safe round trip is back to the **exact** pointer type that was converted to `void*`.
  - Typical victims: C callback APIs with `void* user_data`, thread start routines, `qsort` comparators.
- **Reinterpret and C-style casts** between unrelated class pointers do no adjustment at all. With an incomplete class type (definition not visible), it is unspecified whether a C-style cast acts as `static_cast` or `reinterpret_cast` ([expr.cast]); GCC silently does the `reinterpret_cast`, with no adjustment.

#### 5. Thunks: dispatching through a secondary base
- `Writer* pw = &file; pw->write();` must run `File::write` with `this == &file`, but the caller only has `pw` (which is `&file + 16`).
- The `write` slot in the secondary vtable points to a small **thunk**: "subtract 16 from `this`, then jump to `File::write`".
- GCC 11 emits `non-virtual thunk to File::write() const` (mangled `_ZThn16_NK4File5writeEv`; `Thn16` means "this, non-virtual, minus 16"). The destructors get thunks too: `non-virtual thunk to File::~File()`.
- Virtual bases use **virtual thunks** (`_ZTv...`), which read the adjustment from the vtable because the offset is not constant.
- Covariant return types under MI may also need a **return thunk** that adjusts the returned pointer.
- Cost: one extra add and an unconditional jump, well predicted. Not a performance concern in practice; the concept matters for interviews and debugging (thunk frames show up in stack traces).

#### 6. The diamond problem (without virtual inheritance)
- `struct Device { int id; }; struct Input : Device {}; struct Output : Device {}; struct Terminal : Input, Output {};`
- A `Terminal` contains **two** `Device` subobjects (one via `Input`, one via `Output`): `sizeof(Terminal) == 8`.
- Consequences:
  - `t.id` is ambiguous: "request for member 'id' is ambiguous".
  - `Device* d = &t;` is ambiguous: "'Device' is an ambiguous base of 'Terminal'".
  - Calling a `Device` member function is ambiguous for the same reason.
- Disambiguate by naming the path: `t.Input::id = 7;` or `static_cast<Input&>(t).id`, `Device* d = static_cast<Input*>(&t);`.
- Two copies are sometimes correct (two independent counters, two list hooks). The diamond becomes a "problem" when the base represents one identity or one state.

#### 7. Virtual inheritance
- `struct Input : virtual Device {}; struct Output : virtual Device {};` then `Terminal : Input, Output` contains **one** shared `Device` subobject.
- Mechanism (Itanium ABI):
  - The shared base is placed at the end of the complete object, at an offset that differs between "`Input` as a complete object" and "`Input` inside a `Terminal`".
  - Each class with a virtual base gets a vptr (even if it has no virtual functions); the vtable stores the **vbase offset**.
  - Accessing `id` through an `Input&` loads the vptr, loads the vbase offset, then adds it: an extra indirection on every access to virtual-base members.
- Sizes observed: `struct InputV : virtual Device {}` is 16 (vptr + `Device`), and `TerminalV` is 24 (two vptrs + one shared `Device`), versus 8 for the plain diamond.
- Who initializes the virtual base:
  - The **most-derived class** initializes every virtual base, directly, before any other base.
  - Initializers of the virtual base written in intermediate classes (`Input() : Device(1)`) are **ignored** when `Input` is a base of something else; they apply only when `Input` itself is the complete object.
  - If the most-derived class does not mention the virtual base, its default constructor is used; if there is none: "no matching function for call to 'Device::Device()'".
- Construction order: all virtual bases first (depth-first, left to right in the inheritance graph), then direct non-virtual bases left to right, then members, then the body. For `D : B, C` with `B : A, virtual V` and `C : virtual V`, the order is `V A B C D`.
- Restrictions and costs:
  - `static_cast` from a virtual base to a derived class is ill-formed: "cannot convert from pointer to base class 'Node' to pointer to derived class 'Leaf' because the base is virtual". Use `dynamic_cast` (requires a polymorphic base).
  - Larger objects, slower member access through the base, more complex constructors.
  - Use it when the shared base is a genuine single identity, typically a small interface or a stateless/abstract base (`std::basic_iostream` is the classic standard-library example).

#### 8. Casts that understand the layout
- `dynamic_cast<Sized*>(named_ptr)` from one base to a sibling base (**cross-cast**): looks up the complete object via offset-to-top and RTTI, then finds the `Sized` subobject. Returns `nullptr` if the complete object is not a `Sized`.
- `dynamic_cast<void*>(p)`: the address of the **complete** object, whichever subobject `p` points to (uses offset-to-top).
- `typeid(*p)` through any base subobject reports the complete type.
- All three require a polymorphic source type. Mechanics, cost and failures of the named casts are in topic 07.

#### 9. Empty bases in multiple inheritance
- Empty classes used as tags, interfaces without data, or policy mixins can be bases of the same class at **the same address**: `struct Key : Hashable, Comparable { int v; };` is 4 bytes, and both empty bases sit at offset 0.
- Two subobjects of the **same** empty type must have distinct addresses: `struct Both : A, B` where `A` and `B` both derive from `Tag` puts the two `Tag` subobjects at different offsets (GCC 11: offsets 0 and 1, size still 4, both empty `Tag` subobjects overlapping `v`).
- Members marked `[[no_unique_address]]` (C++20) follow the same rules. Full EBO coverage, MSVC's attribute, and tail padding are in Memory & Ownership, topic 12.

#### 10. Language categories that layout depends on
| Category | Requires (main points) | Broken by | What it buys |
|---|---|---|---|
| Trivially copyable | Trivial (or deleted) copy/move ops, trivial non-deleted destructor | Virtual functions, virtual bases, user-provided copy/dtor, members like `std::string` | `memcpy` / `memmove`, `std::bit_cast`, byte-wise serialization |
| Standard-layout | Same access for all data members, no virtual functions or virtual bases, all data in one class of the hierarchy, no base of the same type as the first member | `private` + `public` data, data in base and derived, any `virtual` | Layout compatible with C, `offsetof` well-defined, pointer to object = pointer to first member |
| Aggregate | No user-declared constructors, no private/protected direct data, no virtual functions, no virtual/private/protected bases (C++17 allows public bases) | Any constructor, `virtual`, private data | Brace initialization, designated initializers (C++20) |
| Polymorphic | At least one virtual function (declared or inherited) | (none) | `dynamic_cast`, `typeid` on dynamic type |
- Check with `std::is_trivially_copyable_v`, `std::is_standard_layout_v`, `std::is_aggregate_v`, `std::is_polymorphic_v` (all `<type_traits>`).
- A user-provided default constructor does not break trivially copyable or standard-layout; it only makes the type non-trivial (not trivially default constructible).
- Multiple inheritance with data in more than one class breaks standard-layout; inheriting only empty bases keeps it.
- `memcpy` of a polymorphic object copies the vptr bits; `memset(this, 0, sizeof *this)` in a constructor destroys the vptr. Both are UB on non-trivially-copyable types.

#### 11. When multiple inheritance is the right tool
- **Interfaces**: one implementation class realizing several pure interfaces (`Readable`, `Writable`, `Closable`). Cheap, no diamond issues if interfaces carry no data.
- **Mixins / policies**: empty or small bases adding a capability (`NonCopyable`, `enable_shared_from_this<T>`, CRTP helpers). Give them protected non-virtual destructors (topic 05).
- **Implementation inheritance from two stateful classes**: rarely a good idea; composition is usually clearer (topic 13).
- One override can satisfy two bases: if `Printable` and `Debuggable` both declare `virtual void show() const`, a single `Report::show() const override` overrides both.
- Two bases with a same-named non-virtual function make unqualified calls ambiguous even if the parameter lists differ (lookup finds the name in two bases before overload resolution). Fix with `using Timer::reset; using Counter::reset;` in the derived class.

#### 12. Misconceptions to unlearn
- ❌ "A base pointer always holds the address of the object." ✅ It holds the address of the base subobject; MI and even some single-inheritance layouts shift it.
- ❌ "Single inheritance never adjusts pointers." ✅ A non-polymorphic base under a polymorphic derived class sits at offset 8 (Itanium ABI).
- ❌ "`pw == pf` is false because the addresses differ." ✅ The comparison converts `pf` to `Writer*` first; it is `true`.
- ❌ "`void*` is a safe universal pointer." ✅ Only for a round trip to the exact original type.
- ❌ "Virtual inheritance adds a vptr only if the class has virtual functions." ✅ Itanium uses the vtable for the vbase offset, so a vptr appears anyway.
- ❌ "Each intermediate class constructs its own copy of the virtual base." ✅ The most-derived class constructs it once; intermediate initializers are ignored.
- ❌ "`static_cast` can downcast from any base." ✅ Not from a virtual base; only `dynamic_cast` can.
- ❌ "Multiple inheritance is always a design smell." ✅ Inheriting several interfaces or empty mixins is idiomatic; stateful diamonds are the smell.
- ❌ "Object layout is defined by the C++ standard." ✅ Only partially (increasing addresses in declaration order, for members of the same access before C++23 and for all non-static data members since C++23 (P1847); standard-layout guarantees); the rest is the ABI.

### EDGE_CASES: Traps and Misconceptions

#### Edge Case 1: The non-polymorphic base that is not at offset 0
- `struct Data { int x; }; struct Wrapper : Data { virtual ~Wrapper() = default; int y; };`
- GCC 11, x86-64: `sizeof(Wrapper) == 16`, vptr at 0, `Data` at +8, `y` at +12.
- A C API that receives `&w` and treats it as `Data*` (via `void*` or a C-style cast through an incomplete type) reads the vptr as `x`.
- The implicit conversion `Data* d = &w;` is always correct: the compiler adds 8. Only conversions that bypass the type system break.

#### Edge Case 2: Pointer equality across bases
- `File f; Reader* pr = &f; Writer* pw = &f;`
- `pw == &f` is `true` (`&f` converts to `Writer*`). `pr == pw` does not compile: "comparison between distinct pointer types 'Reader*' and 'Writer*' lacks a cast".
- `static_cast<void*>(pr) == static_cast<void*>(pw)` is `false`.
- To ask "same complete object?" portably: `dynamic_cast<void*>(pr) == dynamic_cast<void*>(pw)` (polymorphic types only).
- Containers keyed by `void*` (or by the raw address) can hold the same object twice if it was inserted through two different base pointers.

#### Edge Case 3: `void*` callbacks pick the wrong subobject
- `register_callback(void* user_data)` receives `&image`; the handler does `static_cast<Sized*>(user_data)`.
- With `Image : Named, Sized`, the handler reads the `Named` subobject as a `Sized`. Observed: printed `1` (the `Named` member) instead of `2`; UBSan: "member access within address ... which does not point to an object of type 'Sized'".
- Fix: convert to the exact type the handler expects before erasing: `register_callback(static_cast<Sized*>(&image))`.

#### Edge Case 4: Deleting through a second base without a virtual destructor
- `Sized* s = new Image; delete s;` where `Sized` is the second base and nothing is virtual.
- `s` is `allocation + 4`; `delete s` passes that pointer to `operator delete`. Observed: glibc aborts with `free(): invalid pointer`; ASan: "attempting free on address which was not malloc()-ed".
- With a virtual destructor the deleting-destructor thunk adjusts back to the complete object first and everything works.
- This is the MI version of topic 05's "non-virtual destructor is UB": here the symptom is a crash instead of a leak.

#### Edge Case 5: Intermediate initializers of a virtual base are ignored
- `Input() : Device(1)` and `Output() : Device(2)`, `Terminal() {}` with `Device(int i = 0)`.
- `Terminal t;` prints `Device(0)`: the most-derived class default-initializes the virtual base itself, ignoring both intermediate initializers. `t.id == 0`.
- Constructing a standalone `Input` uses `Device(1)`.
- If `Device` had no default constructor, `Terminal` would fail to compile until it names `Device(...)` in its own initializer list.

#### Edge Case 6: No `static_cast` from a virtual base
- `struct Leaf : virtual Node { };` with `Node* n = &leaf;`
- `static_cast<Leaf*>(n)` is ill-formed: "cannot convert from pointer to base class 'Node' to pointer to derived class 'Leaf' because the base is virtual". The offset depends on the complete type, which `static_cast` cannot know.
- `dynamic_cast<Leaf*>(n)` works (`Node` is polymorphic).
- A C-style cast `(Leaf*)n` also fails to compile here, for the same reason.

#### Edge Case 7: Name ambiguity before overload resolution
- `struct Stopwatch : Timer, Counter {}` with `Timer::reset()` and `Counter::reset(int)`.
- `s.reset();` is an error: "request for member 'reset' is ambiguous", even though only one of them could accept zero arguments.
- Lookup must find the name in exactly one class; overload resolution happens only afterwards.
- Fix: `using Timer::reset; using Counter::reset;` in `Stopwatch` merges them into one overload set.

#### Edge Case 8: `memcpy` of a polymorphic object
- `std::memcpy(&a, &b, sizeof a)` between two polymorphic objects of the same dynamic type "works" (same vptr) but is UB: the type is not trivially copyable.
- Between different dynamic types (copying a `Derived` into a `Base` buffer) it copies the wrong vptr: later virtual calls go to the wrong class's functions.
- `memset(this, 0, sizeof *this)` in a constructor zeroes the vptr: the next virtual call that really goes through the vptr crashed (segmentation fault, GCC 11 -O0); a call the compiler devirtualized (object of known type) still "worked".
- Check with `static_assert(std::is_trivially_copyable_v<T>)` before any byte copy.

### CODE_EXAMPLES: Practical Demonstrations

#### Example 1: Single inheritance: shared vptr, tail padding, and a shifted base
- Measures sizes and subobject offsets by converting pointers, which is exactly what the compiler does.
```cpp
#include <iostream>
struct Plain { int a; };
struct Poly { virtual ~Poly() = default; int a; };
struct PolyChild : Poly { int b; };
struct Data { int x; };
struct Wrapper : Data { virtual ~Wrapper() = default; int y; };
int main() {
    PolyChild pc;
    Wrapper w;
    auto off = [](const void* whole, const void* part) {
        return static_cast<const char*>(part) - static_cast<const char*>(whole);
    };
    std::cout << "Plain " << sizeof(Plain) << ", Poly " << sizeof(Poly)
              << ", PolyChild " << sizeof(PolyChild) << '\n';
    std::cout << "PolyChild: Poly at +" << off(&pc, static_cast<Poly*>(&pc))
              << ", b at +" << off(&pc, &pc.b) << '\n';
    std::cout << "Wrapper " << sizeof(Wrapper) << ": Data at +" << off(&w, static_cast<Data*>(&w))
              << ", y at +" << off(&w, &w.y) << '\n';
}
```
- Output (GCC 11, x86-64 / Itanium ABI):
```
Plain 4, Poly 16, PolyChild 16
PolyChild: Poly at +0, b at +12
Wrapper 16: Data at +8, y at +12
```
- `PolyChild` adds an `int` without growing: `b` reuses `Poly`'s tail padding.
- `Wrapper` needs its vptr at offset 0 and `Data` has none to share, so the `Data` subobject moves to +8: a pointer adjustment in single inheritance.

#### Example 2: Multiple inheritance: adjusted pointers, comparisons and thunks
- `Writer` is the secondary base; calls through `Writer*` still arrive in `File::write` with the right `this`.
```cpp
#include <iostream>

const void* seen_this = nullptr;

struct Reader {
    virtual ~Reader() = default;
    virtual void read() const { std::cout << "Reader::read\n"; }
    int r = 1;
};

struct Writer {
    virtual ~Writer() = default;
    virtual void write() const { std::cout << "Writer::write\n"; }
    int w = 2;
};

struct File : Reader, Writer {
    void read() const override { std::cout << "File::read\n"; }
    void write() const override { seen_this = this; std::cout << "File::write\n"; }
    int f = 3;
};

int main() {
    File file;
    File* pf = &file;
    Reader* pr = pf;          // primary base: same address
    Writer* pw = pf;          // secondary base: pointer is adjusted
    auto off = [pf](const void* p) {
        return static_cast<const char*>(p) - reinterpret_cast<const char*>(pf);
    };
    std::cout << std::boolalpha;
    std::cout << "sizeof(File) = " << sizeof(File) << '\n';
    std::cout << "Reader* at +" << off(pr) << ", Writer* at +" << off(pw) << '\n';
    std::cout << "pw == pf: " << (pw == pf) << '\n';               // pf is converted first
    std::cout << "as void*: " << (static_cast<void*>(pw) == static_cast<void*>(pf)) << '\n';

    pw->write();                                // through a this-adjusting thunk
    std::cout << "this inside File::write == pf: " << (seen_this == pf) << '\n';
    std::cout << "static_cast<File*>(pw) == pf: " << (static_cast<File*>(pw) == pf) << '\n';

    File* none = nullptr;
    Writer* still_none = none;                                      // no offset added to null
    std::cout << "null stays null: " << (still_none == nullptr) << '\n';
}
```
- Output (GCC 11, x86-64):
```
sizeof(File) = 32
Reader* at +0, Writer* at +16
pw == pf: true
as void*: false
File::write
this inside File::write == pf: true
static_cast<File*>(pw) == pf: true
null stays null: true
```
- `nm -C` on the object file lists `non-virtual thunk to File::write() const` and two `non-virtual thunk to File::~File()` entries (mangled `_ZThn16_...`: adjust `this` by -16).
- `f` sits at +28 inside `Writer`'s tail padding, hence 32 bytes rather than 40.

#### Example 3: The diamond, with and without virtual inheritance
- Same shape twice: plain inheritance gives two `Device` objects, virtual inheritance gives one.
```cpp
#include <iostream>

struct Device { int id = 0; };

struct InputA : Device {};                   // ordinary inheritance
struct OutputA : Device {};
struct TerminalA : InputA, OutputA {};       // two Device subobjects

struct InputV : virtual Device {};           // virtual inheritance
struct OutputV : virtual Device {};
struct TerminalV : InputV, OutputV {};       // one shared Device subobject

int main() {
    TerminalA a;
    a.InputA::id = 1;
    a.OutputA::id = 2;                       // a different int
    std::cout << "plain: " << a.InputA::id << ' ' << a.OutputA::id
              << ", sizeof " << sizeof(TerminalA) << '\n';

    TerminalV v;
    v.id = 5;                                // unambiguous now
    InputV& in = v;
    OutputV& out = v;
    std::cout << "virtual: " << in.id << ' ' << out.id
              << ", same object: " << (&in.id == &out.id)
              << ", sizeof " << sizeof(TerminalV) << '\n';
    std::cout << "sizeof(InputV) " << sizeof(InputV) << '\n';
}
```
- Output (GCC 11, x86-64):
```
plain: 1 2, sizeof 8
virtual: 5 5, same object: 1, sizeof 24
sizeof(InputV) 16
```
- `a.id` would not compile ("request for member 'id' is ambiguous"); the qualified names pick a path.
- The virtual version pays two vptrs (one per intermediate class, holding vbase offsets) for sharing one 4-byte `int`. Structs with no virtual functions still get vptrs under virtual inheritance.

#### Example 4: The most-derived class initializes the virtual base
- Each class tries to name the shared `Stream`; only the complete object's initializer counts.
```cpp
#include <iostream>
#include <string>

struct Stream {                                   // shared virtual base
    std::string name;
    explicit Stream(std::string n) : name(std::move(n)) {
        std::cout << "Stream(" << name << ")\n";
    }
    virtual ~Stream() = default;
};

struct InStream : virtual Stream {
    // Stream("in") is used only when InStream itself is the most-derived object
    InStream() : Stream("in") { std::cout << "InStream\n"; }
};

struct OutStream : virtual Stream {
    OutStream() : Stream("out") { std::cout << "OutStream\n"; }
};

struct IoStream : InStream, OutStream {
    IoStream() : Stream("io") { std::cout << "IoStream\n"; }   // initializes the virtual base
};

int main() {
    IoStream io;
    std::cout << "name = " << io.name << '\n';
    InStream in;
    std::cout << "name = " << in.name << '\n';
    std::cout << "sizeof: InStream " << sizeof(InStream) << ", IoStream " << sizeof(IoStream)
              << ", Stream " << sizeof(Stream) << '\n';
}
```
- Output (sizes: GCC 11, x86-64, libstdc++ 32-byte `std::string`):
```
Stream(io)
InStream
OutStream
IoStream
name = io
Stream(in)
InStream
name = in
sizeof: InStream 48, IoStream 56, Stream 40
```
- `Stream` is constructed exactly once and first, before `InStream` and `OutStream`.
- Remove `: Stream("io")` from `IoStream` and it fails to compile: `Stream` has no default constructor, and the intermediate initializers do not count.
- `IoStream` is only 8 bytes bigger than `InStream`: the second vptr; `Stream` is shared.

#### Example 5: Cross-casts, the complete object, and the `void*` detour
- `dynamic_cast` navigates the layout using RTTI; a `void*` round trip through the wrong type does not.
```cpp
#include <iostream>

struct Named { virtual ~Named() = default; int name_id = 1; };
struct Sized { virtual ~Sized() = default; int size = 2; };
struct Image : Named, Sized { int pixels = 3; };
struct Label : Named { };                         // Named but not Sized

int main() {
    Image img;
    Label lbl;
    Named* n1 = &img;
    Named* n2 = &lbl;

    Sized* s1 = dynamic_cast<Sized*>(n1);         // cross-cast: sibling base
    Sized* s2 = dynamic_cast<Sized*>(n2);         // not a Sized: nullptr
    std::cout << std::boolalpha;
    std::cout << "cross-cast ok: " << (s1 == static_cast<Sized*>(&img))
              << ", size " << s1->size << '\n';
    std::cout << "label is Sized: " << (s2 != nullptr) << '\n';

    void* whole = dynamic_cast<void*>(static_cast<Sized*>(&img));   // most-derived address
    std::cout << "dynamic_cast<void*> gives &img: " << (whole == &img) << '\n';

    void* raw = static_cast<Sized*>(&img);
    Named* wrong = static_cast<Named*>(raw);      // pretends the Sized subobject is a Named
    std::cout << "void* detour is the Named subobject: " << (wrong == n1) << '\n';
}
```
- Output:
```
cross-cast ok: true, size 2
label is Sized: false
dynamic_cast<void*> gives &img: true
void* detour is the Named subobject: false
```
- `Named` and `Sized` are unrelated types; no `static_cast` can go between them. `dynamic_cast` goes up to the complete `Image` (offset-to-top) and back down to `Sized`.
- `wrong` points at the `Sized` subobject typed as `Named`; using it is UB.

#### Example 6: Which language categories survive inheritance and `virtual`
- The traits that decide whether `memcpy`, `offsetof` and brace initialization are allowed.
```cpp
#include <iostream>
#include <string>
#include <type_traits>

struct Pod { int a; double b; };                         // aggregate, trivial, standard-layout
struct WithCtor { int a; WithCtor() : a(0) {} };          // not trivial, but trivially copyable
struct MixedAccess { int a; private: int b = 0; };        // not standard-layout
struct Base { int a; };
struct BothHaveData : Base { int b; };                    // data in two classes: not standard-layout
struct Poly { virtual ~Poly() = default; int a; };        // polymorphic
struct HasString { std::string s; };                      // not trivially copyable

template <class T>
void row(const char* name) {
    std::cout << name
              << "  std_layout=" << std::is_standard_layout_v<T>
              << "  triv_copy=" << std::is_trivially_copyable_v<T>
              << "  aggregate=" << std::is_aggregate_v<T>
              << "  polymorphic=" << std::is_polymorphic_v<T> << '\n';
}

int main() {
    row<Pod>("Pod         ");
    row<WithCtor>("WithCtor    ");
    row<MixedAccess>("MixedAccess ");
    row<BothHaveData>("BothHaveData");
    row<Poly>("Poly        ");
    row<HasString>("HasString   ");
}
```
- Output:
```
Pod           std_layout=1  triv_copy=1  aggregate=1  polymorphic=0
WithCtor      std_layout=1  triv_copy=1  aggregate=0  polymorphic=0
MixedAccess   std_layout=0  triv_copy=1  aggregate=0  polymorphic=0
BothHaveData  std_layout=0  triv_copy=1  aggregate=1  polymorphic=0
Poly          std_layout=0  triv_copy=0  aggregate=0  polymorphic=1
HasString     std_layout=1  triv_copy=0  aggregate=1  polymorphic=0
```
- `virtual` costs every category except "polymorphic". `BothHaveData` is still an aggregate (C++17 allows public bases) and trivially copyable, but not standard-layout.
- `HasString` is standard-layout (layout rules only) but not trivially copyable (owns heap memory).

#### Example 7: Empty bases share an address, same-type empty bases cannot
- Interface tags and mixins cost nothing until two of the same type meet.
```cpp
#include <iostream>

struct Hashable {};                      // empty interface tags
struct Comparable {};
struct Key : Hashable, Comparable { int v; };

struct Tag {};
struct A : Tag {};
struct B : Tag {};
struct Both : A, B { int v; };           // two Tag subobjects

int main() {
    Key k;
    Both b;
    auto off = [](const void* whole, const void* part) {
        return static_cast<const char*>(part) - static_cast<const char*>(whole);
    };
    std::cout << "sizeof Key " << sizeof(Key) << ", sizeof Both " << sizeof(Both) << '\n';
    std::cout << "Key: Hashable +" << off(&k, static_cast<Hashable*>(&k))
              << ", Comparable +" << off(&k, static_cast<Comparable*>(&k)) << '\n';
    std::cout << "Both: Tag via A +" << off(&b, static_cast<Tag*>(static_cast<A*>(&b)))
              << ", Tag via B +" << off(&b, static_cast<Tag*>(static_cast<B*>(&b)))
              << ", v +" << off(&b, &b.v) << '\n';
}
```
- Output (GCC 11, x86-64):
```
sizeof Key 4, sizeof Both 4
Key: Hashable +0, Comparable +0
Both: Tag via A +0, Tag via B +1, v +0
```
- `Hashable` and `Comparable` are different types, so both live at offset 0 of `Key`.
- The two `Tag` subobjects in `Both` must have different addresses, so the second one moves to offset 1 (overlapping `v`, which is allowed for empty subobjects); `sizeof(Both)` is still 4.
- Same rules apply to `[[no_unique_address]]` members (Memory & Ownership, topic 12).

### QUICK_REFERENCE: Cheat Sheet

#### Typical sizes and offsets (GCC 11, x86-64 / Itanium ABI, not guaranteed)
| Type | sizeof | Notes |
|---|---|---|
| `struct { virtual ~X(); int a; }` | 16 | vptr at 0, `a` at 8 |
| derived adding one `int` | 16 | Reuses tail padding |
| `Data{int}` base of polymorphic `Wrapper{int}` | 16 | `Data` at +8 |
| `File : Reader, Writer` (each vptr + int) + int | 32 | `Writer` at +16, two vptrs |
| Plain diamond of `Device{int}` | 8 | Two `Device` subobjects |
| Virtual diamond of `Device{int}` | 24 | Two vptrs, one `Device` |
| `struct I : virtual Device {}` | 16 | vptr even with no virtual functions |

#### Conversions in multiple inheritance
| Operation | Adjusts pointer? | Run-time cost |
|---|---|---|
| Implicit upcast to non-virtual base | Yes, constant offset | Add + null check |
| `static_cast` downcast from non-virtual base | Yes, subtracts | Add + null check; UB if wrong type |
| Upcast to virtual base | Yes, offset read from vtable | Two loads + add |
| `static_cast` from virtual base | Ill-formed | n/a |
| `dynamic_cast` (down, cross, `void*`) | Yes, via RTTI and offset-to-top | Library call |
| `reinterpret_cast` / `void*` detour | No | Wrong subobject if types differ |

#### Virtual inheritance rules
| Rule | Detail |
|---|---|
| Number of shared subobjects | One per virtual base type in the complete object |
| Who initializes it | The most-derived class, always |
| Intermediate initializers | Ignored unless that class is the complete object |
| Construction order | Virtual bases first (depth-first, left to right), then direct bases, members, body |
| Downcast | `dynamic_cast` only |
| Cost | vptr per class with a virtual base, indirect access to vbase members |

#### Interview one-liners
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
