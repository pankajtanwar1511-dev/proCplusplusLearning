## TOPIC: Linkage, ODR and inline

### INTERVIEW_QA: Interview Questions with Detailed Answers

#### Q1: What is a translation unit, and what does "linkage" mean?
**Difficulty:** #beginner
**Category:** #linkage #build_model
**Concepts:** #translation_unit #declaration #definition

**Answer:**
A translation unit is one source file after preprocessing: the `.cpp` plus all included headers, pasted in. Each TU is compiled separately into an object file. Linkage is the property of a name that decides whether declarations of it in different scopes or TUs refer to the same entity: external (same across TUs), internal (private to one TU) or none (local scope only).

**Explanation:**
- The compiler never sees two TUs at once; the linker only sees symbols. Anything that must agree across TUs is therefore checked weakly or not at all.
- Declarations can repeat; definitions create the entity and are limited by the ODR.
- `nm -C file.o` shows the result: `T`/`B`/`D` global symbols (external), `t`/`b`/`d` local ones (internal), `U` undefined references.
- ❌ Common wrong answer: "Linkage is about whether the linker links a library." That is linking; linkage is a property of names in the language.
- ✅ What a strong answer adds: "Most mysterious link errors are a declaration and a definition disagreeing on linkage or on mangled name."

**Key takeaway:** TU = one preprocessed file; linkage = whether a name means the same thing in other TUs.

---

#### Q2: What is the difference between `static` at namespace scope and an unnamed namespace?
**Difficulty:** #beginner
**Category:** #linkage
**Concepts:** #internal_linkage #anonymous_namespace

**Answer:**
Both give internal linkage: the name is private to the TU and the same name in another TU is a different entity. The unnamed namespace is preferred in modern C++ because it also works for types (classes, enums, aliases) and groups helpers in one block; `static` can only be applied to functions and variables.

**Explanation:**
- Two TUs each with `namespace { int calls; int describe(); }` link fine and each has its own `calls`.
- Types are where it matters: two `.cpp` files each defining a helper `struct Token` with external linkage is an ODR violation that crashed at run time; wrapping each in `namespace { }` fixes it.
- `nm -C` shows `(anonymous namespace)::calls` as a local `b` symbol.
- Do not use either in headers: every includer gets its own copy.
- ❌ Common wrong answer: "The unnamed namespace has external linkage with a unique name." That was the C++03 wording; since C++11 its members have internal linkage.
- ✅ What a strong answer adds: "File-local helper classes are the most overlooked case; they need the unnamed namespace."

**Key takeaway:** Use an unnamed namespace for everything file-local, especially types.

---

#### Q3: Why can you put `const int limit = 5;` in a header but not `int limit = 5;`?
**Difficulty:** #intermediate
**Category:** #linkage #headers
**Concepts:** #const_internal_linkage #inline_constexpr

**Answer:**
In C++, a namespace-scope `const` (or `constexpr`) variable that is not `extern` or `inline` has internal linkage, so each TU gets its own private copy and the linker never sees a duplicate. A non-const `int limit = 5;` has external linkage, so two TUs including it give "multiple definition of `limit`".

**Explanation:**
- Side effect: one object per TU. `&limit` differs between TUs (observed `false` when comparing addresses from two TUs).
- `extern const int limit;` in another TU cannot find a plain `const` definition: "undefined reference".
- C++17 fix: `inline constexpr int limit = 5;` has external linkage and one object (observed `true` for the same address test).
- This differs from C, where `const` globals have external linkage.
- ❌ Common wrong answer: "Because `const` values are replaced by the compiler, so no variable exists." Often true after optimization, but the rule is about linkage, and taking the address creates per-TU objects.
- ✅ What a strong answer adds: "For mutable header globals use `inline int x = 0;` (C++17); for constants use `inline constexpr`."

**Key takeaway:** Header `const` = one copy per TU; header `inline constexpr` = one object.

---

#### Q4: What is the One Definition Rule?
**Difficulty:** #intermediate
**Category:** #odr
**Concepts:** #odr #ifndr #odr_use

