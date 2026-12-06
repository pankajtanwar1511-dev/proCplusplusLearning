## TOPIC: Object Layout, Multiple and Virtual Inheritance

### INTERVIEW_QA: Interview Questions with Detailed Answers

#### Q1: What does a polymorphic object look like in memory?
**Difficulty:** #beginner
**Category:** #object_model #layout
**Concepts:** #vptr #vtable #subobject

**Answer:**
On the Itanium ABI (GCC and Clang on Linux), a polymorphic object starts with a hidden vptr (8 bytes on x86-64) pointing into its class's vtable, followed by the base subobjects' data and then the class's own members. `struct { virtual ~X(); int a; }` is 16 bytes. The standard does not prescribe any of this.

**Explanation:**
- One allocation holds the complete object; base parts are subobjects inside it, not separate allocations.
- The vtable is per class and holds offset-to-top, a `type_info*`, and the function pointers.
- A derived class in single inheritance reuses the primary base's vptr and extends its vtable.
- Derived members may be packed into a polymorphic base's tail padding: `struct PolyChild : Poly { int b; }` stays 16 bytes.
- ❌ Common wrong answer: "Each virtual function adds a pointer to the object." One vptr per polymorphic subobject, regardless of the number of virtual functions.
- ✅ What a strong answer adds: "Layout is the ABI's choice; I can verify it with `sizeof`, pointer differences, or `-fdump-lang-class`."

**Key takeaway:** Polymorphic object = vptr + data, laid out by the ABI, one allocation.

---

#### Q2: Under single inheritance, do `Derived*` and `Base*` always have the same address?
**Difficulty:** #intermediate
**Category:** #object_model #layout
**Concepts:** #pointer_adjustment #non_polymorphic_base

**Answer:**
No. Usually they do, but not by guarantee. A common counterexample on the Itanium ABI: a non-polymorphic base under a polymorphic derived class. `Wrapper : Data` with `virtual` only in `Wrapper` puts `Wrapper`'s vptr at offset 0 and the `Data` subobject at offset 8.

**Explanation:**
- Observed (GCC 11): `sizeof(Wrapper) == 16`, `static_cast<Data*>(&w)` is `&w + 8`.
- Implicit conversions handle it correctly; trouble only comes from conversions that bypass the type system (`void*`, `reinterpret_cast`, C APIs).
- Standard-layout classes are the case the standard guarantees: the object's address equals that of each of its base subobjects ([class.mem]). An empty base usually also sits at offset 0 (EBO), but outside standard-layout that is the ABI's choice, not a guarantee.
- ❌ Common wrong answer: "Only multiple inheritance adjusts pointers." Single inheritance can adjust too, as above; the common case just happens not to.
- ✅ What a strong answer adds: "Never assume a pointer value survives a base conversion; let the compiler convert."

**Key takeaway:** Pointer adjustment is a property of layout, not only of multiple inheritance.

---

#### Q3: With `struct C : A, B`, why does converting `C*` to `B*` change the pointer value?
**Difficulty:** #intermediate
**Category:** #multiple_inheritance #layout
**Concepts:** #pointer_adjustment #subobject

**Answer:**
Because `C` contains an `A` subobject and a `B` subobject at different offsets, and a `B*` must point at a `B`. On x86-64 with `A` and `B` each holding a vptr and an `int`, `A` is at +0 and `B` at +16, so the compiler adds 16 to convert `C*` to `B*` and subtracts 16 for `static_cast<C*>(b_ptr)`.

**Explanation:**
- The offset is a compile-time constant for non-virtual bases, so the conversion is an add plus a null check (null must stay null).
- Comparisons convert to a common type first: `pb == pc` is `true`; the raw addresses (as `void*`) differ.
- `B` has its own vptr pointing into a secondary vtable of `C`; calls through `pb` dispatch through it.
- ❌ Common wrong answer: "The compiler stores all bases at the start of the object." Two non-empty bases cannot both be at offset 0.
- ✅ What a strong answer adds: "This is why `void*` round trips through a different type than the original pick the wrong subobject."

**Key takeaway:** A base pointer points to the base subobject; for secondary bases that is inside the object.

---

