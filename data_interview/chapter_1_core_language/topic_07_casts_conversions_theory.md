## TOPIC: Casts, RTTI and Implicit Conversions

### THEORY_SECTION: Core Concepts

#### 1. Mental model
- A **conversion** turns a value of one type into a value of another type. It is either:
  - **Implicit**: inserted by the compiler (promotions, arithmetic conversions, derived-to-base pointers, converting constructors, conversion operators).
  - **Explicit**: requested by the programmer with a cast.
- Each named cast (C++98) states **one intent**, can be searched for (`grep _cast`), and refuses to do the others' jobs:

| Cast | Intent | Checked when | Typical failure |
|---|---|---|---|
| `static_cast<T>(e)` | Well-defined conversion the compiler can verify by types | Compile time | Wrong downcast is UB |
| `dynamic_cast<T>(e)` | Safe navigation in a polymorphic hierarchy | Runtime (RTTI) | `nullptr` or `std::bad_cast` |
| `const_cast<T>(e)` | Add or remove `const` / `volatile` | Compile time | Writing to a const object is UB |
| `reinterpret_cast<T>(e)` | Reinterpret bits / addresses (pointer to integer, unrelated pointer types) | Not checked | Aliasing and alignment UB |

- C-style `(T)e` and functional `T(e)` casts try these in order and silently pick the first that compiles, including the dangerous ones (section 7).
- Interview angle: "Which cast would you use here and what can go wrong?" Answer with the intent, the check (compile time, runtime, none), and the failure mode.
- Version map:

| Feature | Standard |
|---|---|
| Four named casts, RTTI (`typeid`, `dynamic_cast`), `explicit` constructors | C++98 |
| `explicit` conversion operators, `enum class`, brace narrowing errors | C++11 |
| Guaranteed copy elision changes `T x = value;` requirements | C++17 |
| `std::bit_cast`, `explicit(bool)`, `std::cmp_less` and friends, signed integers are two's complement | C++20 |
| `std::to_underlying`, `std::start_lifetime_as` | C++23 |

#### 2. static_cast
- Performs conversions whose correctness can be checked from the **static types**:
  - Numeric: `static_cast<int>(3.9)` is `3` (truncation toward zero; `-3.9` gives `-3`), `static_cast<double>(n)`.
  - Enums: `static_cast<int>(Color::Red)`, `static_cast<Color>(1)`.
  - `void*` back to the original object pointer type: `static_cast<Widget*>(vp)`.
  - Up the hierarchy (always safe, also implicit) and **down** the hierarchy (unchecked).
  - Calling an `explicit` constructor or conversion operator: `static_cast<Meters>(5.0)`, `static_cast<bool>(ptr)`.
  - Casting to `void` to discard a value: `static_cast<void>(f());`.
- What it refuses:
  - Removing `const` (use `const_cast`).
  - Unrelated pointer types (`static_cast<int*>(double_ptr)` does not compile).
  - Converting to an inaccessible (private/protected) base.
- **Downcast**: `static_cast<Derived*>(base_ptr)` compiles whenever `Derived` derives from `Base` (non-virtually). If the object is not actually a `Derived`, using the result is **undefined behaviour**. No runtime check, no `nullptr`.
  - UBSan's `-fsanitize=vptr` (part of `-fsanitize=undefined` on GCC/Clang) catches it for polymorphic types: "downcast of address ... which does not point to an object of type 'Derived'".
  - Legitimate uses: CRTP (`static_cast<Derived*>(this)`), or code where an invariant (a type tag, a factory) guarantees the dynamic type.
- `static_cast` cannot downcast from a **virtual** base: only `dynamic_cast` can (topic 06).
- Floating to integer: if the truncated value does not fit, the behaviour is **undefined** (`static_cast<int>(1e10)`). GCC 11 on x86-64 gave `-2147483648` for a value known only at runtime, but folded the constant expression `static_cast<int>(1e10)` to `2147483647`: two different results for the same UB. UBSan needs `-fsanitize=float-cast-overflow`, which GCC does **not** include in `-fsanitize=undefined` (verified).

#### 3. dynamic_cast
- Runtime-checked conversion through a **polymorphic** hierarchy (the source class must have at least one virtual function; a virtual destructor is enough).
- Results:

| Form | Success | Failure |
|---|---|---|
| `dynamic_cast<D*>(base_ptr)` | Pointer to the `D` subobject | `nullptr` |
| `dynamic_cast<D&>(base_ref)` | Reference to the `D` subobject | Throws `std::bad_cast` |
| `dynamic_cast<void*>(base_ptr)` | Address of the **most-derived** object | `nullptr` only for a null input |
| `dynamic_cast<D*>(nullptr_base)` | | `nullptr` (no throw) |