**Answer:**
Three parts: no TU may define an entity twice; every non-inline function or variable that is odr-used must have exactly one definition in the whole program; and entities that may be defined in several TUs (classes, enums, inline functions and variables, templates) must have identical definitions everywhere, token for token and with the same meaning. Breaking the third part is "ill-formed, no diagnostic required".

**Explanation:**
- Part 1 is a compile error; part 2 usually a link error ("undefined reference", "multiple definition").
- Part 3 is the dangerous one: weak symbols are merged without comparison, so the program links and misbehaves.
- "Same meaning" includes name lookup: a header inline function that calls an overload visible in one TU but not another, or uses a `static` / unnamed-namespace variable, violates the ODR even with identical tokens.
- Odr-use: needing the entity's address or definition (calling a function, binding a reference, taking `&`), not just using a compile-time value.
- ❌ Common wrong answer: "ODR means each function can only be defined once." Inline functions, classes and templates are defined many times legally.
- ✅ What a strong answer adds: "IFNDR means the toolchain is allowed to stay silent, and in practice it does."

**Key takeaway:** One definition, or several identical ones for inline entities; mismatches are silent UB.

---

#### Q5: What does the `inline` keyword mean on a function today?
**Difficulty:** #beginner
**Category:** #inline #odr
**Concepts:** #inline_function #weak_symbol #comdat

**Answer:**
It means the function may be defined in multiple TUs (typically in a header), and all those definitions are one entity with one address. The "please inline the call" meaning survives only as a weak hint; compilers inline non-`inline` functions and may refuse `inline` ones.

**Explanation:**
- Implicitly inline: member functions defined in the class body, `constexpr`/`consteval` functions.
- GCC emits each copy as a weak symbol (`W` in `nm`) in a COMDAT group; the linker keeps one.
- A function-local `static` in an inline function is one object program-wide (`u` in `nm`).
- To force or forbid inlining, compilers have their own attributes (`[[gnu::always_inline]]`, `[[gnu::noinline]]`), not `inline`.
- ❌ Common wrong answer: "`inline` makes the code faster because calls are replaced by the body." The optimizer makes that decision.
- ✅ What a strong answer adds: "`inline` is an ODR feature: it is what makes header-only functions legal."

**Key takeaway:** `inline` = "multiple identical definitions allowed", not "inline this".

---

#### Q6: What happens if two TUs define the same `inline` function differently?
**Difficulty:** #advanced
**Category:** #odr #undefined_behavior
**Concepts:** #odr_violation #weak_symbol #optimization_level

**Answer:**
The program violates the ODR and is ill-formed with no diagnostic required. In practice the linker keeps one of the weak copies (chosen by link order), so calls that were not inlined all use that copy, while calls that were inlined use their own TU's body. Behaviour changes with optimization level and link order.

**Explanation:**
- Observed (GCC 11): `version()` returning 1 in `a.cpp` and 2 in `b.cpp`: `-O0` printed `11` or `22` depending on link order, `-O2` printed `12`.
- No warning from compiler, linker or `-flto -Wodr`.
- Real causes: macros that change a header between libraries (`NDEBUG`, feature flags, packing pragmas), two versions of the same header-only library, copy-pasted helpers with the same name.
- Class definitions that differ are worse: member offsets differ, so code from one TU corrupts objects from another (crash, stack smashing).
- ❌ Common wrong answer: "The linker reports a multiple definition error." Not for inline functions: multiple definitions are expected and merged.
- ✅ What a strong answer adds: "Debug and release builds can behave differently because of this; it is a classic 'works in release, crashes in debug' bug."

**Key takeaway:** Differing inline definitions link silently and behave according to inlining decisions.

---

#### Q7: What are inline variables (C++17), and what problem do they solve?
**Difficulty:** #intermediate
**Category:** #inline #modern_cpp
**Concepts:** #inline_variable #static_data_member

**Answer:**
An inline variable may be defined in every TU (in a header) and is still one object in the program. It lets you define global variables and static data members in headers: `inline int counter = 0;`, `struct Config { inline static int count = 0; };`, with no separate `.cpp` definition.

