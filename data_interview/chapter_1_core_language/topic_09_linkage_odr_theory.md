## TOPIC: Linkage, ODR and inline

### THEORY_SECTION: Core Concepts

#### 1. Mental model
- A **translation unit (TU)** is one `.cpp` file after preprocessing: the file plus everything it `#include`s, textually pasted in. The compiler sees one TU at a time and produces one object file.
- The **linker** joins object files. It only sees **symbols**: names (mangled for C++) with a definition in some object file, or a reference to a definition elsewhere.
- **Declaration** vs **definition**:
  - A declaration introduces a name and its type: `int area(int);`, `extern int total;`, `struct Node;`, `class Config { static int count; };` (the member line).
  - A definition also creates the entity: a function body, a variable with storage, a complete class body.
  - Every definition is a declaration; you may declare many times but (mostly) define once.
- **Linkage** answers: "if the same name is declared in two scopes or two TUs, is it the same entity?"
- The **One Definition Rule (ODR)** answers: "how many definitions may an entity have, and how must they agree?"
- Most link errors and the nastiest silent bugs in this topic come from mixing up those two questions.
- Related topics: static initialization order, magic statics and storage durations are in Memory & Ownership, topic 01; `call_once` in Concurrency, topic 10.

#### 2. The three kinds of linkage
| Linkage | Meaning | Gets it by default |
|---|---|---|
| External | Same entity across all TUs | Namespace-scope functions; non-const namespace-scope variables; classes, enums, templates and their members (when the class itself has external linkage); `inline` variables; `extern` declarations |
| Internal | Private to one TU; same name in another TU is a different entity | Anything declared `static` at namespace scope; everything in an unnamed namespace (C++11); non-inline, non-`extern`, non-`volatile` `const` / `constexpr` namespace-scope variables |
| None | Only visible in its own scope | Local variables, local classes, function parameters |
- C++20 modules add **module linkage**: names in a module's purview that are not exported are visible to other units of the same module only.
- Check with `nm -C file.o`: uppercase letters (`T` text, `D` data, `B` bss, `W` weak, `u` unique) are global symbols; lowercase (`t`, `d`, `b`, `r`) are local (internal linkage). `U` means "undefined here, must come from elsewhere".

#### 3. `static` at namespace scope vs the unnamed namespace
- Both give internal linkage. Two TUs may each define `static int scale` or `namespace { int calls; }` without conflict; each TU gets its own.
- The unnamed namespace is the modern choice:
  - It works for **types** too: `namespace { struct Token {...}; }`. `static` cannot be applied to a class definition.
  - It covers a whole group of helpers with one block.
  - Members of classes defined inside it have internal linkage, which also prevents accidental ODR clashes between TUs.
- `static` has unrelated meanings elsewhere: static storage duration for locals, class-level members for `static` inside a class. Only the namespace-scope use is about linkage.
- In a **header**, both are usually a mistake: every TU that includes it gets its own copy (code and data bloat, and separate state). For example a `static` function in a header with a function-local static counter gives one counter per TU.

#### 4. `const`, `constexpr` and linkage of namespace-scope variables
- In C++ (unlike C), a namespace-scope `const` variable that is not declared `extern` or `inline` has **internal linkage**. `constexpr` variables are implicitly `const`, so the same applies.
  - Reason: `const int limit = 5;` in a header can be included everywhere without "multiple definition" errors.
  - Cost: one object per TU. `&limit` differs between TUs; large `const` tables in headers are duplicated in every object file (usually merged or removed by the optimizer only if the address is never taken).
- `extern const int max_connections;` in another TU does **not** find a plain `const int max_connections = 16;` (internal): link error "undefined reference to `max_connections`". Define it as `extern const int max_connections = 16;` in exactly one TU.
- C++17 `inline constexpr int limit = 16;` in a header: external linkage, one object for the whole program, same address everywhere. Preferred spelling for header constants that might be odr-used.
- `inline` variables are emitted only in TUs that odr-use them (as GNU "unique" symbols, `u` in `nm`); they must be defined in every TU that uses them, which is exactly what a header provides.