#### Q4: How does `pb->fb()` reach `C::fb` with the correct `this` when `pb` points into the middle of `C`?
**Difficulty:** #advanced
**Category:** #multiple_inheritance #implementation
**Concepts:** #thunk #secondary_vtable #this_adjustment

**Answer:**
The `B` subobject's vptr points to a secondary vtable of `C`. Its `fb` slot does not point to `C::fb` directly but to a thunk that subtracts the `B` offset from `this` and then jumps to `C::fb`, so `C::fb` runs with `this` equal to the start of the `C` object.

**Explanation:**
- GCC 11 symbol: `non-virtual thunk to File::write() const` (`_ZThn16_...`: adjust `this` by -16).
- The same happens for the virtual destructor (deleting through `B*` must free the complete object): thunks for `~C` exist too.
- Virtual inheritance uses virtual thunks, which read the adjustment from the vtable.
- The cost is one add and a direct jump; negligible next to the indirect call itself.
- ❌ Common wrong answer: "`C::fb` is compiled twice, once per base." There is one function plus small adjustor stubs.
- ✅ What a strong answer adds: thunk frames appear in debugger stack traces and profiles; recognizing them saves debugging time.

**Key takeaway:** Secondary vtables point to thunks that fix `this` before entering the override.

---

#### Q5: What is the diamond problem?
**Difficulty:** #beginner
**Category:** #multiple_inheritance #design
**Concepts:** #diamond #ambiguity

**Answer:**
When two bases of a class share a common base (`Input : Device`, `Output : Device`, `Terminal : Input, Output`), ordinary inheritance gives the complete object two separate `Device` subobjects. Accessing `t.id` or converting `Terminal*` to `Device*` is then ambiguous and does not compile.

**Explanation:**
- Errors: "request for member 'id' is ambiguous", "'Device' is an ambiguous base of 'Terminal'".
- Disambiguation: `t.Input::id = 7;`, or `static_cast<Device*>(static_cast<Input*>(&t))`.
- Two copies are not always wrong: sometimes each path should have its own state.
- If there must be one `Device`, use virtual inheritance (Q6), or redesign with composition or interfaces without data.
- ❌ Common wrong answer: "The diamond causes undefined behaviour." It causes compile-time ambiguity (or silently duplicated state), not UB.
- ✅ What a strong answer adds: "Interfaces without data make the diamond harmless; the problem is shared state."

**Key takeaway:** Plain diamond = two copies of the common base; ambiguity is a compile error.

---

#### Q6: How does virtual inheritance work, and what does it cost?
**Difficulty:** #intermediate
**Category:** #multiple_inheritance #implementation
**Concepts:** #virtual_inheritance #vbase_offset #vptr

**Answer:**
`struct Input : virtual Device` means "share `Device` with any other class in the complete object that also inherits it virtually". The complete object contains exactly one `Device`. Its position varies with the complete type, so classes with a virtual base locate it at run time through an offset stored in the vtable.

**Explanation:**
- Itanium ABI: every class with a virtual base gets a vptr even without virtual functions; `struct InputV : virtual Device {}` is 16 bytes.
- Observed sizes: plain diamond of `Device{int}` 8 bytes, virtual diamond 24 (two vptrs + one `Device`).
- Costs: extra vptrs, an extra indirection for every access to virtual-base members through an intermediate class, more complex construction, no `static_cast` downcast from the virtual base.
- Standard example: `std::basic_iostream` derives from `basic_istream` and `basic_ostream`, which both inherit `basic_ios` virtually.
- ❌ Common wrong answer: "Virtual inheritance is about virtual functions." It is unrelated to dispatch; it controls sharing of base subobjects.
- ✅ What a strong answer adds: "Decide `virtual` at the middle level (`Input`, `Output`), before you know the diamond exists; that coupling is why it is used sparingly."

**Key takeaway:** Virtual inheritance trades runtime indirection and size for one shared base subobject.

---

#### Q7: With virtual inheritance, who constructs the shared base?
**Difficulty:** #intermediate
**Category:** #multiple_inheritance #construction
**Concepts:** #most_derived_class #mem_initializer