- On a non-polymorphic source: compile error, "cannot 'dynamic_cast' ... (source type is not polymorphic)".
- Directions:
  - Downcast (base to derived) and cross-cast (from one base to a sibling base in multiple inheritance): runtime check.
  - Upcast: done statically, no RTTI needed.
  - Cross-casts and pointer adjustment with multiple inheritance are covered in topic 06.
- Fails (returns `nullptr`) when the target base is **ambiguous** or **not public** in the most-derived object.
- Mechanism (Itanium ABI, GCC/Clang): the vptr points to the vtable, which points to the class's `type_info`. libstdc++'s `__dynamic_cast` walks the inheritance graph described by those `type_info` objects. Cost grows with hierarchy depth and multiple/virtual inheritance.
- Cost (implementation- and machine-specific): one measurement (GCC 11, -O2, x86-64, `Base` / `Mid` / `Leaf` hierarchy) gave about 5 ns when the target is the exact dynamic type, about 12 ns when the target is an intermediate class or the cast fails, vs well under 1 ns for `static_cast`. Not huge per call, but significant in a hot loop over millions of objects.
- `-fno-rtti` disables it: "'dynamic_cast' not permitted with '-fno-rtti'". Some embedded and low-latency code bases build without RTTI; `dynamic_cast` and `typeid` are then unavailable.
- Design view: frequent `dynamic_cast` usually means a missing virtual function. Alternatives: add a virtual operation, use the visitor pattern, or a closed `std::variant` with `std::visit` (topic 12).
- During construction and destruction, `dynamic_cast` (like virtual calls) sees the object as the class currently being constructed/destroyed; casting to the more-derived type returns `nullptr` there.

#### 4. typeid and std::type_info
- `typeid(expr)` returns `const std::type_info&`; `typeid(T)` for a type.
- Polymorphic vs not:
  - `typeid(*p)` where `*p` is a glvalue of **polymorphic** type: evaluated at runtime, gives the **dynamic** type.
  - Non-polymorphic type: evaluated at compile time, gives the **static** type (even if the object is really a derived class).
- `typeid(*p)` with `p == nullptr` (polymorphic) throws `std::bad_typeid`.
- `typeid` ignores top-level cv-qualifiers and references: `typeid(const int&) == typeid(int)`.
- `name()` is implementation-defined: GCC returns mangled names (`7Derived`), MSVC readable ones. Demangle with `abi::__cxa_demangle` or `c++filt -t`.
- Comparing types: `typeid(*p) == typeid(Derived)` is an **exact type** check (a `MoreDerived` fails it), while `dynamic_cast<Derived*>(p)` is an **is-a** check (a `MoreDerived` passes).
- `std::type_index` (C++11) wraps `type_info` for use as a key in maps.
- Shared libraries: the same type can end up with more than one `type_info` object across `.so` boundaries. libstdc++ therefore compares the mangled name strings when the addresses differ (except for internal-linkage types), so equality usually still works there; other ABIs and toolchains behave differently. Problems with `dynamic_cast` or `catch` across library boundaries are platform-specific.

#### 5. const_cast
- The only cast that can remove (or add) `const` and `volatile`. It cannot change the type otherwise.
- Legal and safe when the **object itself is not const** and only the access path was made const:
  - Calling a legacy C API that takes `char*` but does not modify (`legacy_print(const_cast<char*>(s.c_str()))`), when you know it does not write.
  - The "implement non-const in terms of const" idiom: `T& get() { return const_cast<T&>(std::as_const(*this).get()); }`.
- **Undefined behaviour**: modifying an object that was **defined** `const` through a pointer or reference obtained by `const_cast`.
  - Not an exception, not a compile error: the compiler is allowed to assume a const object never changes. It may constant-fold reads, put the object in read-only memory (writes then crash with SIGSEGV), or both.
  - `const int ci = 10; int* q = const_cast<int*>(&ci); *q = 20; std::cout << ci << ' ' << *q;` printed `10 20` with GCC 11 at -O0: the same object shows two values, because `ci` was replaced by the constant 10.
  - A `static const` or namespace-scope const object usually lives in `.rodata`: the write segfaults.
- Writing through `const_cast` into a string literal or `std::string::c_str()` is UB too.
- `mutable` members are the correct tool for caches and mutexes inside const member functions; not `const_cast<X*>(this)`.

#### 6. reinterpret_cast, strict aliasing and std::bit_cast
- `reinterpret_cast` converts between: pointer and integer (`std::uintptr_t`), unrelated object pointer types, unrelated function pointer types, and pointer-to-member types. It produces a new pointer value; it does **not** create an object of the target type.
- What is well defined:
  - Pointer to `std::uintptr_t` and back to the same type.
  - `T*` to `char*`, `unsigned char*` or `std::byte*` and reading the bytes (object representation).
  - `T*` to `U*` and back to `T*` (round trip).