#### 5. `extern` and `extern "C"`
- `extern int total_events;` declares without defining. Exactly one TU must define it (`int total_events = 0;`), otherwise "undefined reference".
- `extern int x = 5;` with an initializer is a **definition**. Legal; GCC warns "'x' initialized and declared 'extern'" because it is usually a mistake.
- `extern` does not control initialization order. Reading another TU's dynamically initialized global during static initialization is the static initialization order problem (Memory & Ownership, topic 01).
- **`extern "C"`** (language linkage):
  - Turns off C++ name mangling: `extern "C" int add_c(int, int)` produces the symbol `add_c`; `int add_cpp(int, int)` produces `_Z7add_cppii`.
  - Needed for functions called from C, exported from shared libraries for `dlsym`, or implemented in C and called from C++.
  - Consequence: no overloading. Two `extern "C"` functions with the same name and different parameters: "conflicting declaration of C function".
  - `extern "C"` functions with the same name in different namespaces refer to the same function.
  - C headers usable from C++ wrap their declarations in `#ifdef __cplusplus extern "C" { #endif`.
  - Exceptions must not propagate out of a C++ function into C callers; mark such entry points `noexcept` and translate errors.

#### 6. The One Definition Rule
- **Rule 1, per TU**: no TU may contain more than one definition of any variable, function, class, enum or template (duplicate class definitions in one TU are a compile error: "redefinition").
- **Rule 2, per program**: every **non-inline** function or variable that is **odr-used** must have **exactly one** definition in the whole program.
  - Zero: "undefined reference to ...".
  - Two: "multiple definition of ..." (for ordinary functions and variables, the linker usually catches it).
- **Rule 3, entities allowed in several TUs**: classes, enums, inline functions, inline variables, templates (and their members), default arguments of templates, may be defined in every TU that needs them (that is how headers work), **provided all definitions are identical**:
  - same sequence of tokens, and
  - each name inside means the same entity in every TU (same overloads chosen, same types, same constants).
- Violating rule 3 is **ill-formed, no diagnostic required (IFNDR)**: the compiler sees one TU at a time and the linker sees only symbols, so usually nobody notices. The standard places no requirements on such a program, so its behaviour is effectively undefined.
- "odr-use" roughly means: the address is needed (taking `&x`, binding a reference, calling a function), as opposed to only reading a compile-time constant value.

#### 7. `inline` functions: what the keyword really means today
- Meaning in the standard: "this function may be defined in several TUs; all definitions are the same entity". It also says inline substitution is preferred, but compilers treat that as a weak hint and decide inlining themselves (`-O2` inlines non-`inline` functions too, and may refuse `inline` ones).
- Implicitly inline:
  - Member functions defined inside the class body.
  - `constexpr` and `consteval` functions (and `constexpr` static data members since C++17).
  - Function templates are not "inline", but have the same multiple-definition allowance.
  - Functions defined in a class that are `friend`s.
- How the toolchain implements it (GCC, ELF): each TU that uses the function emits a copy as a **weak** symbol (`W` in `nm`) in its own COMDAT section; the linker keeps one and discards the rest without comparing them.
- Consequence of different bodies (ODR violation): `inline int version()` returns 1 in `a.cpp` and 2 in `b.cpp` (observed with GCC 11; one possible result of an ill-formed program):
  - At -O0 calls are not inlined; the linker keeps one copy and **both** TUs call it: prints `11` or `22` depending on link order.
  - At -O2 each TU inlines its own body: prints `12`.
  - No warning at any level; `-flto -Wodr` (GCC 11) did not report differing function bodies either.
- A function-local `static` in an `inline` function is one object for the whole program (same entity). In a `static` (internal) function in a header it is one object per TU.

