## TOPIC: Undefined Behaviour and Debugging Tools

### THEORY_SECTION: Core Concepts

#### 1. Mental model
- The C++ standard describes an **abstract machine**. A program is a contract: you promise not to execute certain operations; the compiler promises to reproduce the abstract machine's observable behaviour.
- **Undefined behaviour (UB)** is an operation the standard places **no requirements** on. Not "it crashes", not "it returns garbage": anything is allowed, including appearing to work.
- The optimizer does not "detect UB and do something evil". It **assumes UB never happens** and draws conclusions from that assumption:
  - "This pointer was dereferenced, so it is not null."
  - "This `int` addition cannot overflow, so `x + 1 > x` is always true."
  - "This loop index stays in bounds, so the loop must exit through the `return`."
- The standard is explicit that UB poisons the whole execution, not just the line ([intro.abstract]): no requirements apply "not even with regard to operations preceding the first undefined operation". This is the "time travel" effect: code before the UB can behave differently.
- Practical consequences:
  - Testing cannot prove UB-free code: the same source can pass at `-O0` and fail at `-O2`, or change behaviour on the next compiler upgrade.
  - The defence is layered: write code that cannot express the UB, turn on warnings, run sanitizers in CI, and keep debug builds and core dumps ready for what slips through.

#### 2. Five kinds of "the standard does not say exactly"
| Kind | Meaning | Example |
|---|---|---|
| Undefined behaviour | No requirements at all | Signed overflow, out-of-bounds access, null dereference, data race |
| Unspecified behaviour | One of several valid outcomes; need not be documented | Order in which function arguments are evaluated (`f(a(), b())`) |
| Implementation-defined | Unspecified, but the implementation **must document** its choice | `sizeof(int)`, whether `char` is signed, `sizeof(void*)` |
| Ill-formed, no diagnostic required (NDR) | The program is invalid but the compiler need not tell you | ODR violations across translation units (see topic 09) |
| Erroneous behaviour (C++26) | Well-defined but wrong; implementations are encouraged to diagnose | Reading an uninitialized automatic variable (C++26 only) |

- Unspecified behaviour is **safe to execute**: the program is valid, you just cannot rely on which outcome you get. Code that depends on it is a portability bug, not UB.
- Implementation-defined behaviour is **safe and stable** for one platform: check the ABI or compiler documentation.
- Some old UB became defined: C++20 mandates two's complement, so left-shifting a negative value (UB before) and right-shifting one (implementation-defined before) are now defined. Shifting by the type width or more is **still** UB.
- C++26 erroneous behaviour (P2795): an uninitialized local now holds an implementation-chosen value instead of being UB; opt back into the old "indeterminate" meaning with `[[indeterminate]]`. Until then, GCC 12+ and Clang offer `-ftrivial-auto-var-init=zero|pattern` as a hardening flag (GCC 13 `pattern` filled an `int` with `0xFEFEFEFE`).

#### 3. How the optimizer turns UB into surprises
| Assumption the compiler makes | Typical transformation | What you observe |
|---|---|---|
| A dereferenced pointer is not null | `int v = p->x; if (!p) return -1;` loses the `if` | Null check "deleted" (GCC `-fdelete-null-pointer-checks`, on by default) |
| Signed arithmetic never overflows | `x + 1 > x` becomes `true`; loop counters are widened and trip counts computed | Loops that should stop run forever, or vice versa |
| Array indices stay in bounds | A loop over `int t[4]` with `i <= 4` "must" exit through its `return` | Search function returns `true` for every input (Example 1) |
| Every loop without side effects terminates | A loop with no I/O, volatile or atomic access, and no exit except `return true` is replaced by `return true` | "Proves" there is a counterexample to Fermat's last theorem (Edge Case 6) |
| Control never falls off a non-void function | The missing path is treated as unreachable | Execution runs into whatever code follows (Edge Case 3) |
| No data race exists | A plain `bool` flag read in a loop is loaded once | Thread never sees the flag change (see Concurrency, topic 02) |

- These transformations are legal because a valid program cannot observe the difference. They only "break" programs that already had UB.
- None of them is guaranteed: results depend on compiler, version and flags. Treat every UB output in this topic as **one possible result** (GCC 11 / Clang 14, x86-64 Linux unless stated).