**Answer:**
The most-derived class, always, and before any non-virtual base. Initializers of the virtual base in intermediate classes are ignored when those classes are bases of something else; they are used only when the intermediate class is itself the complete object.

**Explanation:**
- `Input() : Device(1)`, `Output() : Device(2)`, `Terminal() {}`: constructing a `Terminal` calls `Device()` (default), so `id == 0`.
- If `Device` has no default constructor, `Terminal` must name it: otherwise "no matching function for call to 'Device::Device()'".
- With `IoStream() : Stream("io")`, the output was `Stream(io)`, `InStream`, `OutStream`, `IoStream`: one `Stream`, constructed first.
- The rule exists because two intermediate classes could pass conflicting arguments to the one shared object.
- ❌ Common wrong answer: "The first base in the list constructs it." No intermediate class constructs a virtual base in a larger object.
- ✅ What a strong answer adds: "Every new most-derived class must know how to initialize all virtual bases deep in the hierarchy, which leaks implementation details downward."

**Key takeaway:** Virtual bases are initialized once, by the most-derived class.

---

#### Q8: What is the construction order when virtual bases are involved?
**Difficulty:** #advanced
**Category:** #multiple_inheritance #construction
**Concepts:** #construction_order #virtual_base

**Answer:**
First all virtual base classes, in a depth-first, left-to-right traversal of the inheritance graph; then the direct non-virtual bases in declaration order (each constructing its own non-virtual bases); then the members in declaration order; then the constructor body. Destruction is the exact reverse.

**Explanation:**
- `struct B : A, virtual V`, `struct C : virtual V`, `struct D : B, C` with logging members: output `V A B C D`.
- `V` comes first even though `A` appears earlier inside `B`, because virtual bases of the complete object are constructed before everything else.
- Mem-initializer list order does not change any of this; GCC warns with `-Wreorder` when the list order differs from the real order.
- ❌ Common wrong answer: "Bases are constructed in the order written in the constructor's initializer list." Declaration order (and virtual-first) decides.
- ✅ What a strong answer adds: "Same rule as member order: write initializers in the real order to avoid reading uninitialized state."

**Key takeaway:** Virtual bases first, then direct bases in declaration order, then members, then the body.

---

#### Q9: Why can't you `static_cast` from a virtual base to a derived class?
**Difficulty:** #advanced
**Category:** #casts #virtual_inheritance
**Concepts:** #static_cast #dynamic_cast #vbase_offset

**Answer:**
A `static_cast` downcast subtracts a compile-time constant offset. For a virtual base, the offset from the base subobject to the derived object depends on the complete type, which is not known statically. GCC: "cannot convert from pointer to base class 'Node' to pointer to derived class 'Leaf' because the base is virtual". Use `dynamic_cast`, which reads the offsets at run time.

**Explanation:**
- `dynamic_cast` needs a polymorphic `Node`; if the virtual base has no virtual functions, give it a virtual destructor.
- A C-style cast fails the same way here (it cannot fall back to `reinterpret_cast` between related classes).
- Upcasting to a virtual base is allowed implicitly, but it also reads the offset from the vtable at run time.
- ❌ Common wrong answer: "Because `static_cast` never works for downcasts." It works (unchecked) for non-virtual bases.
- ✅ What a strong answer adds: "Virtual bases turn several compile-time facts into run-time lookups: member access, upcasts, downcasts."

**Key takeaway:** Downcasts from a virtual base need `dynamic_cast`.

---

#### Q10: What is a cross-cast, and what does `dynamic_cast<void*>` return?
**Difficulty:** #intermediate
**Category:** #casts #rtti
**Concepts:** #cross_cast #dynamic_cast #offset_to_top

**Answer:**
A cross-cast converts a pointer from one base to a sibling base of the same complete object (`Named*` to `Sized*` in `Image : Named, Sized`). Only `dynamic_cast` can do it: it finds the complete object via RTTI and offset-to-top, then the requested subobject, and returns `nullptr` if the complete object is not of a suitable type. `dynamic_cast<void*>(p)` returns the address of the complete object.