**Explanation:**
- Before C++17: `static int count;` in the class plus `int Config::count = 0;` in exactly one `.cpp`.
- `static constexpr` data members are implicitly inline since C++17.
- Any type and initializer is allowed: `inline static const std::string name = "cfg";`. GCC adds a guard variable so the dynamic initializer runs once even though many TUs contain it.
- `inline` here has nothing to do with inlining code; it is purely an ODR relaxation.
- ❌ Common wrong answer: "Inline variables are copied into each TU like `static`." That is the `static`/`const` behaviour; inline variables are one shared object.
- ✅ What a strong answer adds: "It also fixes the C++14 link error when a `static constexpr` member is passed by `const&`."

**Key takeaway:** `inline` variable = header-defined, single object, C++17.

---

#### Q8: Why did `std::min(x, Limits::max_items)` fail to link in C++14 but work in C++17?
**Difficulty:** #advanced
**Category:** #odr #static_members
**Concepts:** #odr_use #static_constexpr #inline_variable

**Answer:**
In C++14, `static constexpr int max_items = 64;` inside the class is only a declaration. Reading its value is fine, but `std::min` takes `const int&`, which odr-uses the member and requires a real definition (`constexpr int Limits::max_items;` in one `.cpp`). Without it: "undefined reference to `Limits::max_items`". In C++17 `static constexpr` members are implicitly inline, so the in-class line is the definition.

**Explanation:**
- Observed with GCC 11: `-std=c++14 -O0` link error; `-std=c++14 -O2` linked and printed `64` (inlining removed the reference); `-std=c++17` fine at all levels.
- Other odr-uses that trigger it: `vec.push_back(Limits::max_items)`, binding `const auto&`, taking the address.
- Workarounds in old code: `+Limits::max_items` (forces a prvalue copy) or an out-of-class definition.
- ❌ Common wrong answer: "`constexpr` values never need storage." They do once their address or a reference is needed.
- ✅ What a strong answer adds: "Optimization-dependent link errors are a hint that something is odr-used without a definition."

**Key takeaway:** Pre-C++17, binding a reference to a `static constexpr` member needs an out-of-class definition.

---

#### Q9: What does `extern "C"` do, and what are its limitations?
**Difficulty:** #intermediate
**Category:** #linkage #interop
**Concepts:** #language_linkage #name_mangling

**Answer:**
It gives a function C language linkage: no C++ name mangling, so the symbol is just the function name (`add_c` instead of `_Z7add_cppii`). That makes it callable from C, findable with `dlsym`, and usable from other languages. Limitations: no overloading under the same name, and the declarations on both sides are not type-checked against each other.

**Explanation:**
- Two `extern "C"` overloads in one TU: "conflicting declaration of C function".
- A mismatch across TUs is not detected: a function defined as `notify(double)` and called via a declaration `notify(int)` printed `notify 0.000000` for `notify(42)` (wrong register on x86-64).
- The body is still C++: exceptions, templates inside, classes all work, but exceptions must not escape into C callers; make such entry points `noexcept`.
- Typical header idiom: `#ifdef __cplusplus` / `extern "C" {` / `#endif` around C declarations.
- ❌ Common wrong answer: "`extern "C"` compiles the function as C code." It only changes linkage and naming.
- ✅ What a strong answer adds: "Name mangling is what makes C++ overloading work at link time; `extern "C"` gives it up."

**Key takeaway:** `extern "C"` = unmangled symbol, no overloading, no cross-TU type check.

---

#### Q10: How do you share a global variable between `.cpp` files correctly?
**Difficulty:** #beginner
**Category:** #linkage
**Concepts:** #extern #definition #inline_variable

**Answer:**
Either declare it `extern int total_events;` in a header and define `int total_events = 0;` in exactly one `.cpp`, or (C++17) define `inline int total_events = 0;` in the header. Both give one object with external linkage.

**Explanation:**
- `int total_events = 0;` in a header without `inline`: "multiple definition".
- `extern` declarations everywhere and no definition: "undefined reference".
- `extern int x = 0;` with an initializer is a definition (GCC warns "initialized and declared 'extern'").
- Neither form solves initialization order between TUs: for dynamically initialized globals use a function-local static or `constinit` (Memory & Ownership, topic 01).
- Shared mutable globals are a design smell; prefer passing dependencies explicitly.
- ❌ Common wrong answer: "Use `static` in the header so every file can see it." Every file then has its own variable; updates in one TU are invisible to the others.
- ✅ What a strong answer adds: the `nm` view: `B total_events` in the defining TU, `U total_events` everywhere else.