#### 4. An everyday UB catalogue
| Category | Example | Best detector |
|---|---|---|
| Out-of-bounds access | `int a[4]; a[4] = 1;`, `v[v.size()]` | ASan, UBSan `bounds`, `_GLIBCXX_ASSERTIONS` |
| Use after free / dangling | Raw pointer to an object owned by a destroyed `unique_ptr` | ASan |
| Lifetime of locals and temporaries | Returning a reference to a local, dangling `string_view` | ASan (`stack-use-after-return`), `-Wdangling-*` (see Memory and Ownership, topic 01) |
| Uninitialized read | `int y; if (c) y = 1; return y;` | MSan (Clang), Valgrind, Clang `-Wsometimes-uninitialized` |
| Signed integer overflow | `INT_MAX + 1` | UBSan `signed-integer-overflow` |
| Bad shifts | `1u << 32`, `x << -1` | UBSan `shift` |
| Null dereference | `p->x` with `p == nullptr` | Crash (usually), UBSan `null` |
| Misaligned access | `*reinterpret_cast<int*>(buf + 1)` | UBSan `alignment` |
| Strict-aliasing violation | Reading a `float` through an `int*` | Hard to detect; use `std::bit_cast` or `memcpy` (see topic 07) |
| Missing return in non-void function | Falling off the end of `int f()` | `-Wreturn-type` (on by default), UBSan `return` |
| Modifying a string literal | `const_cast<char*>("abc")[0] = 'x'` | Usually a crash (literal is in read-only memory); the optimizer may also drop the write (Clang 14 `-O2` did) |
| Unsequenced modification | `i++ + i++` | `-Wsequence-point` (GCC), `-Wunsequenced` (Clang) |
| Data race | Two threads write a plain `int` | TSan (see Concurrency, topic 02) |
| ODR violation | Two different `inline` definitions | ASan `detect_odr_violation`, LTO warnings (see topic 09) |
| Calling a pure virtual / deleting through a non-virtual base | `delete base_ptr;` without virtual dtor | Sometimes ASan (`new-delete-type-mismatch`); see topic 05 |
| Reaching `std::unreachable()` | Switch over an out-of-range enum value | UBSan (`execution reached an unreachable program point`) |

#### 5. Order of evaluation: what C++17 fixed and what it did not
- Before C++17, most operands were **unsequenced**; modifying the same scalar twice (or modifying and reading it) without sequencing was UB.
- C++17 (P0145) added sequencing rules for specific operators:
  - `a = b`, `a += b` and other assignments: the **right** operand is fully evaluated (including side effects) before the left.
  - `a << b` and `a >> b` (so `std::cout << x << y` chains): left to right.
  - `a.b`, `a->b`, `a->*b`, `a[b]`: `a` before `b`.
  - In a function call, the function expression is evaluated before the arguments.
  - Each function argument is **indeterminately sequenced** with the others: evaluations cannot interleave, but the order is unspecified.
- What this means for classic puzzles:

| Expression | C++14 | C++17 and later |
|---|---|---|
| `i = i++ + 1;` | UB | Defined: `i` becomes old `i + 1` |
| `std::cout << i++ << ' ' << i++;` | UB | Defined: prints `0 1` for `i = 0` |
| `v[k] = k++;` | UB | Defined: `k++` first, so `v[old k + 1] = old k` |
| `m[key] = m.size();` | Unspecified | `size()` evaluated first |
| `f(next(), next())` | Unspecified order | Still unspecified (GCC 11 prints `2 1`, Clang 14 `1 2`) |
| `i++ + i++` | UB | **Still UB**: `+` operands remain unsequenced |
- GCC 11 still emits `-Wsequence-point` "operation on 'i' may be undefined" for the now-defined C++17 cases. The warning is conservative; the rewrite is still the right fix, because readers cannot see the rule.

#### 6. Sanitizers: compile-time instrumentation, run-time detection
| Sanitizer | Flag | Catches | Typical cost | Compilers |
|---|---|---|---|---|
| AddressSanitizer (ASan) | `-fsanitize=address` | Heap/stack/global buffer overflow, use after free, double free, use after scope, (optional) use after return | ~2x CPU, ~2 to 3x memory | GCC, Clang, MSVC |
| LeakSanitizer (LSan) | Enabled with ASan on Linux; `-fsanitize=leak` standalone | Memory leaks at exit | Small | GCC, Clang |
| UndefinedBehaviorSanitizer (UBSan) | `-fsanitize=undefined` | Signed overflow, shifts, bounds of real arrays, misalignment, null, bad `bool`/enum loads, missing return, unreachable, division by zero | Small to moderate | GCC, Clang |
| MemorySanitizer (MSan) | `-fsanitize=memory` | Branching on or passing uninitialized values | ~3x | **Clang only**, needs everything (including the C++ library) instrumented for no false positives |
| ThreadSanitizer (TSan) | `-fsanitize=thread` | Data races, some lock-order problems | 5 to 15x CPU, 5 to 10x memory | GCC, Clang (see Concurrency, topic 02) |