- What is usually UB: **accessing** an object through a glvalue of an unrelated type (the strict aliasing rule):
  - `float f = 1.0f; auto bits = *reinterpret_cast<std::uint32_t*>(&f);` violates aliasing. GCC warns with `-Wstrict-aliasing` (enabled by `-Wall` at `-O2`): "dereferencing type-punned pointer will break strict-aliasing rules". In a test with GCC 11 `-O2 -Wall` it also warned "'f' is used uninitialized": the optimizer considered the `float` store unrelated to the `uint32_t` load.
  - It often "works" at `-O0` and breaks at `-O2` when the optimizer reorders the `float` write and the `uint32_t` read.
- The defined alternatives for type punning:
  - `std::memcpy(&bits, &f, sizeof bits);` (compilers turn it into a single register move).
  - `std::bit_cast<std::uint32_t>(f)` (C++20): requires equal sizes and trivially copyable types; `constexpr`-capable; returns a new value.
  - Union type punning is allowed in C but **UB in C++** (GCC documents it as a supported extension).
- Parsing wire buffers, `std::launder` and `std::start_lifetime_as` (C++23) are covered in Memory & Ownership, topic 10; alignment of reinterpreted buffers in Memory & Ownership, topic 12.
- Casting through `void*` between classes related by multiple inheritance skips the pointer adjustment and gives the wrong subobject (topic 06).

#### 7. C-style and functional casts
- `(T)e` and `T(e)` (functional notation, for a single argument) are the same thing. The compiler tries, in order, and takes the **first** that compiles:
  1. `const_cast<T>(e)`
  2. `static_cast<T>(e)` (with one extra power: it ignores access control, so it can convert to a **private base**)
  3. `static_cast` followed by `const_cast`
  4. `reinterpret_cast<T>(e)`
  5. `reinterpret_cast` followed by `const_cast`
- Consequences:
  - `(Derived*)base_ptr` silently becomes a `static_cast` downcast (unchecked), and if `Derived` is only **forward declared** at that point, it is unspecified whether it acts as a `static_cast` or a `reinterpret_cast` ([expr.cast]); in practice it is a `reinterpret_cast` (no pointer adjustment).
  - `(char*)str.c_str()` silently removes `const`.
  - The cast is not searchable and does not state intent.
- Fine for numeric conversions where the meaning is obvious (`double(n)`), but most style guides (C++ Core Guidelines ES.48/ES.49, `-Wold-style-cast`) prefer named casts for everything else.
- `T{e}` (brace) is not a cast in the same sense: it is list-initialization and rejects narrowing (section 9).

#### 8. Standard conversions: promotions and arithmetic conversions
- **Integral promotion**: before arithmetic, `bool`, `char`, `signed char`, `unsigned char`, `short`, `unsigned short` (and unscoped enums with small underlying types) are promoted to `int` (or `unsigned int` if `int` cannot hold all values).
  - `std::uint8_t a = 200, b = 100; auto c = a + b;` is `int` 300, not 44.
  - `char c = 'A'; auto d = c + 1;` is `int` 66.
  - `std::cout << std::uint8_t(65)` prints `A`: `uint8_t` is a `char` type, so `<<` picks the character overload.
- **Usual arithmetic conversions** for binary operators on different types:
  - If either is floating point, convert to the widest floating type.
  - Otherwise, after promotion: same signedness converts to the larger rank; if the unsigned operand has rank greater than or equal to the signed one, the **signed operand converts to unsigned**.
- Signed/unsigned traps:
  - `-1 < 1u` is `false`: `-1` becomes `4294967295u`.
  - `-1 < (unsigned short)1` is `true`: `unsigned short` promotes to `int` first.
  - `v.size() - 1` for an empty vector is `SIZE_MAX`.
  - `int i = -1; if (i < v.size())` is false for every vector: GCC `-Wall` warns `-Wsign-compare`.
  - C++20 `std::cmp_less(-1, 1u)` compares mathematically (`true`); `std::ssize` gives signed sizes.