**Key takeaway:** One definition plus `extern` declarations, or one `inline` definition in a header.

---

#### Q11: Why does `constinit static int hits = 0;` inside a class not compile, and how do you fix it?
**Difficulty:** #intermediate
**Category:** #static_members #modern_cpp
**Concepts:** #constinit #inline_variable

**Answer:**
A non-inline, non-const static data member declared in the class is only a declaration, and declarations cannot have initializers; `constinit` does not change that. GCC: "ISO C++ forbids in-class initialization of non-const static member". Fix: `inline static constinit int hits = 0;`, or declare in the class and define `constinit int Stats::hits = 0;` in one `.cpp`.

**Explanation:**
- `inline` answers "where is it defined" (in the header); `constinit` answers "how is it initialized" (constant initialization, still mutable).
- Combined, they give a header-defined, mutable, guaranteed constant-initialized static member: useful for counters and flags read during static initialization.
- `constinit` cannot be combined with `constexpr` (redundant) and does not imply `const`.
- ❌ Common wrong answer: "`constinit` replaces the need for the `.cpp` definition." That is what `inline` does.
- ✅ What a strong answer adds: "These keywords are orthogonal; reading each as answering one question avoids the confusion."

**Key takeaway:** In-class `constinit` static members need `inline`.

---

#### Q12: Does `constinit` fix the static initialization order problem?
**Difficulty:** #advanced
**Category:** #initialization #modern_cpp
**Concepts:** #constinit #constant_initialization #siof

**Answer:**
Only indirectly. A variable with a constant initializer is already constant-initialized before any dynamic initialization, with or without `constinit`. `constinit` adds a compile-time check that it stays that way: if the initializer stops being a constant expression, the build fails instead of silently becoming order-dependent dynamic initialization.

**Explanation:**
- Observed: `int port = default_port();` with a `constexpr` function; another TU's `int backup_port = port + 1;` printed `8081` in both link orders without `constinit`.
- With a non-`constexpr` `default_port()`, the same code printed `8081` or `1` depending on link order (GCC 11, -O0 and -O2).
- `constinit` cannot help a type whose constructor is not `constexpr` (most `std::string` uses, maps).
- Real fixes for dynamic objects: function-local statics (construct on first use), or removing cross-TU dependencies (Memory & Ownership, topic 01).
- ❌ Common wrong answer: "`constinit` makes the variable initialize first, so others wait for it." There is no run-time mechanism; it is a compile-time requirement.
- ✅ What a strong answer adds: "`constinit` is a regression guard on top of something the compiler already does."

**Key takeaway:** Constant initializers already avoid the order problem; `constinit` makes sure they stay constant.

---

#### Q13: Why are templates defined in headers, and what do explicit instantiation and `extern template` do?
**Difficulty:** #intermediate
**Category:** #templates #odr
**Concepts:** #implicit_instantiation #explicit_instantiation #extern_template

**Answer:**
A template is instantiated in each TU that uses it, so the compiler needs the full definition there; the duplicate instantiations are weak symbols merged by the linker. An explicit instantiation definition (`template double total<double>(...);`) generates the code in one TU; `extern template` in the header tells other TUs not to instantiate it and to reference that one copy.

**Explanation:**
- Observed with `nm -C`: `stats.o` had `W double total<double>(...)`, `main.o` had `U double total<double>(...)` and its own `W int total<int>(...)`.
- Benefits: shorter compile times, smaller object files for heavy templates with common arguments.
- Alternative for hiding template code: declare in the header, define plus explicitly instantiate the supported types in a `.cpp` (fails to link for other types).
- ODR traps: an explicit specialization must be visible before any use in every TU; templates depending on macros or on overloads visible at instantiation can differ per TU.
- ❌ Common wrong answer: "Templates in headers cause multiple definition errors." Instantiations are merged like inline functions.
- ✅ What a strong answer adds: "`extern template` suppresses implicit instantiation; only `inline` functions are still instantiated for inlining, so whether other TUs inline the rest is up to the compiler (Clang 14 -O2 inlined the non-inline `total<double>`, GCC 11 -O2 called it)."