**Explanation:**
- `Named` and `Sized` are unrelated types, so `static_cast` between them does not compile.
- `dynamic_cast<void*>` gives a canonical identity for an object reached through any base: compare two of them to ask "same object?".
- Both require a polymorphic source type.
- Cost: a library call that walks type information; avoid in hot loops (details in topic 07).
- ❌ Common wrong answer: "Cast through `void*`: `static_cast<Sized*>(static_cast<void*>(named))`." That reinterprets the `Named` subobject as a `Sized`: UB.
- ✅ What a strong answer adds: "Frequent cross-casts suggest the interface split is wrong; consider a virtual accessor `virtual Sized* as_sized()` or a single richer interface."

**Key takeaway:** Sibling navigation is `dynamic_cast`'s job; `void*` detours break with multiple inheritance.

---

#### Q11: What goes wrong if you pass `this` through a `void*` callback API with multiple inheritance?
**Difficulty:** #intermediate
**Category:** #multiple_inheritance #c_interop
**Concepts:** #void_pointer #type_erasure #subobject

**Answer:**
Converting to `void*` keeps the exact address of whatever subobject the pointer currently refers to, and `static_cast` from `void*` assumes the address is already of the target type. If the producer passes an `Image*` and the consumer casts to `Sized*`, the consumer reads the `Named` subobject at offset 0 as if it were a `Sized`.

**Explanation:**
- Observed: the handler printed the `Named` member value (1) instead of the `Sized` member (2); UBSan: "member access within address ... which does not point to an object of type 'Sized'".
- Rule: erase and restore the same type. Convert to the target type first: `register_cb(static_cast<Sized*>(this))`.
- Applies to `pthread_create`, C library callbacks, OS user-data fields, and any `void*` context parameter.
- ❌ Common wrong answer: "`void*` can hold any pointer, so any cast back is fine." It can hold it; it cannot remember the type.
- ✅ What a strong answer adds: "Prefer a typed wrapper (a lambda or `std::function`) around C callbacks so the conversion is done once, correctly."

**Key takeaway:** A `void*` round trip is safe only to the exact original pointer type.

---

#### Q12: If two base classes declare the same virtual function, how does the derived class override it?
**Difficulty:** #intermediate
**Category:** #multiple_inheritance #dispatch
**Concepts:** #final_overrider #interfaces

**Answer:**
One declaration in the derived class with the same signature overrides both: `struct Report : Printable, Debuggable { void show() const override; };`. Calls through either base reach `Report::show`. If the two bases need different behaviour for the same signature, introduce intermediate classes that rename the functions (for example `print_show()` and `debug_show()`).

**Explanation:**
- Observed: `Printable& p = r; Debuggable& d = r; p.show(); d.show();` printed `Report::show` twice.
- The call through `Debuggable&` goes through a thunk in the secondary vtable.
- If the bases' functions are non-virtual and differ only in parameters, unqualified calls on the derived type are ambiguous; bring them in with `using`.
- ❌ Common wrong answer: "You must write `Printable::show` and `Debuggable::show` separately." C++ has no explicit interface implementation syntax; one override serves both.
- ✅ What a strong answer adds: "This is why combining interfaces from different libraries can collide; rename via adapters when the meanings differ."

**Key takeaway:** One final overrider can satisfy several bases.

---

#### Q13: What is a standard-layout type, and why does it matter?
**Difficulty:** #intermediate
**Category:** #object_model #c_interop
**Concepts:** #standard_layout #offsetof #type_traits

**Answer:**
A standard-layout type has a C-like layout guaranteed by the standard: all non-static data members have the same access, no virtual functions or virtual bases, all data members are declared in one class of the hierarchy, and the first member is not of a base type. It is what makes `offsetof` well-defined, pointer-to-object equal to pointer-to-first-member, and sharing structs with C safe.

**Explanation:**
- Broken by: any `virtual`, mixing `private` and `public` data, data in both base and derived.
- `std::is_standard_layout_v<T>` checks it; `offsetof` on a non-standard-layout type is conditionally-supported (GCC warns `-Winvalid-offsetof`).
- Standard-layout is about layout only; a type with a `std::string` member can be standard-layout and still not be trivially copyable.
- ❌ Common wrong answer: "Standard-layout means POD." POD (deprecated term in C++20) was standard-layout plus trivial; the two properties are separate now.
- ✅ What a strong answer adds: "For wire formats I need both standard-layout and trivially copyable, plus fixed-width types and explicit endianness."