- Integer conversions:
  - To unsigned: always well defined, modulo 2^N (`static_cast<unsigned>(-1)` is `UINT_MAX`).
  - To signed when the value does not fit: implementation-defined before C++20, modulo 2^N since C++20 (two's complement is mandated).
  - Signed **overflow** in arithmetic (`INT_MAX + 1`) remains UB (topic 10).
- Floating conversions: `double` to `float` rounds (out of range: UB); float to integer truncates (out of range: UB).

#### 9. Narrowing and brace initialization
- A **narrowing conversion** is an implicit conversion that may lose information: floating to integer, `long double` to `double` to `float` (unless constant and representable), integer to floating (unless constant and exact), integer to a narrower integer or signed/unsigned change (unless constant and fits).
- Brace initialization (C++11) **rejects** narrowing:
  - `int a = 3.9;` compiles (a = 3, `-Wconversion` warns).
  - `int b{3.9};` is an error: "narrowing conversion of '3.8999999999999999e+0' from 'double' to 'int'".
  - `int c{someLong};` is ill-formed unless `someLong` is a constant that fits. GCC 11 diagnoses non-constant narrowing only as a **warning** (`-Wnarrowing`, on by default); constants that do not fit are hard errors. Use `-Werror=narrowing` (or `-pedantic-errors`) to make both errors.
  - `unsigned u{-1};` is an error; `unsigned u = -1;` compiles to `UINT_MAX`.
- Also applies to aggregates and constructor calls through braces: `Point p{1.5, 2};` with `int` members fails.
- Guideline: prefer braces for initialization of values where the narrowing check helps; watch for `std::vector<int> v{10}` (one element) vs `v(10)` (ten elements): the initializer-list constructor wins with braces (topic 11).
- GCC flags: `-Wconversion` (implicit narrowing everywhere), `-Wsign-conversion`, `-Wfloat-conversion`.

#### 10. User-defined conversions: converting constructors and conversion operators
- A constructor callable with one argument and not marked `explicit` is a **converting constructor**: `Seconds(double)` lets `sleep_for_s(5000)` compile (a units bug: 5000 seconds).
- `explicit` forbids implicit use:
  - `explicit Seconds(double);` then `Seconds s = 1.5;` and `sleep_for_s(5000)` fail; `Seconds s(1.5);`, `Seconds s{1.5};` and `static_cast<Seconds>(1.5)` work.
  - Multi-argument constructors can be `explicit` too (C++11): it blocks `return {1, 2};` and `f({1, 2})` copy-list-initialization.
  - Rule of thumb: make single-argument constructors `explicit` unless the conversion is lossless and natural (`std::string` from `const char*`, `std::string` to `std::string_view`).
- **Conversion operators**: `operator double() const;` converts implicitly. `explicit operator bool() const;` (C++11) converts only in **contextual** bool conversions: `if (x)`, `while (x)`, `!x`, `x && y`, `x ? a : b`, `static_assert`, `noexcept(x)`. `bool b = x;` and `x + 1` do not compile.
  - Before C++11 the "safe bool idiom" (conversion to a pointer-to-member) prevented `obj + 1` compiling via `operator bool`.
- `explicit(bool)` (C++20): conditional explicitness, written once in a template:
  - `template<class U> explicit(!std::is_convertible_v<U, T>) Wrapper(U&& u);` makes the wrapper implicit exactly when `U` converts implicitly to `T`. This is how `std::pair` and `std::optional` constructors are specified.
- **At most one user-defined conversion** in an implicit conversion sequence:
  - `struct Name { Name(std::string); }; void greet(Name);` then `greet("bob")` fails: `const char*` to `std::string` (user-defined) then to `Name` (user-defined) is two.
  - `greet(std::string("bob"))` works (one), and `greet({"bob"})` also works: list-initialization of the parameter calls `Name(std::string)` and the argument `"bob"` to `std::string` is a separate conversion for that constructor's parameter.
  - Standard conversions may surround the single user-defined one (`int` to `double` then `Seconds(double)`).
- Copy-initialization `T x = value;` with a converting constructor:
  - Since C++17 (guaranteed copy elision), `value` initializes `x` directly through the converting constructor; no copy or move constructor is needed.
  - Before C++17, it meant "convert to a temporary `T`, then copy/move into `x`": an accessible copy or move constructor was required even if the compiler elided the call. A class with deleted copy and move fails `Price p = 10.5;` under `-std=c++14` (verified) and compiles under `-std=c++17`.

#### 11. Overload resolution: ranking conversions
- Each argument gets an implicit conversion sequence; better ranks win:

| Rank | Includes | Example (`int` argument unless noted) |
|---|---|---|
| Exact match | Identity, lvalue-to-rvalue, array/function-to-pointer, adding `const` (qualification) | `f(int)`, `f(const int&)` |
| Promotion | Integral promotion, `float` to `double` | `'a'` to `f(int)`, `3.0f` to `f(double)` |
| Conversion | Other integral/floating conversions, pointer conversions, derived-to-base, `bool` conversions | `42` to `f(long)` or `f(double)` |
| User-defined | One converting constructor or conversion operator (plus standard conversions around it) | `"x"` to `f(std::string)` |
| Ellipsis | `f(...)` | anything |

- Within the same rank there is no further preference between different targets: `void f(long); void f(double); f(42);` is **ambiguous** (both are conversions). Same for `void g(int); void g(double); g(3L);`.
- `g('a')` with `g(int)` and `g(double)` picks `int` (promotion beats conversion). `g(3.0f)` picks `double` (promotion).
- Literal `0` is an `int`: `void h(int); void h(char*);` then `h(0)` calls `h(int)`, `h(nullptr)` calls `h(char*)`, `h(NULL)` is ambiguous with GCC (`NULL` is `__null`, of type `long` on x86-64).
- `bool` traps: any pointer converts to `bool` (a standard conversion), which beats a user-defined conversion. `void show(bool); void show(const std::string&); show("text");` calls `show(bool)`.

#### 12. Scoped enums and conversions
- Unscoped `enum Color { Red };` converts implicitly to `int` (integral promotion) and leaks its names into the enclosing scope.
- `enum class Color { Red };` (C++11): no implicit conversion to or from integers. Use `static_cast<int>(c)`, or `std::to_underlying(c)` (C++23), which picks the correct underlying type.
- Converting an out-of-range integer to an enum: fine if the value fits the underlying type's range for a fixed-underlying-type enum; for an enum without a fixed underlying type, values outside its value range are UB.
- C++17: an enum with a fixed underlying type can be list-initialized from an integer: `enum class Level : std::uint8_t {}; Level l{3};` compiles (no narrowing allowed).
- `switch` over an `enum class` still accepts values not listed in the enumerators: always handle `default` or return after the switch.

#### 13. Misconceptions to unlearn
- ❌ "`static_cast` downcasts are checked." ✅ They are not; a wrong downcast is UB. Only `dynamic_cast` checks.
- ❌ "`dynamic_cast` works on any class." ✅ The source type must be polymorphic, and RTTI must be enabled.
- ❌ "A failed `dynamic_cast` to a reference returns null." ✅ References cannot be null; it throws `std::bad_cast`.
- ❌ "`const_cast` makes a const object writable." ✅ Only if the object was not defined const; otherwise writing is UB (and can print two different values for one object).
- ❌ "`reinterpret_cast` is fine for type punning because it just reinterprets bits." ✅ Reading through the new type usually violates strict aliasing; use `memcpy` or `std::bit_cast`.
- ❌ "C-style casts are just shorter `static_cast`s." ✅ They fall through to `const_cast` and `reinterpret_cast` silently.
- ❌ "`typeid` always gives the dynamic type." ✅ Only for polymorphic glvalues; otherwise the static type.
- ❌ "`explicit operator bool` stops `if (obj)` working." ✅ Contextual conversions are allowed; only implicit ones like `bool b = obj;` are blocked.
- ❌ "The compiler chains conversions as needed." ✅ At most one user-defined conversion per implicit conversion sequence.
- ❌ "`int x{3.9}` truncates to 3." ✅ It is a compile error; `int x = 3.9;` truncates.
- ❌ "`-1 < 1u` is true." ✅ It is false: `-1` converts to unsigned.
- ❌ "`process(10.5)` with a converting constructor never needed a copy constructor." ✅ True only since C++17; before, an accessible copy or move constructor was required even if elided.

### EDGE_CASES: Traps and Misconceptions

#### Edge Case 1: The downcast that compiles and lies
- `Base b; Base* pb = &b; Derived* pd = static_cast<Derived*>(pb);` compiles. Calling a `Derived` member or reading a `Derived` field through `pd` is UB.
- Often "works" in tests (the function does not touch derived fields) and corrupts memory later.
- UBSan (`-fsanitize=undefined`, which includes `vptr` for polymorphic types) reports: "downcast of address ... which does not point to an object of type 'Derived'".
- `dynamic_cast<Derived*>(pb)` returns `nullptr` instead.

#### Edge Case 2: Two values for one const object
- `const int ci = 10; int* q = const_cast<int*>(&ci); *q = 20;` then printing `ci` and `*q` gave `10 20` with GCC 11 at -O0.
- The compiler replaced reads of `ci` with the constant `10`; the write went to the stack slot. Both are allowed outcomes of UB.
- With `static const int` or a namespace-scope `const`, the object usually sits in read-only memory and the write crashes.
- `const_cast` is only safe when the original object is non-const.

#### Edge Case 3: dynamic_cast needs a vtable
- `struct Plain {}; struct Sub : Plain {};` then `dynamic_cast<Sub*>(plain_ptr)` fails to compile: "cannot 'dynamic_cast' 'p' (of type 'struct Plain*') to type 'struct Sub*' (source type is not polymorphic)".
- Adding `virtual ~Plain() = default;` fixes it (and is needed anyway for deleting through a base pointer, topic 05).
- Upcasts (`dynamic_cast<Plain*>(sub_ptr)`) compile even without virtual functions, because they need no runtime check.

#### Edge Case 4: A failed reference cast throws
- `Derived& d = dynamic_cast<Derived&>(base_ref);` throws `std::bad_cast` (what(): "std::bad_cast") when the object is not a `Derived`.
- Code written as `if (auto& d = dynamic_cast<Derived&>(b))` makes no sense: references have no null state. Use the pointer form when failure is expected and the reference form when failure is a bug.

#### Edge Case 5: Signed meets unsigned
- `int balance = -1; unsigned limit = 1; if (balance < limit)` is false: `balance` becomes `4294967295u`.
- `std::vector<int> v; for (int i = 0; i < v.size() - 1; ++i)` runs (nearly) forever on an empty vector: `v.size() - 1` is `SIZE_MAX`, and the loop reads out of bounds.
- `unsigned short` and `unsigned char` do **not** have this problem in comparisons with `int`: they promote to `int` first.
- Fix: `std::cmp_less(balance, limit)` (C++20), `std::ssize(v)`, or keep sizes unsigned and avoid subtraction.

#### Edge Case 6: Two user-defined conversions are one too many
- `struct Name { Name(std::string); };` and `void greet(Name);`
- `greet("bob");`: "could not convert '(const char*)"bob"' from 'const char*' to 'Name'": it would need `const char*` to `std::string` to `Name`.
- `greet(std::string("bob"))` and `greet({"bob"})` compile.
- The same rule stops `Name n = "bob";` (copy-initialization) while `Name n("bob");` (direct) compiles.

#### Edge Case 7: Implicit operator bool makes nonsense compile
- `struct Handle { operator bool() const { return fd >= 0; } int fd; };`
- `Handle h{3}; int n = h + 1;` compiles and gives `2`. `h == other_handle` compares two `bool`s. `std::cout << h` prints `1`.
- `explicit operator bool()` keeps `if (h)` and `!h` working but rejects all three.

#### Edge Case 8: Brace init refuses what assignment accepts
- `int a = 3.9;` gives `3` (silent truncation; `-Wconversion` or `-Wfloat-conversion` warns).
- `int b{3.9};` fails: "narrowing conversion of '3.8999999999999999e+0' from 'double' to 'int'".
- `long big = 1; int c{big};` is ill-formed (non-constant), but GCC 11 only **warns** ("narrowing conversion of 'big' from 'long int' to 'int' [-Wnarrowing]") and compiles it. `const long k = 1; int d{k};` is fine (constant that fits).
- Build with `-Werror=narrowing` so the brace check is real for non-constants too.
- `char x{300};` fails (constant does not fit).

#### Edge Case 9: Float to int out of range is UB, and UBSan misses it by default
- `static_cast<int>(1e10)` is UB. With GCC 11 on x86-64, a runtime value of `1e10` produced `-2147483648` (the `cvttsd2si` "integer indefinite" value), while the constant expression `static_cast<int>(1e10)` was folded at compile time to `2147483647`.
- GCC's `-fsanitize=undefined` does not include `float-cast-overflow`; add `-fsanitize=float-cast-overflow` to get "1e+10 is outside the range of representable values of type 'int'".
- Clamp first (`std::clamp(d, double(INT_MIN), double(INT_MAX))`) or check the range before converting.

### CODE_EXAMPLES: Practical Demonstrations

#### Example 1: dynamic_cast results: pointer, reference, void* and typeid
- One hierarchy, every form of runtime check.
```cpp
#include <iostream>
#include <typeinfo>

struct Shape { virtual ~Shape() = default; };
struct Circle : Shape { double r = 1.0; };
struct Square : Shape { double side = 2.0; };
struct Ring : Circle {};

int main() {
    Ring ring;
    Square sq;
    Shape* a = &ring;
    Shape* b = &sq;

    std::cout << "circle from ring:   " << (dynamic_cast<Circle*>(a) != nullptr) << '\n';
    std::cout << "circle from square: " << (dynamic_cast<Circle*>(b) != nullptr) << '\n';
    std::cout << "exact Circle?       " << (typeid(*a) == typeid(Circle)) << '\n';
    std::cout << "void* is object:    " << (dynamic_cast<void*>(a) == &ring) << '\n';

    try {
        Circle& c = dynamic_cast<Circle&>(*b);
        std::cout << c.r << '\n';
    } catch (const std::bad_cast& e) {
        std::cout << "reference cast threw " << e.what() << '\n';
    }

    Shape* none = nullptr;
    std::cout << "null in, null out:  " << (dynamic_cast<Circle*>(none) == nullptr) << '\n';
}
```
- Output:
```
circle from ring:   1
circle from square: 0
exact Circle?       0
void* is object:    1
reference cast threw std::bad_cast
null in, null out:  1
```
- `dynamic_cast` answers "is-a" (a `Ring` is a `Circle`); `typeid ==` answers "exactly this type".
- `dynamic_cast<void*>` returns the most-derived object's address, useful for identity checks across multiple inheritance.

#### Example 2: static_cast in its legitimate roles
- Numeric conversion, enum conversion, `void*` round trip, explicit constructor, CRTP downcast.
```cpp
#include <cstdint>
#include <iostream>

enum class Level : std::uint8_t { Low = 1, High = 3 };

struct Meters {
    double v;
    explicit Meters(double x) : v(x) {}
};

template <class Derived>
struct Printable {
    void print() const {
        static_cast<const Derived*>(this)->print_impl();   // safe: CRTP invariant
    }
};

struct Report : Printable<Report> {
    void print_impl() const { std::cout << "report\n"; }
};

int main() {
    double d = -3.9;
    std::cout << static_cast<int>(d) << ' ' << static_cast<int>(Level::High) << '\n';

    Level l = static_cast<Level>(1);
    std::cout << (l == Level::Low) << '\n';

    int x = 42;
    void* vp = &x;
    int* ip = static_cast<int*>(vp);              // back to the original type
    std::cout << *ip << '\n';

    Meters m = static_cast<Meters>(2.5);          // calls the explicit constructor
    std::cout << m.v << '\n';

    Report r;
    r.print();
}
```
- Output:
```
-3 3
1
42
2.5
report
```
- `static_cast<int>(-3.9)` truncates toward zero (`-3`), it does not round down.
- The CRTP downcast is safe because `Printable<Report>` is only ever a base of `Report`.

#### Example 3: const_cast: the legitimate idiom and the UB
- Reusing a const member function for the non-const overload, then the classic UB.
```cpp
#include <iostream>
#include <utility>
#include <vector>

class Table {
    std::vector<int> cells_{1, 2, 3};
public:
    const int& at(std::size_t i) const {
        // imagine bounds checks and logging here
        return cells_.at(i);
    }
    int& at(std::size_t i) {                 // reuse the const version
        return const_cast<int&>(std::as_const(*this).at(i));
    }
};

int main() {
    Table t;
    t.at(1) = 20;                            // fine: cells_ is not const
    std::cout << t.at(1) << '\n';

    const int ci = 10;                       // defined const
    int* q = const_cast<int*>(&ci);
    *q = 20;                                 // UB: writing a const object
    std::cout << ci << ' ' << *q << '\n';    // one possible output: 10 20
}
```
- Output (GCC 11, -O0; the second line is one possible result of UB):
```
20
10 20
```
- The idiom is safe because `*this` is non-const in the non-const overload, so the referenced element is not a const object.
- For `ci` the compiler substituted the constant `10`; the write landed in memory nobody reads.

#### Example 4: Type punning: reinterpret_cast vs memcpy vs std::bit_cast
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

#### Example 5: explicit constructors, explicit operator bool and explicit(bool)
- Conversions you want, conversions you block, and conditional explicitness.
```cpp
#include <iostream>
#include <string>
#include <type_traits>
#include <utility>

struct Seconds {
    double v;
    explicit Seconds(double s) : v(s) {}
};
void wait_for(Seconds s) { std::cout << "wait " << s.v << "s\n"; }

struct File {
    int fd = -1;
    explicit operator bool() const { return fd >= 0; }
};

template <class T>
struct Box {
    T value;
    template <class U>
    explicit(!std::is_convertible_v<U, T>) Box(U&& u) : value(std::forward<U>(u)) {}
};

int main() {
    // wait_for(5000);              // error: explicit, no implicit conversion
    wait_for(Seconds{5.0});

    File f{3};
    if (f) std::cout << "open\n";   // contextual conversion: allowed
    // bool b = f;                  // error: explicit operator bool
    std::cout << !f << '\n';        // contextual: allowed

    Box<std::string> s1 = "implicit ok";       // const char* converts implicitly
    // Box<std::string> s2 = 42;               // error: explicit for int
    Box<std::string> s3{std::string(3, 'x')};
    std::cout << s1.value << ' ' << s3.value << '\n';
}
```
- Output:
```
wait 5s
open
0
implicit ok xxx
```
- `explicit(!std::is_convertible_v<U, T>)` mirrors the wrapped type: implicit where `T` itself would convert implicitly, explicit otherwise. `std::pair`, `std::tuple` and `std::optional` constructors use this rule.

#### Example 6: Overload resolution by conversion rank
- Exact match, promotion, conversion, user-defined, and the pointer-to-bool trap.
```cpp
#include <iostream>
#include <string>

void g(int)    { std::cout << "g(int) "; }
void g(double) { std::cout << "g(double) "; }

void show(bool)               { std::cout << "show(bool)\n"; }
void show(const std::string&) { std::cout << "show(string)\n"; }

void h(int)   { std::cout << "h(int)\n"; }
void h(char*) { std::cout << "h(char*)\n"; }

int main() {
    g(1); g('a'); g(2.5f); g(true);
    std::cout << '\n';
    // g(3L);                    // error: ambiguous (both are conversions)

    show("text");                // pointer-to-bool beats user-defined conversion
    show(std::string("text"));

    h(0);                        // 0 is an int
    h(nullptr);
}
```
- Output:
```
g(int) g(int) g(double) g(int) 
show(bool)
show(string)
h(int)
h(char*)
```
- `'a'` and `true` promote to `int`; `2.5f` promotes to `double`. Promotions beat conversions.
- `"text"` decays to `const char*`, which converts to `bool` by a standard conversion; that outranks the user-defined conversion to `std::string`. Fix: add `show(const char*)`. A `show(std::string_view)` overload does not help: `const char*` to `string_view` is also user-defined, so `bool` still wins.

#### Example 7: Promotion and signed/unsigned in arithmetic
- Small types widen, mixed signedness wraps, and C++20 safe comparisons.
```cpp
#include <cstdint>
#include <iostream>
#include <type_traits>
#include <utility>
#include <vector>

int main() {
    std::uint8_t a = 200, b = 100;
    auto sum = a + b;                                 // promoted to int
    std::uint8_t stored = a + b;                      // converted back: 300 mod 256
    static_assert(std::is_same_v<decltype(sum), int>);
    std::cout << sum << ' ' << int(stored) << '\n';

    std::cout << (-1 < 1u) << ' ' << (-1 < static_cast<unsigned short>(1)) << ' '
              << std::cmp_less(-1, 1u) << '\n';

    std::vector<int> v;
    std::cout << v.size() - 1 << ' ' << std::ssize(v) - 1 << '\n';

    std::cout << std::uint8_t(65) << ' ' << +std::uint8_t(65) << '\n';
}
```
- Output:
```
300 44
0 1 1
18446744073709551615 -1
A 65
```
- `-1 < 1u`: the `int` converts to `unsigned`; `-1 < (unsigned short)1`: `unsigned short` promotes to `int` first, so the comparison is signed.
- Unary `+` promotes `uint8_t` to `int`, which prints the number instead of the character.

### QUICK_REFERENCE: Cheat Sheet

#### Which cast?
| Need | Use |
|---|---|
| Numeric or enum conversion | `static_cast` |
| Downcast, dynamic type unknown | `dynamic_cast` (pointer: check null) |
| Downcast, type guaranteed (CRTP) | `static_cast` |
| Call non-const legacy API that does not write | `const_cast` |
| Pointer to integer, raw addresses | `reinterpret_cast` to `std::uintptr_t` |
| Read the bits of a value as another type | `std::bit_cast` (C++20) or `std::memcpy` |
| Exact dynamic type check | `typeid(*p) == typeid(T)` |
| Enum to its integer | `std::to_underlying` (C++23) or `static_cast` |

#### Failure modes
| Expression | Result on failure |
|---|---|
| `dynamic_cast<D*>(p)` | `nullptr` |
| `dynamic_cast<D&>(r)` | `std::bad_cast` |
| `typeid(*p)`, `p` null, polymorphic | `std::bad_typeid` |
| `static_cast<D*>(p)` wrong type | UB (UBSan `vptr` check) |
| `const_cast` then write to a const object | UB |
| `*reinterpret_cast<U*>(&t)` | Usually aliasing UB |
| `static_cast<int>(1e10)` | UB (`-fsanitize=float-cast-overflow`) |
| `dynamic_cast` on non-polymorphic source | Compile error |
| `dynamic_cast` / `typeid` with `-fno-rtti` | Compile error |

#### Conversion ranking
| Rank | Examples |
|---|---|
| Exact match | identity, array/function to pointer, add `const` |
| Promotion | `char`/`short`/`bool` to `int`, `float` to `double` |
| Conversion | `int` to `long`/`double`, pointer to `bool`, derived to base |
| User-defined | converting constructor, conversion operator (max one) |
| Ellipsis | `f(...)` |

#### Interview one-liners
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