**Key takeaway:** Templates follow inline-like ODR rules; `extern template` centralizes instantiation.

---

#### Q14: How can you detect ODR violations?
**Difficulty:** #advanced
**Category:** #tooling #odr
**Concepts:** #wodr #lto #asan #nm

**Answer:**
Partially, with tools: GCC's `-flto -Wodr` reports classes and enums defined differently across TUs; AddressSanitizer reports the same global defined in several instrumented shared libraries ("odr-violation"); `nm` shows which objects define which symbols. None of them catches every case, notably differing inline function bodies, so prevention matters most.

**Explanation:**
- Observed `-flto -Wodr`: "type 'struct Token' violates the C++ One Definition Rule", with the first differing field.
- Observed ASan: `int table[4]` in one `.so` and `int table[8]` in another: "AddressSanitizer: odr-violation ... size=16 ... size=32".
- Not reported in GCC 11: two different bodies of `inline int version()`, even with LTO.
- Prevention: unnamed namespaces for all file-local functions and types; one header per entity; no macro-dependent class layouts; consistent compiler flags across libraries; unity builds in CI turn some violations into compile errors.
- ❌ Common wrong answer: "The linker always reports duplicate definitions." Only for strong (non-inline) symbols.
- ✅ What a strong answer adds: "Mixed build flags (`-D_GLIBCXX_DEBUG`, different `-std`) across libraries are an ODR violation at scale."

**Key takeaway:** LTO `-Wodr` and ASan catch some ODR bugs; unnamed namespaces prevent most.

---

#### Q15: Include guards vs `#pragma once`: and do either prevent ODR problems?
**Difficulty:** #beginner
**Category:** #headers #build
**Concepts:** #include_guard #pragma_once #modules

**Answer:**
Both stop a header from being processed twice in the same TU, which prevents redefinition errors inside that TU. Neither does anything across TUs: a non-inline function defined in a guarded header still gives "multiple definition" when two `.cpp` files include it.

**Explanation:**
- Include guards: portable, macro-based; risk of two headers choosing the same macro name.
- `#pragma once`: non-standard but supported by GCC, Clang and MSVC; identifies the file itself, which can misbehave with duplicated files or unusual filesystems.
- Cross-TU safety comes from what the header contains: declarations, classes, `inline` functions and variables, templates, `inline constexpr` constants.
- C++20 modules remove textual inclusion: each module interface is compiled once and macros do not leak, which removes a large class of ODR accidents.
- ❌ Common wrong answer: "`#pragma once` makes the header included only once in the whole program." Once per TU.
- ✅ What a strong answer adds: "Multiple definition errors are fixed by `inline`, not by guards."

**Key takeaway:** Guards protect one TU; the ODR is about all TUs.

---

#### Q16: What is wrong with putting a `static` function or an unnamed namespace in a header?
**Difficulty:** #advanced
**Category:** #headers #odr
**Concepts:** #internal_linkage #code_bloat #odr_violation

**Answer:**
Every TU that includes the header gets its own private copy: duplicated code, and duplicated state if the function has a static local or the namespace holds variables. Worse, an inline function or template in the same header that uses those entities refers to a different entity in each TU, which is an ODR violation even though the text is identical.

**Explanation:**
- `static int next_id()` with a local counter in a header: calls from two TUs printed `1 1 2`; with `inline` instead: `1 2 3`.
- Header `namespace { int cache_hits; } inline void record() { ++cache_hits; }`: at -O0 all increments went to one TU's counter (`3 0` or `0 3` by link order), at -O2 to each TU's own (`2 1`).
- Legitimate exception: `static` or unnamed-namespace helpers in a header that is included by exactly one `.cpp` (an implementation detail split for readability).
- ❌ Common wrong answer: "`static` in a header is the safe way to avoid multiple definition errors." It avoids the error by silently creating many copies.
- ✅ What a strong answer adds: "Use `inline` for shared definitions; reserve internal linkage for `.cpp` files."

**Key takeaway:** Internal linkage in headers duplicates state and can break the ODR for inline code.

---