**Key takeaway:** Standard-layout = layout guarantees; trivially copyable = byte-copy guarantees. Check both separately.

---

#### Q14: Is it safe to `memcpy` an object of a class with virtual functions?
**Difficulty:** #intermediate
**Category:** #object_model #undefined_behavior
**Concepts:** #trivially_copyable #vptr #memcpy

**Answer:**
No. A class with virtual functions or virtual bases is not trivially copyable, so copying it with `memcpy` is UB. In practice it copies the vptr bits, which is wrong whenever source and destination differ in dynamic type, and `memset` of such an object destroys its vptr.

**Explanation:**
- Observed: `memset(this, 0, sizeof *this)` in a polymorphic constructor, then a virtual call through a reference in another function: segmentation fault (GCC 11 -O0). A call on the local object itself was devirtualized even at -O0 and "worked", which is how this bug survives testing.
- Use copy constructors or `clone()` for polymorphic objects.
- Guard byte-wise code with `static_assert(std::is_trivially_copyable_v<T>)`.
- Even for trivially copyable types, `memcpy` into a base subobject can overwrite derived members placed in tail padding (Memory & Ownership, topic 12).
- ❌ Common wrong answer: "It's fine if both objects have the same type." Still UB by the rules; it merely happens to copy the same vptr.
- ✅ What a strong answer adds: "This is why message structs sent over a network must be plain data, never polymorphic."

**Key takeaway:** No byte-wise copies of polymorphic objects.

---

#### Q15: What happens if you `delete` an object through its second base class pointer and the destructor is not virtual?
**Difficulty:** #advanced
**Category:** #multiple_inheritance #undefined_behavior
**Concepts:** #delete #virtual_destructor #pointer_adjustment

**Answer:**
Undefined behaviour, and with multiple inheritance it typically crashes: the pointer to the second base is not the start of the allocation, so `operator delete` receives an address the allocator never returned. Observed: glibc `free(): invalid pointer`; ASan: "attempting free on address which was not malloc()-ed".

**Explanation:**
- With a virtual destructor, `delete pb` calls the deleting destructor through the secondary vtable; a thunk adjusts `this` back to the complete object before freeing.
- So the virtual destructor fixes two things here: destructor dispatch and the address passed to the deallocator.
- `std::unique_ptr<Sized>` holding an `Image` has the same problem without a virtual destructor.
- ❌ Common wrong answer: "It just leaks the derived part, as in single inheritance." Here even the deallocation is wrong.
- ✅ What a strong answer adds: "Any base that may be the static type of an owning pointer needs a virtual destructor, including non-primary interfaces."

**Key takeaway:** In multiple inheritance, a missing virtual destructor corrupts the heap, not just the cleanup.

---

#### Q16: When is multiple inheritance a good idea in C++?
**Difficulty:** #intermediate
**Category:** #design #multiple_inheritance
**Concepts:** #interfaces #mixins #composition

**Answer:**
When the extra bases are interfaces (pure virtual, no data) or small mixins (empty or near-empty capability classes, CRTP helpers, `std::enable_shared_from_this`). Inheriting implementation and state from two concrete classes, especially with a shared base, is usually better expressed with composition.

**Explanation:**
- Interfaces: no state, so diamonds are harmless; one override can implement several interfaces.
- Mixins: empty bases cost zero bytes when of distinct types (EBO); give them protected non-virtual destructors.
- Costs to mention: extra vptrs per polymorphic base, pointer adjustments, thunks, ambiguity errors, virtual-inheritance complexity.
- Alternatives: composition, type erasure, `std::variant` (topic 12, topic 13).
- ❌ Common wrong answer: "C++ multiple inheritance should never be used." The standard library uses it (iostreams, `enable_shared_from_this`).
- ✅ What a strong answer adds: "MI of interfaces is like implementing several interfaces in Java or C#; MI of state is where the trouble lives."

**Key takeaway:** Inherit interfaces and stateless mixins freely; compose state.

---