#### 8. Inline variables and static data members (C++17)
- Before C++17, a `static` data member declared in the class needed exactly one out-of-class definition in a `.cpp`:
  - `struct Config { static int count; };` plus `int Config::count = 0;` in one TU.
  - Exception: `static const` integral members with an in-class initializer could be used as constants without a definition, **unless odr-used**. Binding them to a `const&` (`std::min(x, Config::max_items)`, `push_back(Config::max_items)`) needed the out-of-class definition: "undefined reference to `Config::max_items`" at -O0 with `-std=c++14`, while -O2 often linked because the call was inlined away.
- C++17 **inline variables**:
  - `inline static int count = 0;` inside the class is a definition; no `.cpp` line needed.
  - `static constexpr` data members are implicitly `inline`, so the odr-use link error above disappears in C++17.
  - Namespace-scope `inline int counter = 0;` in a header: one object for the whole program.
  - Any type and any initializer: `inline static const std::string name = "cfg";` is dynamically initialized once; GCC emits a guard variable so that the many TUs carrying the initializer run it only once.
- An out-of-class definition `constexpr int Config::max_items;` is still allowed in C++17 but deprecated (redundant).
- `inline` on a variable is about the ODR, not about inlining; "inline variable" does not mean "replaced by its value".

#### 9. `constinit` and static members
- `constinit` (C++20) requires constant (static) initialization, and does **not** make the variable `const`. Details and the init-order story: Memory & Ownership, topic 01.
- In a class, `constinit` does not make a static member a definition. `struct Stats { constinit static int hits = 0; };` fails: "ISO C++ forbids in-class initialization of non-const static member 'Stats::hits'".
  - Correct: `inline static constinit int hits = 0;` (C++20), or declare `constinit static int hits;` in the class and define `constinit int Stats::hits = 0;` in one `.cpp`.
- `constinit` does not "fix" initialization order by itself when the initializer is already a constant expression:
  - `int port = default_port();` with a `constexpr` `default_port()` is already constant-initialized. Another TU's `int backup_port = port + 1;` printed `8081` in both link orders without `constinit`.
  - With a non-`constexpr` `default_port()`, the same code printed `8081` or `1` depending on link order (at -O0 and at -O2, GCC 11).
  - What `constinit` adds: a compile error ("'constinit' variable does not have a constant initializer") if someone later makes the initializer non-constant. It is a guard against regressions, not a run-time mechanism.
- Three different problems, three tools:
  - "Where do I define a static member or header global?" `inline` (C++17).
  - "Must this be initialized before any dynamic initialization?" `constinit` (C++20).
  - "Initialize when first used, safely across TUs and threads?" function-local static (Memory & Ownership, topic 01).

#### 10. Templates and the ODR
- Templates must normally be defined in headers: each TU that uses `total<double>` instantiates it implicitly, and the linker merges the copies (weak/COMDAT, like inline functions).
- Explicit instantiation controls where code is generated:
  - `template double total<double>(const std::vector<double>&);` in one `.cpp`: an explicit instantiation definition.
  - `extern template double total<double>(const std::vector<double>&);` in the header: other TUs must not instantiate it; they reference the one copy (`U` in `nm`).
  - Benefit: faster builds and smaller objects for heavy templates with a few common arguments.
  - Inlining in the other TUs is implementation-specific: the standard keeps implicit instantiation (for inlining) only for `inline` functions ([temp.explicit]). For the non-inline `total<double>` of Example 6 at -O2, Clang 14 still inlined it into `main.o`, while GCC 11 emitted a call (`U` in `nm`).
- ODR traps specific to templates:
  - An explicit specialization must be declared before the first use that would cause implicit instantiation, in every TU. One TU using the primary template and another the specialization for the same arguments is IFNDR.
  - Templates whose behaviour depends on macros (`#ifdef DEBUG`) or on which overloads were visible at the point of instantiation can silently differ between TUs.