- How ASan works (enough for an interview):
  - **Shadow memory**: every 8 bytes of application memory have one shadow byte saying how many are addressable; each load/store is preceded by a shadow check.
  - **Redzones**: poisoned bytes around heap blocks, stack arrays and globals; touching one is reported.
  - **Quarantine**: freed memory is not reused immediately, so a use after free hits poisoned memory.
- Combinations: `address,undefined` is the standard CI pair. ASan, TSan and MSan are mutually exclusive (GCC: "'-fsanitize=thread' is incompatible with '-fsanitize=address'"; Clang: "'-fsanitize=address' not allowed with '-fsanitize=memory'"). Run them as separate CI jobs.
- Useful knobs:
  - `-g -fno-omit-frame-pointer`: readable, fast stack traces.
  - `-fno-sanitize-recover=all`: UBSan stops at the first error with exit code 1 (default is report and continue).
  - `-fsanitize-trap=undefined` (Clang, newer GCC; GCC 11 spells it `-fsanitize-undefined-trap-on-error`): trap instruction instead of a runtime library; small enough for hardened production builds.
  - `ASAN_OPTIONS=detect_stack_use_after_return=1`, `detect_leaks=0`, `halt_on_error=0`; `UBSAN_OPTIONS=print_stacktrace=1`.
- Sanitizers only see **executed** paths with **instrumented** code. They are a test multiplier, not a proof.
- Never benchmark a sanitizer build: timing, memory layout and inlining all change.

#### 7. Valgrind, library debug modes and fortification
- **Valgrind Memcheck** runs the unmodified binary on a synthetic CPU:
  - No recompile, works on third-party binaries; detects heap errors, leaks and uses of uninitialized values (also with GCC builds, where MSan is unavailable).
  - Slow (commonly quoted as 20 to 50x; Valgrind is not installed in this environment, so the Valgrind claims in this topic come from its documentation, not from a run here).
  - It tracks heap blocks, not object layout: it misses overruns of **stack and global arrays** that stay inside other valid memory. ASan catches those through redzones.
  - Other tools in the suite: Helgrind and DRD (races), Callgrind (profiling), Massif (heap profile).
- **libstdc++ modes** (GCC's standard library):
  - `-D_GLIBCXX_ASSERTIONS`: cheap precondition checks (`vector::operator[]` bounds, `front()` on empty, `optional` access); ABI compatible. Many distributions build packages with it.
  - `-D_GLIBCXX_DEBUG`: full debug containers with checked iterators (invalidation, mismatched ranges). Changes the ABI: every translation unit must agree.
  - libc++ has "hardening modes" with the same idea (`_LIBCPP_HARDENING_MODE`).
- **`_FORTIFY_SOURCE`**: with optimization, replaces `memcpy`, `strcpy`, `sprintf` and friends by checked versions when the destination size is known at compile time. Ubuntu's GCC enables `_FORTIFY_SOURCE=2` by default at `-O1` and above; a detected overflow aborts with "*** buffer overflow detected ***".
- **`assert`** is a debug-only check: `-DNDEBUG` (typical release flag) removes the whole expression, including any side effects inside it.

#### 8. Warnings and static analysis
- `-Wall -Wextra` is the baseline but **not** "all warnings". Add deliberately:
  - `-Wshadow`: a local hides a member or outer variable.
  - `-Wconversion -Wsign-conversion`: silent narrowing and signed/unsigned mixing.
  - `-Wnull-dereference`, `-Wduplicated-cond`, `-Wlogical-op` (GCC), `-Wold-style-cast`, `-Woverloaded-virtual`.
  - `-Werror` in CI (often with `-Wno-error=` for noisy ones) so warnings cannot accumulate.
- Some warnings depend on optimization: GCC's `-Wmaybe-uninitialized`, `-Wnull-dereference` and `-Warray-bounds` run inside optimizer passes and are mostly silent at `-O0`. Build CI at `-O2` too.
- Warnings are heuristics, not a safety net: for `int y; if (x > 0) y = 1; return y;` GCC 11 printed **no warning** at `-O0`, `-O1` or `-O2` (the optimizer simply assumed `y == 1`), while Clang 14 warned "variable 'y' is used uninitialized whenever 'if' condition is false".
- Static analyzers look at all paths, including unexecuted ones:
  - `clang-tidy` (`bugprone-*`, `cppcoreguidelines-*`, `performance-*`, `modernize-*`) with `compile_commands.json`.
  - Clang Static Analyzer (`scan-build`), cppcheck, GCC `-fanalyzer` (GCC 10+, strongest for C; C++ support is still limited).
- `constexpr` evaluation is also a UB detector: UB on a compile-time path is a compile error (see STL and Templates, topic 12).

#### 9. gdb and core dumps: the essentials
- Build for debugging: `-g` adds DWARF debug info; `-O0` or `-Og` keeps variables and frames recognizable. `-O2 -g` works but shows inlined frames and `<optimized out>` locals.
- Core commands:

| Task | Command |
|---|---|
| Run under gdb | `gdb --args ./app arg1` then `run` |
| Backtrace (current thread / all threads) | `bt`, `bt full`, `thread apply all bt` |
| Select and inspect a frame | `frame 2`, `up`, `down`, `info locals`, `info args`, `p expr`, `p *ptr`, `ptype x` |
| Breakpoints | `break file.cpp:42`, `break Class::method`, `break f if n == 0`, `tbreak`, `info breakpoints` |
| Stepping | `next`, `step`, `finish`, `until`, `continue` |
| Watchpoints (who changed it?) | `watch var`, `rwatch`, `awatch`, `watch -l expr` |
| Memory | `x/16xb ptr`, `x/4dw arr` |
| Attach to a running (hung) process | `gdb -p <pid>` then `thread apply all bt` |
| Catch exceptions where thrown | `catch throw` |
| Batch mode for scripts and CI | `gdb -batch -ex run -ex bt ./app` |

- Core dumps (post-mortem):
  - Enable: `ulimit -c unlimited` (often 0 by default) in the shell that starts the process, or `LimitCORE=infinity` in a systemd unit.
  - Where it goes is decided by `/proc/sys/kernel/core_pattern`. On Ubuntu it is a pipe to `apport`, so **no `core` file appears** in the working directory; use `coredumpctl gdb` on systemd-coredump systems or set an explicit pattern (needs root).
  - Snapshot a live process without killing it: `gcore <pid>` or `generate-core-file` inside gdb.
  - Open: `gdb ./app core` with the **exact same binary** (matching build ID). Ship stripped binaries but keep the debug info (`objcopy --only-keep-debug`, debuginfod).
- `rr record ./app` then `rr replay`: record and replay with reverse execution (`reverse-continue` to a watchpoint); excellent for intermittent bugs (Linux, x86-64).

#### 10. Build configurations that matter in interviews
| Build | Flags | Purpose |
|---|---|---|
| Debug | `-O0 -g` (or `-Og -g`) | Step through code; every local visible |
| Release with debug info | `-O2 -g -DNDEBUG` | What runs in production; symbols for core dumps and profilers |
| Release | `-O2` or `-O3`, `-DNDEBUG` | Shipping; `-O3` is not always faster (code size, I-cache) |
| Sanitizer CI | `-O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined` | Catch memory and UB bugs in tests |
| TSan CI | `-O1 -g -fsanitize=thread` | Data races (separate job) |
| Hardened | `-D_GLIBCXX_ASSERTIONS -D_FORTIFY_SOURCE=2`, stack protector, UBSan trap mode | Turn some UB into a clean abort in production |

- `-g` does not slow the program down: it only adds sections to the binary (it can change compile time and binary size).
- Optimization level is not a debug switch: GCC 12+ vectorizes some loops already at `-O2` (verified: GCC 13 vectorized a fixed-size float loop at `-O2`, GCC 11 did not).
- `-fno-omit-frame-pointer` makes stack walking cheap and reliable for profilers and sanitizers at a small cost (one register).

#### 11. Misconceptions to unlearn
- ❌ "UB means the program crashes." ✅ It usually means it silently does something else, often only at `-O2`.
- ❌ "It works in my tests, so there is no UB." ✅ UB can change with flags, compiler versions and unrelated code changes.
- ❌ "The UB only affects the line where it happens." ✅ The standard places no requirements on the whole execution, including earlier operations.
- ❌ "Unsigned overflow is UB too." ✅ Unsigned arithmetic wraps modulo 2^N; only signed overflow is UB.
- ❌ "C++17 fixed evaluation order." ✅ It fixed it for assignments, shifts, member access and subscripts; `i++ + i++` is still UB and argument order is still unspecified.
- ❌ "ASan finds every memory bug." ✅ It misses overflows inside one object (struct member arrays), uninitialized reads, and anything on paths the tests do not run.
- ❌ "Valgrind is strictly better because it needs no recompile." ✅ It is much slower and misses stack/global array overruns that ASan catches.
- ❌ "`stack-buffer-overflow` means my recursion blew the stack." ✅ That report is an overrun of a stack **array**. Stack exhaustion is a separate report, `AddressSanitizer: stack-overflow` (verified with unbounded recursion on GCC 11); without ASan it is just a SIGSEGV.
- ❌ "Compile with `-Wall` and the compiler warns about uninitialized variables." ✅ GCC can be completely silent; Clang warnings, MSan or Valgrind are needed.
- ❌ "`ulimit -c unlimited` gives me a `core` file." ✅ Only if `core_pattern` writes a file; on Ubuntu it pipes to apport.
- ❌ "`-g` makes the program slower." ✅ It only adds debug sections; `-O0` is what makes debug builds slow.

### EDGE_CASES: Traps and Misconceptions

#### Edge Case 1: The null check that disappears
- Dereferencing first and checking second tells the compiler the pointer is non-null.
```cpp
struct Widget { int id; };

int get_id(Widget* w) {
    int id = w->id;          // dereference first
    if (w == nullptr)        // check afterwards
        return -1;
    return id;
}
```
- GCC 11 `-O0` keeps the comparison; at `-O2` the whole function is `movl (%rdi), %eax; ret`: the check is gone.
- Clang 14 `-O2` kept the `testq`/`je` check for the same function: deleting it is allowed, not required.
- In user space a null dereference usually still crashes; in kernels or embedded systems where address 0 is mapped, the "safety" check silently vanished (a real Linux kernel CVE pattern).
- Fix: check before the first use. GCC's `-fno-delete-null-pointer-checks` exists for such environments.

#### Edge Case 2: Signed overflow changes what loops do
- `for (int i = 1; i > 0; i *= 2) ++count;` intends "stop when `i` wraps negative".
- GCC 11 `-O0`: prints `31`. GCC 11 `-O2`: never terminates (the compiler proves a positive `int` doubled stays positive, so `i > 0` is always true).
- `return x + 1 > x;` is folded to `return true;` by GCC even at `-O0`, so `-fsanitize=undefined` never sees an overflow there: UBSan can only check operations that survive to code generation.
- Fixes: use unsigned arithmetic (wraps by definition), check before the operation (`a > INT_MAX - b`), use `__builtin_add_overflow`, or C++26 `std::add_sat` (saturating, verified with GCC 14).

#### Edge Case 3: Falling off the end of a non-void function
```cpp
int sign(int x) {
    if (x > 0) return 1;
    if (x < 0) return -1;
}   // x == 0: no return statement executed
```
- Compiles with only a warning ("control reaches end of non-void function", `-Wreturn-type`, enabled by default in GCC for C++).
- GCC 11 `-O0`: `sign(0)` returns whatever is in `eax` (a garbage number). GCC 11 and Clang 14 `-O2`: the program printed `sign(0)=` and then crashed with SIGSEGV: the missing path was treated as unreachable and execution ran into unrelated code. Clang 14 at `-O0` plants a `ud2` trap there instead (SIGILL).
- UBSan: "execution reached the end of a value-returning function without returning a value".
- `main` is the only exception: falling off the end of `main` returns 0.
- Treat `-Wreturn-type` as an error (`-Werror=return-type`).

#### Edge Case 4: Shifts by the width or more
- `1u << 32` on a 32-bit `unsigned` is UB at any standard version. x86 masks the shift count to 5 bits, so the hardware computes `1u << 0 == 1`.
- A helper `return (1u << bits) - 1;` meant to give "all ones" for `bits == 32` returned `0` on GCC 11 (x86-64), at both `-O0` and `-O2`. UBSan: "shift exponent 32 is too large for 32-bit type 'unsigned int'".
- Signed shifts:
  - C++14/17: `-1 << 1` is UB (UBSan "left shift of negative value -1"); `1 << 31` is allowed if the result fits in the unsigned type (CWG 1457).
  - C++20: left and right shifts of signed values are defined (two's complement); UBSan stays silent with `-std=c++20`. The shift count rule is unchanged.
- Fix: guard the count (`bits >= 32 ? ~0u : (1u << bits) - 1`) or use a 64-bit intermediate.

#### Edge Case 5: Uninitialized reads that no tool reports
- `int y; if (x > 0) y = 1; return y;` with `x <= 0` reads an indeterminate value (UB before C++26, erroneous behaviour in C++26).
- GCC 11 with `-Wall -Wextra`: no warning at `-O0`, `-O1` or `-O2`. At `-O2` the optimizer simply picked `y = 1` because any value is allowed.
- ASan and UBSan do not track initialization. MSan (Clang only) reports `use-of-uninitialized-value` when the value is **branched on** or passed to a system call; just copying it around is not reported.
- MSan at `-O1` reported nothing for the same code: the optimizer had already folded the read away.
- Defences: initialize at declaration, Clang `-Wsometimes-uninitialized`, MSan or Valgrind, `-ftrivial-auto-var-init=pattern` (GCC 12+, Clang) as hardening.

#### Edge Case 6: A loop with no side effects may be assumed to terminate
- C++ "forward progress" rule: a thread must eventually terminate, do I/O, access a volatile, or perform an atomic or synchronization operation. A loop that does none of these may be assumed to terminate.
- A search for a counterexample to Fermat's last theorem (`a*a*a == b*b*b + c*c*c`, wrapping the search space forever) whose only exit is `return true`:
  - GCC 11 and Clang 14 at `-O0`: runs forever.
  - At `-O2`: both printed `disproved`; the loop was replaced by `return true`.
- C++26 (P2809) exempts **trivial** infinite loops (`while (true) {}` with a constant condition and an empty body), which embedded code uses deliberately. Non-trivial side-effect-free loops like this one are still UB.

#### Edge Case 7: Sanitizers only see what they instrument
- ASan places redzones **between** objects, not between members of one object.
```cpp
struct Record { char name[8]; int id; };
std::strcpy(r.name, "sensor-12");   // 10 bytes into an 8-byte member
```
- With `-fsanitize=address,undefined` at `-O0` the program ran cleanly and printed a corrupted `id` (`id=50`: the bytes `'2'` and `'\0'` landed on `id`).
- At `-O2` Ubuntu's default `_FORTIFY_SOURCE=2` caught it: "*** buffer overflow detected ***: terminated", because `strcpy` became `__strcpy_chk` with the member size known.
- UBSan's `bounds` check does catch `r.name[i]` with a constant-size array type ("index 8 out of bounds for type 'char [8]'"), but not overruns inside `strcpy` or `memcpy`.
- Lesson: combine tools; no single one covers everything.

#### Edge Case 8: assert with side effects disappears in release
- `assert(load_config());` calls `load_config()` in debug builds only. With `-DNDEBUG` the macro expands to nothing, so the configuration is never loaded.
- Verified: debug build printed `loaded=42`, `-O2 -DNDEBUG` printed `loaded=0`.
- Rule: assertions test conditions; they never perform work. Write `bool ok = load_config(); assert(ok);` (and mark `ok` `[[maybe_unused]]`).

#### Edge Case 9: "I enabled core dumps but no core file appears"
- `ulimit -c` was `0` by default on the test box, and `/proc/sys/kernel/core_pattern` was `|/usr/share/apport/apport ...`: the kernel pipes the dump to apport, which may discard it for non-packaged binaries.
- Checks in order: `ulimit -c`, `cat /proc/sys/kernel/core_pattern`, `coredumpctl list` (systemd-coredump), apport's crash directory, permissions of the target directory, setuid binaries (`fs.suid_dumpable`).
- Without root you can still get one: run under gdb and use `generate-core-file`, or `gcore <pid>` for a live process.

### CODE_EXAMPLES: Practical Demonstrations

#### Example 1: An out-of-bounds loop that "finds" everything
- A classic: the off-by-one reads `table[4]`. The optimizer assumes in-bounds access, concludes the loop must leave through `return true`, and deletes the `return false` path.
```cpp
#include <iostream>

int table[4] = {1, 2, 3, 4};

bool contains(int v) {
    for (int i = 0; i <= 4; ++i)        // bug: <= reads table[4]
        if (table[i] == v) return true;
    return false;
}

int main() {
    std::cout << std::boolalpha << contains(3) << ' ' << contains(42) << '\n';
}
```
- Output (one possible result, GCC 11 x86-64):
```
-O0: true false
-O2: true true
```
- Clang 14 `-O2` printed `true false` on the same code: different compilers exploit different assumptions.
- `-fsanitize=address,undefined` reports both "index 4 out of bounds for type 'int [4]'" (UBSan) and "global-buffer-overflow" (ASan).

#### Example 2: UBSan's everyday catalogue in one run
- Each marked line is UB; `argc` keeps values unknown at compile time so nothing is folded away.
```cpp
#include <climits>
#include <iostream>

int main(int argc, char**) {
    int big = INT_MAX - 1 + argc;          // INT_MAX at run time
    int sum = big + argc;                  // 1: signed overflow
    int arr[4] = {};
    int idx = 3 + argc;
    arr[idx % 8] = 1;                      // 2: index 4 out of bounds
    unsigned sh = 31 + argc;
    unsigned m = 1u << sh;                 // 3: shift exponent 32
    alignas(int) char buf[8] = {};
    int* p = reinterpret_cast<int*>(buf + argc);
    *p = 5;                                // 4: misaligned store
    std::cout << sum << ' ' << m << ' ' << arr[0] << '\n';
}
```
- Build: `g++ -std=c++20 -g -fsanitize=undefined ubsan.cpp`. Output (GCC 11, addresses shortened; the out-of-bounds store also gets a second "insufficient space" note):
```
ubsan.cpp:6:9: runtime error: signed integer overflow: 2147483647 + 1 cannot be represented in type 'int'
ubsan.cpp:9:16: runtime error: index 4 out of bounds for type 'int [4]'
ubsan.cpp:11:21: runtime error: shift exponent 32 is too large for 32-bit type 'unsigned int'
ubsan.cpp:14:8: runtime error: store to misaligned address 0x... for type 'int', which requires 4 byte alignment
-2147483648 1 0
```
- By default UBSan reports and **continues**. `-fno-sanitize-recover=all` stops at the first report with exit code 1, which is what CI wants.
- Trap mode (`-fsanitize-undefined-trap-on-error` on GCC 11, `-fsanitize-trap=undefined` on GCC 14 and Clang) emits `ud2` instead: the process dies with SIGILL, no runtime library needed.

#### Example 3: Reading an ASan report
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

#### Example 4: Order of evaluation after C++17
- Every line here is defined in C++17; most were UB in C++14.
```cpp
#include <iostream>
#include <map>
#include <vector>

int counter = 0;
int next_id() { return ++counter; }
void show(int a, int b) { std::cout << a << ' ' << b << '\n'; }

int main() {
    int i = 0;
    i = i++ + 1;                         // right operand first, then assignment
    std::cout << i << '\n';

    int j = 0;
    std::cout << j++ << ' ' << j++ << '\n';   // << is left to right

    std::vector<int> v{7, 7, 7};
    int k = 0;
    v[k] = k++;                          // k++ first: v[1] = 0
    std::cout << v[0] << v[1] << v[2] << ' ' << k << '\n';

    std::map<int, int> m;
    m[0] = m.size();                     // size() first: 0
    std::cout << m[0] << '\n';

    show(next_id(), next_id());          // unspecified order, not UB
}
```
- Output with `-std=c++17` (GCC 11):
```
1
0 1
707 1
0
2 1
```
- Clang 14 prints `1 2` for the last line: argument order is unspecified, so both are correct.
- GCC still warns "operation on 'i' may be undefined [-Wsequence-point]" on the defined lines. `int r = i++ + i++;` remains UB in every standard.

#### Example 5: Debug-mode containers turn silent UB into an abort
- Off-by-one over a `std::vector` with `operator[]`, which is unchecked by default.
```cpp
#include <iostream>
#include <vector>

int main() {
    std::vector<int> v(3, 1);
    int sum = 0;
    for (std::size_t i = 0; i <= v.size(); ++i) sum += v[i];   // off by one
    std::cout << "sum=" << sum << '\n';
}
```
- Results (GCC 11 / libstdc++ 11):

| Build | Result |
|---|---|
| `g++ -O0` | `sum=3` (read one element past the end: one possible result) |
| `-D_GLIBCXX_ASSERTIONS` | Abort: "stl_vector.h:1045: ... operator[] ...: Assertion '__n < this->size()' failed." |
| `-D_GLIBCXX_DEBUG` | Abort: "Error: attempt to subscript container with out-of-bounds index 3, but container only holds 3 elements." |
| `-fsanitize=address` | `heap-buffer-overflow ... glibcxx.cpp:7 in main` |

- Abort messages above were seen in a terminal. libstdc++ 11 prints the `_GLIBCXX_ASSERTIONS` message to stdout, so when stdout is a pipe or file it is lost at the abort; check the exit code (134, SIGABRT) or run under gdb.
- `_GLIBCXX_ASSERTIONS` is cheap and ABI compatible, so it is reasonable even in release builds of most applications. `_GLIBCXX_DEBUG` changes container layout: never mix it with libraries built without it.

#### Example 6: gdb on a crash, and why -O2 hides the evidence
- A map lookup with `operator[]` inserts a null pointer for unknown keys.
```cpp
#include <iostream>
#include <map>
#include <string>

struct Sensor { std::string name; int reading = 0; };

std::map<std::string, Sensor*> registry;

int read_sensor(const std::string& key) {
    Sensor* s = registry[key];          // missing key inserts nullptr
    return s->reading;                  // crash here for unknown keys
}

int main() {
    Sensor temp{"temp", 21};
    registry["temp"] = &temp;
    std::cout << read_sensor("temp") << '\n';
    std::cout << read_sensor("humidity") << '\n';
}
```
- Session: `g++ -g -O0 crash.cpp -o crash && gdb -batch -ex run -ex bt -ex "p s" -ex "p key" ./crash`
```
Program received signal SIGSEGV, Segmentation fault.
0x... in read_sensor (key="humidity") at crash.cpp:11
11	    return s->reading;                  // crash here for unknown keys
#0  0x... in read_sensor (key="humidity") at crash.cpp:11
#1  0x... in main () at crash.cpp:18
$1 = (Sensor *) 0x0
$2 = "humidity"
```
- The same session on a `-O2 -g` build stopped in `main () at crash.cpp:18`, with "No symbol "s" in current context": `read_sensor` was inlined and its locals were gone. With `-Og -g` the full `read_sensor` frame and both values came back.
- Post-mortem without root: `gdb -batch -ex run -ex "generate-core-file crash.core" ./crash`, then `gdb -batch -ex bt ./crash crash.core` printed the same backtrace ("Program terminated with signal SIGSEGV").
- The `21` from the first call did not appear when stdout was a pipe: buffered output is lost when the process crashes. Use `std::cerr` or flush for crash diagnostics.

#### Example 7: A watchpoint finds who corrupts a variable
- `threshold` changes "by itself": a write past `samples` lands on it. ASan does not see it (same object); gdb does.
```cpp
#include <iostream>

struct Config {
    int samples[4];
    int threshold;          // mysteriously changes
};

Config cfg{{0, 0, 0, 0}, 100};

void record(int idx, int value) { cfg.samples[idx] = value; }   // no bounds check

int main() {
    for (int i = 0; i < 5; ++i) record(i, i * 10);   // bug: i == 4
    std::cout << "threshold=" << cfg.threshold << '\n';
}
```
- Program output: `threshold=40`.
- Session: `gdb -batch -ex "break main" -ex run -ex "watch cfg.threshold" -ex continue -ex bt ./watch`
```
Hardware watchpoint 2: cfg.threshold

Old value = 100
New value = 40
record (idx=4, value=40) at watch.cpp:10
#0  record (idx=4, value=40) at watch.cpp:10
#1  0x... in main () at watch.cpp:13
```
- A hardware watchpoint costs nothing until the address is written; x86 has 4 debug registers, so only a few can be active.
- `-fsanitize=address` printed `threshold=40` with no report (intra-object overflow); `-fsanitize=undefined` reported "index 4 out of bounds for type 'int [4]'" because `samples` has a known array type.

### QUICK_REFERENCE: Cheat Sheet

#### Which tool for which bug?
| Symptom | First tool | Then |
|---|---|---|
| Crash (SIGSEGV, abort) in test | Rebuild with `-fsanitize=address,undefined` | gdb on `-Og -g` build |
| Crash in production | Core dump + `gdb ./app core` (`bt`, `thread apply all bt`) | Matching debug symbols |
| Variable changes unexpectedly | gdb `watch` | ASan/UBSan |
| Leak | ASan/LSan at exit | Valgrind `--leak-check=full`, heaptrack |
| Uninitialized value | Clang `-Wall`, MSan | Valgrind Memcheck |
| Wrong only at `-O2` | UBSan, `-fno-strict-aliasing` / `-fwrapv` as a quick experiment | Bisect optimizer flags |
| Data race / flaky multithreaded bug | TSan (separate build) | gdb `thread apply all bt` for hangs |
| Hang | `gdb -p <pid>`, `thread apply all bt` | rr record/replay |
| Slow code | perf (see Systems chapter) | Never a sanitizer build |

#### Sanitizer flags
| Goal | Flags |
|---|---|
| Standard CI | `-O1 -g -fno-omit-frame-pointer -fsanitize=address,undefined -fno-sanitize-recover=all` |
| Races | `-O1 -g -fsanitize=thread` (not with ASan or MSan) |
| Uninitialized reads | Clang `-fsanitize=memory -fsanitize-memory-track-origins` |
| Production hardening | UBSan trap mode, `-D_GLIBCXX_ASSERTIONS`, `-D_FORTIFY_SOURCE=2`, `-fstack-protector-strong` |
| Use after return | `ASAN_OPTIONS=detect_stack_use_after_return=1` |

#### UB classification
| Behaviour | Example | Safe to rely on? |
|---|---|---|
| Undefined | `INT_MAX + 1`, `a[4]` on `int a[4]` | Never |
| Unspecified | `f(a(), b())` order | Program is valid; do not depend on the choice |
| Implementation-defined | `sizeof(long)`, signedness of `char` | Yes, per platform (documented) |
| Ill-formed NDR | ODR violation | Never; often undetected |
| Erroneous (C++26) | Uninitialized local read | Defined value, but still a bug |

#### Interview one-liners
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