- Unity builds (several `.cpp` files concatenated into one TU) turn some hidden ODR violations into compile errors, and turn harmless duplicate internal names into real clashes.

#### 11. Headers: include guards, `#pragma once`, and what belongs in a header
- Include guards (`#ifndef WIDGET_H / #define WIDGET_H / #endif`) or `#pragma once` stop **one TU** from seeing a header twice (rule 1 of the ODR). They do nothing across TUs.
- `#pragma once`: not in the standard but supported by GCC, Clang and MSVC; identifies files by path/inode, which can fail with copies of the same header in two locations or odd network filesystems. Guards are text-based and portable but can collide if two headers pick the same macro name.
- Safe in headers: declarations; class definitions; `inline` functions and variables; templates; `constexpr` / `inline constexpr` constants; `extern` declarations.
- Not safe in headers: non-inline function definitions and non-inline non-const variable definitions ("multiple definition"); `static` or unnamed-namespace entities (one copy per TU; and an inline function or template in the header that uses them is an ODR violation, because each TU's definition refers to a different entity); `using namespace` at namespace scope.
- C++20 **modules** replace textual inclusion: a module interface is compiled once, exports only what it marks `export`, and macros do not leak. This removes most accidental ODR differences caused by include order and macros. Toolchain and build-system support arrived only in recent compiler versions and is still uneven; interviews mostly ask what problem they solve.

#### 12. Detecting ODR and linkage problems
| Tool | Catches | Misses |
|---|---|---|
| Linker errors | Missing definitions ("undefined reference"), duplicate strong definitions ("multiple definition") | Inline/template/class mismatches (weak symbols are merged silently) |
| `nm -C`, `objdump -t` | Shows which TU defines what, with which linkage (`T`/`W`/`u`/`t`/`U`) | Interpretation is manual |
| `-flto -Wodr` (GCC) | Classes/enums with the same name and different definitions across TUs: "type 'struct Token' violates the C++ One Definition Rule" | Different function bodies (not reported for `inline int version()` in GCC 11) |
| ASan `detect_odr_violation` (on by default, level 2) | The same global defined in several instrumented modules (shared libraries), with different sizes or the same size (level 1 reports only size mismatches): "AddressSanitizer: odr-violation" | Classes and functions; globals within one executable (the static linker already rejects them) |
| ASan `check_initialization_order=1` | Reading a not-yet-initialized global during dynamic initialization | Order of destruction |
| Unity builds, `-Wl,--detect-odr-violations` (gold) | Some duplicate class definitions | Not comprehensive |
- Prevention beats detection: put every file-local helper (functions **and types**) in an unnamed namespace, keep one definition per header, and avoid macros that change class layouts.

#### 13. Misconceptions to unlearn
- ❌ "`inline` means the compiler will inline the function." ✅ It means "may be defined in several TUs"; inlining is the optimizer's decision.
- ❌ "Include guards prevent multiple definition errors." ✅ Only within one TU; across TUs you need `inline` or a single definition.
- ❌ "A `const` global in a header is one shared object." ✅ It has internal linkage: one copy per TU, different addresses. Use `inline constexpr`.
- ❌ "If the program links, there is no ODR violation." ✅ Mismatched inline functions and classes link silently; it is IFNDR.
- ❌ "Two `.cpp` files can each define their own helper `struct Node`." ✅ Not with external linkage; put it in an unnamed namespace.
- ❌ "`static` and the unnamed namespace are equivalent." ✅ Both give internal linkage, but only the unnamed namespace works for types.
- ❌ "`constinit` makes globals initialize in the right order." ✅ It only enforces constant initialization; it cannot order dynamic initialization.
- ❌ "`constinit static int x = 0;` in a class works like `inline static`." ✅ It does not compile; you still need `inline`.
- ❌ "`extern` makes a variable shared with the right initialization order." ✅ It only declares; it does nothing for order.
- ❌ "`extern "C"` means compiled as C." ✅ It changes name mangling and calling convention linkage; the body is still C++.

### EDGE_CASES: Traps and Misconceptions

#### Edge Case 1: Different inline bodies, different answers per optimization level
- `a.cpp`: `inline int version() { return 1; }`; `b.cpp`: `inline int version() { return 2; }`.
- Observed (GCC 11; one possible result, the program is IFNDR):
  - `-O0`: `11` (link order `a b`) or `22` (link order `b a`): the linker keeps one weak copy.
  - `-O2`: `12` in both orders: each TU inlines its own copy.
- No compiler, linker or `-flto -Wodr` diagnostic (GCC 11). Typical real-world cause: a header compiled with different `#define`s in two libraries.

#### Edge Case 2: Same class name in two `.cpp` files
- `parser.cpp` defines `struct Token { std::string text; Token() : text("parser") {} };`, `lexer.cpp` defines `struct Token { int kind; Token() : kind(7) {} };`.
- Both constructors are inline (defined in the class), so both TUs emit a weak `Token::Token()` and the linker keeps one.
- Observed (GCC 11, -O0): one link order died with `*** stack smashing detected ***`, the other with `std::bad_alloc`: one TU ran the other's constructor on an object of the wrong size.
- At -O2 the constructors were inlined and it printed the "right" answer: the bug hides in release builds.
- `-flto -Wodr`: "type 'struct Token' violates the C++ One Definition Rule". Fix: wrap each file-local type in `namespace { }`.

#### Edge Case 3: `const` at namespace scope is per TU
- `const int limit = 5;` in a header: each TU has its own `limit` (`nm` shows a local `r` symbol), so `&limit` differs between TUs.
- `extern const int limit;` in another TU fails to link if the definition is a plain `const` (internal): "undefined reference to `limit`".
- C++17 `inline constexpr int limit = 5;`: one object, external linkage.

#### Edge Case 4: `static` functions in headers duplicate their state
- `static int next_id() { static int counter = 0; return ++counter; }` in a header included by two TUs.
- Each TU has its own `next_id` and its own `counter`. Calls alternating between TUs printed `1 1 2` instead of `1 2 3`.
- With `inline` instead of `static`: one function, one counter, `1 2 3`.

#### Edge Case 5: Odr-use of a `static const` member before C++17
- `struct Limits { static constexpr int max_items = 64; };` then `std::min(requested, Limits::max_items)`.
- `-std=c++14 -O0`: link error "undefined reference to `Limits::max_items`", because `std::min` takes `const int&`, which needs an object with an address.
- `-std=c++14 -O2`: linked and printed `64` (the call was inlined): a build that breaks only in debug.
- `-std=c++17`: fine at any level, `static constexpr` members are implicitly inline.

#### Edge Case 6: `extern "C"` and overloading
- `extern "C" void notify(int); extern "C" void notify(double);` in one TU: "conflicting declaration of C function 'void notify(double)'".
- The symbol name is just `notify`, so there is no way to distinguish overloads.
- Across TUs with mismatched declarations nothing is checked: the linker connects them by name. Defined as `notify(double)`, called through a declaration `notify(int)` with `42`: printed `notify 0.000000` (x86-64: the `int` went into a general register, the function read a floating-point register).

#### Edge Case 7: Unnamed namespace inside a header
- `namespace { int cache_hits = 0; } inline void record() { ++cache_hits; }` in a header.
- Each TU's `record` refers to a different `cache_hits`, so the inline function's definitions are not "the same" across TUs: an ODR violation (IFNDR) even though every token is identical.
- Observed (two TUs each calling `record()`, then reading their own `cache_hits`): `-O0` printed `3 0` or `0 3` depending on link order (the surviving `record` increments one TU's counter only); `-O2` printed `2 1` (each TU inlined its own).
- Never put internal-linkage entities in headers that inline functions or templates use.

#### Edge Case 8: `constinit` on an in-class static member
- `struct Stats { constinit static int hits = 0; };` does not compile: "ISO C++ forbids in-class initialization of non-const static member".
- `constinit` is an initialization requirement, not a definition-placement tool. Write `inline static constinit int hits = 0;`.

### CODE_EXAMPLES: Practical Demonstrations

#### Example 1: A linkage tour across three files
- Internal helpers with the same names in two TUs, one shared external counter.
- Build: `g++ -std=c++20 audio.cpp video.cpp main.cpp`.
```cpp
// ---- audio.cpp ----
namespace {                          // internal linkage: private to this TU
int calls = 0;
int describe() { return 100; }
}
static int scale = 2;                // also internal (older spelling)
int total_events = 0;               // external linkage: the single definition

int audio_tick() {
    ++calls;
    ++total_events;
    return describe() * scale + calls;
}

// ---- video.cpp ----
namespace {                          // same names as audio.cpp: no clash
int calls = 0;
int describe() { return 200; }
}
static int scale = 3;
extern int total_events;             // declaration only: defined in audio.cpp

int video_tick() {
    ++calls;
    ++total_events;
    return describe() * scale + calls;
}

// ---- main.cpp ----
#include <iostream>
int audio_tick();                    // functions are extern by default
int video_tick();
extern int total_events;

int main() {
    std::cout << audio_tick() << ' ' << video_tick() << ' ' << video_tick() << '\n';
    std::cout << "total_events = " << total_events << '\n';
}
```
- Output:
```
201 601 602
total_events = 3
```
- `nm -C audio.o`: `B total_events`, `T audio_tick()` (global); `d scale`, `b (anonymous namespace)::calls`, `t (anonymous namespace)::describe()` (local).
- `nm -C video.o`: `U total_events`: referenced here, defined elsewhere.

#### Example 2: One constant per TU vs one constant per program
- A header with a plain `constexpr` and an `inline constexpr`; compare addresses seen from two TUs.
- Build: `g++ -std=c++20 a.cpp main.cpp`.
```cpp
// ---- consts.h ----
#pragma once
constexpr int per_tu_limit = 16;          // internal linkage: one object per TU
inline constexpr int one_limit = 16;      // C++17: external linkage, one object

// ---- a.cpp ----
#include "consts.h"
const void* a_per_tu() { return &per_tu_limit; }
const void* a_one() { return &one_limit; }

// ---- main.cpp ----
#include <iostream>
#include "consts.h"
const void* a_per_tu();
const void* a_one();
int main() {
    std::cout << std::boolalpha
              << (a_per_tu() == &per_tu_limit) << ' '
              << (a_one() == &one_limit) << '\n';
}
```
- Output: `false true`.
- `nm -C` of an object using both: `r per_tu_limit` (local read-only data) vs `u one_limit` (GNU unique global: the dynamic linker also keeps one copy across shared libraries).
- The value is the same either way; only identity and duplication differ. Use `inline constexpr` for header constants whose address might be taken (references, pointers, `std::min`).

#### Example 3: What the linker does with two different `inline` bodies
- The classic silent ODR violation, observed at two optimization levels.
- Build: `g++ -std=c++20 -O0 a.cpp b.cpp main.cpp` (then `-O2`, then swap `a.cpp` and `b.cpp`).
```cpp
// ---- a.cpp ----
inline int version() { return 1; }
int version_from_a() { return version(); }

// ---- b.cpp ----
inline int version() { return 2; }      // same name, different body: ODR violation
int version_from_b() { return version(); }

// ---- main.cpp ----
#include <iostream>
int version_from_a();
int version_from_b();
int main() { std::cout << version_from_a() << version_from_b() << '\n'; }
```
- Output (GCC 11, x86-64; one possible result of an ill-formed program):
```
-O0, a.cpp before b.cpp: 11
-O0, b.cpp before a.cpp: 22
-O2, either order:       12
```
- `nm -C a.o b.o`: both contain `W version()`: weak symbols, one survives, chosen by link order.
- No diagnostic from the compiler, the linker, or `-flto -Wodr`.

#### Example 4: Static data members, old and new
- Pre-C++17 declaration plus definition next to the C++17/20 forms; all in one TU for brevity, but every in-class line below is header-safe.
```cpp
#include <iostream>
#include <string>

struct Config {
    static int legacy_count;                        // declaration only (pre-C++17 style)
    inline static int created = 0;                  // C++17: definition in the class
    static constexpr int max_items = 64;            // C++17: constexpr static => implicitly inline
    inline static const std::string name = "cfg";   // any type, dynamic init allowed
    inline static constinit int hits = 0;           // C++20: must be constant-initialized

    Config() { ++created; ++legacy_count; }
};

int Config::legacy_count = 0;                       // the one out-of-class definition

const int& pick(const int& a, const int& b) { return a < b ? a : b; }

int main() {
    Config a, b;
    ++Config::hits;
    const int& m = pick(100, Config::max_items);   // odr-use: binds a reference
    std::cout << Config::created << ' ' << Config::legacy_count << ' '
              << m << ' ' << Config::name << ' ' << Config::hits << '\n';
}
```
- Output: `2 2 64 cfg 1`.
- `nm -C`: `B Config::legacy_count` (ordinary global) vs `u Config::created`, `u Config::max_items`, `u Config::name`, `u Config::hits` (inline variables), plus `u guard variable for Config::name`: the dynamic initializer runs once even though every TU that includes the class carries it.
- Remove `inline` from `hits` and it stops compiling (Edge Case 8).

#### Example 5: `extern "C"`: same code, different symbol names
- The C-linkage function keeps its plain name; the C++ one is mangled with its parameter types.
- Build: `g++ -std=c++20 lib.cpp main.cpp`.
```cpp
// ---- lib.cpp ----
extern "C" int add_c(int a, int b) { return a + b; }    // C linkage: name "add_c"
int add_cpp(int a, int b) { return a + b; }             // C++ linkage: mangled

// ---- main.cpp ----
#include <iostream>
extern "C" int add_c(int, int);
int add_cpp(int, int);
int main() { std::cout << add_c(1, 2) + add_cpp(3, 4) << '\n'; }
```
- Output: `10`.
- `nm lib.o`: `T add_c` and `T _Z7add_cppii` (`_Z` prefix, length-prefixed name, `ii` = two `int` parameters).
- Mangling is how C++ supports overloading at link time; `extern "C"` gives that up so C code, `dlsym`, and other languages can find the function by its plain name.

#### Example 6: One explicit instantiation instead of one per TU
- `extern template` stops implicit instantiation in includers; one `.cpp` provides the code.
- Build: `g++ -std=c++20 stats.cpp main.cpp`.
```cpp
// ---- stats.h ----
#pragma once
#include <vector>
template <class T>
T total(const std::vector<T>& v) {
    T sum{};
    for (const T& x : v) sum += x;
    return sum;
}
extern template double total<double>(const std::vector<double>&);   // do not instantiate here

// ---- stats.cpp ----
#include "stats.h"
template double total<double>(const std::vector<double>&);          // the one instantiation

// ---- main.cpp ----
#include <iostream>
#include "stats.h"
int main() {
    std::cout << total(std::vector<double>{1.5, 2.5}) << ' '
              << total(std::vector<int>{1, 2, 3}) << '\n';
}
```
- Output: `4 6`.
- `nm -C` at -O0: `stats.o` has `W double total<double>(...)`; `main.o` has `U double total<double>(...)` (referenced, not generated) and `W int total<int>(...)` (implicitly instantiated, since `int` was not declared `extern`).
- Used in large code bases to cut compile time for heavy templates with a few common arguments.

#### Example 7: Tools that do catch ODR violations
- Two diagnostics that exist, and what they cover. Commands and output only (GCC 11).
```cpp
// ---- parser.cpp ----
#include <string>
struct Token {                         // helper type local to this file... or so we think
    std::string text;
    Token() : text("parser") {}
};
std::string parser_name() { Token t; return t.text; }

// ---- lexer.cpp ----
struct Token {                         // same name, different definition
    int kind;
    Token() : kind(7) {}
};
int lexer_kind() { Token t; return t.kind; }

// ---- main.cpp ----
#include <iostream>
#include <string>
std::string parser_name();
int lexer_kind();
int main() {
    std::cout << lexer_kind() << '\n';
    std::cout << parser_name() << '\n';
}
```
- `g++ -std=c++20 -O2 -flto parser.cpp lexer.cpp main.cpp`:
```
parser.cpp:2:8: warning: type 'struct Token' violates the C++ One Definition Rule [-Wodr]
lexer.cpp:1:8: note: a different type is defined in another translation unit
parser.cpp:3:17: note: the first difference of corresponding definitions is field 'text'
```
- Without LTO at -O0 the program crashed (Edge Case 2); at -O2 it printed `7` and `parser`.
- ASan's ODR checker targets globals across shared libraries: `int table[4]` in `liba.so` and `int table[8]` in `libb.so`, both built with `-fsanitize=address`, gave "ERROR: AddressSanitizer: odr-violation ... [1] size=16 'table' liba.cpp ... [2] size=32 'table' libb.cpp" at startup.
- Fix for the `Token` case: wrap each definition in `namespace { ... }`; the fixed program printed `7` and `parser` cleanly under ASan and UBSan.

### QUICK_REFERENCE: Cheat Sheet

#### Linkage by declaration (namespace scope)
| Declaration | Linkage | One object per |
|---|---|---|
| `int x = 0;` | External | Program (define in one TU only) |
| `extern int x;` | External | (declaration) |
| `static int x = 0;` | Internal | TU |
| `namespace { int x = 0; }` | Internal | TU |
| `const int x = 0;` / `constexpr int x = 0;` | Internal | TU |
| `extern const int x = 0;` | External | Program |
| `inline int x = 0;` / `inline constexpr int x = 0;` | External | Program (define in every TU that uses it) |
| `void f() {}` | External | Program (one definition) |
| `inline void f() {}` | External | Program (identical definition per TU) |
| `static void f() {}` | Internal | TU |

#### Linker messages decoded
| Message | Usual cause |
|---|---|
| `undefined reference to 'X'` | Declared but never defined; definition has internal linkage; missing object file or library; C vs C++ mangling mismatch |
| `multiple definition of 'X'` | Non-inline function or variable defined in a header included by several TUs |
| `undefined reference to 'Config::max_items'` (C++14) | Odr-used `static const` member without out-of-class definition |
| Links fine, wrong behaviour | Inline function or class defined differently in two TUs (IFNDR) |

#### Static members by standard
| Form | Standard | Out-of-class definition? |
|---|---|---|
| `static int n;` | C++98 | Required, exactly one |
| `static const int n = 5;` | C++98 | Required only if odr-used |
| `static constexpr int n = 5;` | C++11 / C++17 | C++11/14: if odr-used; C++17: never (implicitly inline) |
| `inline static int n = 0;` | C++17 | Never |
| `inline static constinit int n = 0;` | C++20 | Never |
| `constinit static int n = 0;` (in class) | n/a | Ill-formed |

#### `nm` letters (GNU)
| Letter | Meaning |
|---|---|
| `T` / `t` | Function, external / internal |
| `D` `B` / `d` `b` | Initialized / zero data, external / internal |
| `R` / `r` | Read-only data, external / internal |
| `W` | Weak (inline functions, template instantiations) |
| `u` | Unique global (inline variables, static locals of inline functions) |
| `U` | Undefined here (needs a definition elsewhere) |

#### Interview one-liners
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
