## TOPIC: Undefined Behaviour and Debugging Tools

### INTERVIEW_QA: Interview Questions with Detailed Answers

#### Q1: What is undefined behaviour, and why is it more dangerous than "the program might crash"?
**Difficulty:** #beginner
**Category:** #undefined_behaviour #language
**Concepts:** #abstract_machine #optimizer #time_travel

**Answer:**
UB is an operation on which the standard places no requirements at all, for the whole execution that contains it. The danger is that optimizers assume UB never happens and transform the program based on that assumption, so the effect is usually silent wrong behaviour that appears only at some optimization levels or compiler versions.

**Explanation:**
- The standard's wording: no requirements "not even with regard to operations preceding the first undefined operation". Code before the bug can change too.
- Typical consequences: deleted null checks, loops that never end or end early, functions that return a constant, values that differ between `-O0` and `-O2`.
- "Works on my machine" proves nothing: the next compiler upgrade, a new inlining decision or an unrelated edit can change the outcome.
- ❌ Common wrong answer: "UB means a random value or a crash." Crashes are the lucky case; the common case is a program that keeps running with wrong results.
- ✅ What a strong answer adds: the mechanism (the optimizer reasons from "this cannot happen"), one concrete example (null check after dereference, `x + 1 > x`), and the defence in depth (warnings, sanitizers in CI, hardened library modes).

**Key takeaway:** UB is a broken contract with the optimizer, not a runtime error.

---

#### Q2: Explain the difference between undefined, unspecified and implementation-defined behaviour, with one example each.
**Difficulty:** #beginner
**Category:** #undefined_behaviour #standard
**Concepts:** #unspecified #implementation_defined #ill_formed_ndr

**Answer:**
Undefined: no requirements (signed overflow). Unspecified: one of several valid outcomes, not necessarily documented (order of evaluating function arguments). Implementation-defined: one of several outcomes, and the implementation must document which (`sizeof(int)`, signedness of `char`).

**Explanation:**
- Unspecified and implementation-defined programs are **valid**; only the outcome varies. A program relying on them has a portability bug, not UB.
- Two more categories worth naming:
  - Ill-formed, no diagnostic required: invalid program the compiler need not reject, typically ODR violations across translation units (see topic 09).
  - Erroneous behaviour (C++26): reading an uninitialized local is no longer UB; it yields an implementation-chosen value and implementations are encouraged to diagnose it.
- ❌ Common wrong answer: "Unspecified and undefined are the same thing." Unspecified behaviour cannot make the optimizer delete code; UB can.
- ✅ What a strong answer adds: C++20 turned signed shifts into defined behaviour by mandating two's complement; shifting by the width or more stays UB.

**Key takeaway:** Only UB removes all guarantees; the other categories just pick among valid results.

---

#### Q3: Why can the compiler remove `if (p == nullptr)` from my function?
**Difficulty:** #intermediate
**Category:** #undefined_behaviour #optimization
**Concepts:** #null_check #delete_null_pointer_checks

```cpp
struct Widget { int id; };

int get_id(Widget* w) {
    int id = w->id;          // dereference first
    if (w == nullptr)        // check afterwards
        return -1;
    return id;
}
```

**Answer:**
Because `w->id` already executed: if `w` were null, that dereference would be UB, so in every valid execution `w` is non-null and the check is dead code. GCC 11 at `-O2` compiles the whole function to a single load and `ret`.

**Explanation:**
- GCC calls this `-fdelete-null-pointer-checks`, enabled by default on most targets.
- In user space the dereference usually crashes anyway, but in kernels or firmware where address 0 is mapped, the program keeps running with the "safety" check gone.
- Inlining makes this non-local: a callee that dereferences can remove a caller's later check.
- ❌ Common wrong answer: "That's a compiler bug." It is a legal transformation; the source has the bug.
- ✅ What a strong answer adds: the fix is ordering (check before first use), and `-fno-delete-null-pointer-checks` exists for environments where address 0 is valid.

**Key takeaway:** A dereference is a promise that the pointer is valid; the optimizer believes promises.

---

#### Q4: Is integer overflow undefined behaviour? How do you add two `int`s safely?
**Difficulty:** #intermediate
**Category:** #undefined_behaviour #arithmetic
**Concepts:** #signed_overflow #unsigned_wraparound #checked_arithmetic

**Answer:**
Signed overflow is UB; unsigned arithmetic wraps modulo 2^N and is well defined. Check before the operation (`a > INT_MAX - b`), use a compiler builtin such as `__builtin_add_overflow`, or C++26 `std::add_sat` for saturation.

**Explanation:**
```cpp
#include <climits>
#include <iostream>
#include <limits>

// Portable pre-check: never performs the overflowing operation
bool safe_add(int a, int b, int& out) {
    if ((b > 0 && a > INT_MAX - b) || (b < 0 && a < INT_MIN - b)) return false;
    out = a + b;
    return true;
}

int main() {
    int r = 0;
    std::cout << safe_add(INT_MAX, 1, r) << ' ' << safe_add(40, 2, r) << ' ' << r << '\n';

    int s = 0;
    bool overflow = __builtin_add_overflow(INT_MAX, 1, &s);   // GCC/Clang builtin
    std::cout << overflow << ' ' << s << '\n';                // wrapped result stored

    unsigned u = std::numeric_limits<unsigned>::max();
    std::cout << u + 1u << '\n';                              // unsigned: wraps, defined
}
```
- Output (clean under `-fsanitize=undefined`):
```
0 1 42
1 -2147483648
0
```
- `if (a + b < a)` as an overflow check is itself UB for signed types and may be folded away.
- C++26 `std::add_sat(INT_MAX, 1)` returns `INT_MAX`; `std::sub_sat(0u, 1u)` returns `0` (verified with GCC 14, `-std=c++26`).
- `-fwrapv` makes signed overflow wrap in GCC/Clang: useful to test a hypothesis, not a portable fix.
- ❌ Common wrong answer: "Overflow wraps around because the CPU uses two's complement." The hardware does; the language does not promise it for signed types, and the optimizer uses that.
- ✅ What a strong answer adds: the loop-counter angle: the compiler widens and reasons about `int` induction variables assuming no overflow, which is one reason `int` loop counters can be faster than `unsigned`.

**Key takeaway:** Signed overflow is UB, unsigned wraps; check before you compute.

---

#### Q5: What changed about evaluation order in C++17? Is `i = i++ + 1` still UB?
**Difficulty:** #intermediate
**Category:** #undefined_behaviour #evaluation_order
**Concepts:** #sequenced_before #P0145 #unspecified

**Answer:**
C++17 sequenced several operators: for assignments the right operand is evaluated before the left; `<<`, `>>`, `.`, `->` and `[]` evaluate left to right; the function expression comes before the arguments. So `i = i++ + 1` is now defined (it sets `i` to old `i` plus 1). `i++ + i++` is still UB, and the order of function arguments is still unspecified.

**Explanation:**
- `std::cout << i++ << ' ' << i++;` prints `0 1` in C++17 for `i == 0`.
- `v[k] = k++;` evaluates `k++` first, so it writes `v[old k + 1]`.
- Function arguments are **indeterminately sequenced**: no interleaving, but any order. `show(next_id(), next_id())` printed `2 1` with GCC 11 and `1 2` with Clang 14.
- GCC still warns `-Wsequence-point` on the defined cases; Clang warns `-Wunsequenced` only for the real UB.
- ❌ Common wrong answer: "C++17 made evaluation left to right." Only for specific operators; `+`, `*`, `==` and argument lists are not ordered.
- ✅ What a strong answer adds: the practical motivation was chained calls like `s.replace(...).replace(...)` and `std::cout << f() << g()`, which used to be surprising.

**Key takeaway:** C++17 fixed assignments, shifts and member access; arithmetic operands and argument order remain unordered.

---

#### Q6: A program works at `-O0` but fails at `-O2`. How do you approach it?
**Difficulty:** #intermediate
**Category:** #debugging #undefined_behaviour
**Concepts:** #optimization_levels #sanitizers #bisecting

**Answer:**
Assume UB in my code first, not a compiler bug. Build with `-fsanitize=address,undefined` (at `-O1`/`-O2` too), turn on more warnings, then narrow down: check strict aliasing (`-fno-strict-aliasing`), signed overflow (`-fwrapv`), uninitialized variables, data races (TSan), and missing returns.

**Explanation:**
- Common causes, in rough order: uninitialized variables (different stack contents), out-of-bounds access, signed overflow in loops, strict-aliasing violations via `reinterpret_cast`, missing `return`, data races on plain variables, and dangling references to temporaries.
- If `-fwrapv` or `-fno-strict-aliasing` makes the bug disappear, you know the category.
- Minimize: delta-debug the source, or bisect optimization flags (`-O2 -fno-...`) to find the pass that exposes it; inspect the assembly (Compiler Explorer) for the relevant function.
- Floating-point differences (x87 vs SSE, `-ffast-math`) are a legitimate non-UB cause.
- Compiler bugs exist but are rare; only claim one with a minimal reproducer that is clean under UBSan and ASan.
- ❌ Common wrong answer: "Ship the `-O0` build." That hides the bug and costs 2 to 10x performance.
- ✅ What a strong answer adds: a regression test that runs under sanitizers in CI so the bug class does not return.

**Key takeaway:** "Different at -O2" almost always means UB; sanitizers and targeted flags find which kind.

---

#### Q7: How does AddressSanitizer work, what does it catch, and what does it cost?
**Difficulty:** #intermediate
**Category:** #tools #sanitizers
**Concepts:** #asan #shadow_memory #redzones #quarantine

**Answer:**
The compiler instruments every load and store with a check against shadow memory (one shadow byte per 8 application bytes). Redzones around heap blocks, stack arrays and globals are poisoned, and freed memory is quarantined, so overflows and use-after-free hit poisoned bytes and are reported with stack traces. Cost is roughly 2x CPU and 2 to 3x memory.

**Explanation:**
- Catches: heap, stack and global buffer overflows; heap use after free; double free and invalid free; use after scope; use after return (with `ASAN_OPTIONS=detect_stack_use_after_return=1`); leaks via LSan at exit; stack exhaustion (reported as `stack-overflow`).
- Misses: overflow inside one object (array member into the next member), reads of uninitialized memory, accesses that jump over a redzone into another valid object, and code that is not instrumented (prebuilt libraries) or not executed.
- A report gives the access type and size, the stack of the bad access, and for heap bugs the "freed by" and "previously allocated by" stacks.
- ❌ Common wrong answer: "ASan is too slow for tests." At ~2x it is fine for the full unit and integration test suite; Valgrind is the slow one.
- ✅ What a strong answer adds: build flags `-g -fno-omit-frame-pointer -O1`, `-fno-sanitize-recover`, and running ASan and UBSan together while TSan gets its own job.

**Key takeaway:** ASan = shadow memory + redzones + quarantine; fast enough for every CI run.

---

#### Q8: ASan or Valgrind Memcheck: which do you use and why?
**Difficulty:** #intermediate
**Category:** #tools #sanitizers
**Concepts:** #asan #valgrind #trade_offs

**Answer:**
ASan by default: it is ~2x slower instead of 20x or more, and it catches stack and global array overruns that Memcheck misses. Valgrind is useful when I cannot recompile (third-party binary), when I need uninitialized-value detection with GCC (no MSan), or for its other tools (Callgrind, Massif, Helgrind).

**Explanation:**

| | ASan | Valgrind Memcheck |
|---|---|---|
| Needs recompilation | Yes | No |
| Slowdown | ~2x | ~20 to 50x |
| Heap overflow, use after free | Yes | Yes |
| Stack / global array overflow | Yes (redzones) | Mostly no |
| Uninitialized reads | No (MSan, Clang only) | Yes |
| Leaks | Yes (LSan) | Yes |
| Works with any binary | No | Yes |

- They cannot be combined: ASan reserves huge shadow mappings that Valgrind cannot handle.
- ❌ Common wrong answer: "Valgrind is better for memory bugs because it is more thorough." It is thorough for the heap, blind to many stack and global overruns, and too slow for large test suites.
- ✅ What a strong answer adds: both only find bugs on executed paths, so coverage of the tests matters as much as the tool.

**Key takeaway:** ASan for everyday CI; Valgrind for binaries you cannot rebuild and for uninitialized reads on GCC.

---

#### Q9: What does UBSan check, and can it be used in production?
**Difficulty:** #intermediate
**Category:** #tools #sanitizers
**Concepts:** #ubsan #trap_mode #recover

**Answer:**
UBSan instruments specific UB: signed overflow, shift errors, out-of-bounds indexing of arrays with known size, misaligned and null accesses, invalid `bool` and enum loads, missing returns, reaching unreachable code, division by zero, and more. In trap mode it is cheap enough for hardened production builds.

**Explanation:**
- Default mode prints `file:line: runtime error: ...` and continues. `-fno-sanitize-recover=all` aborts at the first error (exit code 1); use it in CI.
- Trap mode (`-fsanitize-trap=undefined` on Clang and newer GCC, `-fsanitize-undefined-trap-on-error` on GCC 11) emits a trap instruction instead of calling the runtime; the process dies with SIGILL. No runtime library, small code growth.
- Sub-checks can be selected: `-fsanitize=signed-integer-overflow,bounds,shift`.
- It only checks operations that reach code generation: GCC folds `x + 1 > x` to `true` even at `-O0`, so UBSan never sees that overflow.
- ❌ Common wrong answer: "UBSan finds all UB." It does not check strict aliasing, data races, most lifetime bugs or uninitialized reads.
- ✅ What a strong answer adds: combine with ASan in one build; add `UBSAN_OPTIONS=print_stacktrace=1` for useful traces.

**Key takeaway:** UBSan is cheap, catches arithmetic and type UB, and has a production-friendly trap mode.

---

#### Q10: Can you enable ASan, TSan and MSan in the same build?
**Difficulty:** #beginner
**Category:** #tools #sanitizers
**Concepts:** #asan #tsan #msan #ci_matrix

**Answer:**
No. They use incompatible shadow memory layouts and runtimes. GCC 11 rejects `-fsanitize=address,thread` with "'-fsanitize=thread' is incompatible with '-fsanitize=address'"; Clang 14 rejects ASan plus MSan. UBSan combines with any of them.

**Explanation:**
- CI matrix: one job `address,undefined`, one job `thread`, optionally one Clang job `memory` (with an MSan-instrumented standard library).
- TSan also needs all threads' code instrumented and, on some kernels, a reduced ASLR entropy (`setarch -R`) to start.
- MSan is Clang only and reports false positives from any uninstrumented code (including libstdc++), which makes it the hardest to deploy.
- ❌ Common wrong answer: "Turn them all on for maximum coverage." The build fails.
- ✅ What a strong answer adds: never measure performance in any sanitizer build.

**Key takeaway:** One memory sanitizer per build, UBSan rides along.

---

#### Q11: How do you find reads of uninitialized variables?
**Difficulty:** #intermediate
**Category:** #undefined_behaviour #tools
**Concepts:** #uninitialized #msan #warnings #erroneous_behaviour

**Answer:**
Initialize at declaration as policy, then use tools that actually track initialization: Clang warnings (`-Wsometimes-uninitialized`), MSan (Clang) or Valgrind Memcheck. GCC warnings are heuristic and can be completely silent; ASan and UBSan do not track initialization at all.

**Explanation:**
- For `int y; if (x > 0) y = 1; return y;` GCC 11 gave no warning at `-O0`, `-O1` or `-O2`, and at `-O2` the function returned `1` for every input. Clang 14 warned at `-O0`.
- MSan reports only when the uninitialized value influences control flow or a system call: branching on it was reported (`use-of-uninitialized-value`), printing it through uninstrumented libstdc++ was not.
- Hardening: `-ftrivial-auto-var-init=pattern` (GCC 12+, Clang) fills locals with a recognizable pattern (`0xFEFEFEFE` for an `int` on GCC 13), making bugs reproducible.
- C++26 erroneous behaviour makes the read well-defined but still wrong; `[[indeterminate]]` opts a variable back out.
- `unsigned char` and `std::byte` have special rules: copying an indeterminate value of these types is allowed, using it in arithmetic is not.
- ❌ Common wrong answer: "Locals are zero-initialized." Only static and thread storage duration objects are zero-initialized.
- ✅ What a strong answer adds: `-O0` builds often hide these bugs because the stack happens to hold small or zero values.

**Key takeaway:** Uninitialized reads need MSan, Valgrind or Clang warnings; GCC may stay silent.

---

#### Q12: A loop with no side effects that never terminates: is that UB?
**Difficulty:** #advanced
**Category:** #undefined_behaviour #optimization
**Concepts:** #forward_progress #infinite_loop #P2809

**Answer:**
Yes, before C++26 and still in C++26 unless the loop is "trivial". The forward progress rule lets the compiler assume every thread eventually terminates, performs I/O, accesses a volatile, or does an atomic or synchronization operation. A loop doing none of these may be assumed to terminate, which can turn a search loop into `return true`.

**Explanation:**
- Verified: a brute-force search for a counterexample to Fermat's last theorem (cubes) whose only exit is `return true` ran forever at `-O0`, and printed `disproved` at `-O2` on both GCC 11 and Clang 14.
- C++26 (P2809) makes trivial infinite loops such as `while (true) {}` (constant condition, empty body) well-defined, for embedded "halt" loops.
- Busy-wait loops on a plain `bool` set by another thread are UB twice: data race and no forward progress. Use `std::atomic` (see Concurrency, topic 02).
- ❌ Common wrong answer: "An infinite loop just hangs; it cannot be UB." It is the canonical example of UB that changes program logic.
- ✅ What a strong answer adds: the rule exists so compilers can move or delete loops whose termination they cannot prove.

**Key takeaway:** A loop must make observable progress, or the compiler may assume it ends.

---

#### Q13: What are `std::unreachable()` and `[[assume]]` in C++23, and why are they dangerous?
**Difficulty:** #advanced
**Category:** #undefined_behaviour #cpp23
**Concepts:** #unreachable #assume #optimizer_hints

**Answer:**
Both let you **deliberately** tell the optimizer something it may rely on. `std::unreachable()` (in `<utility>`) marks a point that must never be reached; `[[assume(expr)]]` states that `expr` is true. If the promise is false, behaviour is undefined: nothing checks it.

**Explanation:**
```cpp
#include <iostream>
#include <utility>

enum class Shape { circle, square };

int corners(Shape s) {
    switch (s) {
        case Shape::circle: return 0;
        case Shape::square: return 4;
    }
    std::unreachable();             // C++23: promise, UB if reached
}

int halve(int x) {
    [[assume(x >= 0)]];             // C++23: optimizer may use it, never checks it
    return x / 2;
}

int main(int argc, char**) {
    std::cout << corners(Shape::square) << ' ' << halve(9) << '\n';
    std::cout << corners(static_cast<Shape>(argc + 1)) << '\n';   // value 2: no enumerator
}
```
- GCC 14 `-std=c++23 -O2` output (the second line is one possible result of UB):
```
4 4
4
```
- With `-fsanitize=undefined`: "runtime error: execution reached an unreachable program point".
- `[[assume]]` expressions are not evaluated, so side effects inside are ignored.
- Use them after profiling shows a benefit, and pair them with a debug-mode assertion that checks the same condition.
- ❌ Common wrong answer: "`std::unreachable()` throws or aborts if reached." It is UB; only a debug or sanitizer build might catch it.
- ✅ What a strong answer adds: pre-C++23 spellings are `__builtin_unreachable()` and `__builtin_assume` / `__assume`.

**Key takeaway:** These are hand-written UB: performance hints that must be true.

---

#### Q14: A production process crashed. Walk me through getting and using a core dump.
**Difficulty:** #intermediate
**Category:** #debugging #linux
**Concepts:** #core_dump #core_pattern #gdb #debug_symbols

**Answer:**
Make sure dumps are allowed (`ulimit -c unlimited` or `LimitCORE=infinity`), find where they go (`/proc/sys/kernel/core_pattern`: a file path, systemd-coredump, or apport), then open it with the exact binary and its debug symbols: `gdb ./app core`, `bt`, `thread apply all bt`, `frame N`, `info locals`.

**Explanation:**
- On Ubuntu `core_pattern` pipes to apport, so `ulimit -c unlimited; ./app` produces no `core` file in the current directory. On systemd-coredump systems use `coredumpctl list` and `coredumpctl gdb <pid>`.
- The binary must match exactly (same build ID). Keep debug info for release builds: build with `-g`, then split with `objcopy --only-keep-debug` or serve it with debuginfod.
- For a hung (not crashed) process: `gdb -p <pid>` then `thread apply all bt`, or `gcore <pid>` to snapshot without stopping it for long.
- In the core: the faulting thread's stack, registers, other threads (deadlock patterns: several threads in `__lll_lock_wait`), and globals.
- If the stack looks corrupted, the bug may be a stack buffer overflow: reproduce under ASan.
- ❌ Common wrong answer: "Run it again under gdb in production." Usually impossible; the core is the evidence you have.
- ✅ What a strong answer adds: crashes in release builds have inlined frames and `<optimized out>` values; reading the disassembly around `$pc` and registers is sometimes needed.

**Key takeaway:** Core dump + exact binary + separate debug info = post-mortem debugging without reproducing.

---

#### Q15: Which gdb features do you use beyond `run` and `bt`?
**Difficulty:** #intermediate
**Category:** #debugging #gdb
**Concepts:** #watchpoints #conditional_breakpoints #attach #rr

**Answer:**
Conditional breakpoints (`break f if id == 42`), watchpoints to find who modifies memory (`watch var`, `watch -l expr`), frame navigation (`frame`, `up`, `info locals`), `thread apply all bt` for hangs, `catch throw` to stop where an exception is thrown, attaching to a running process (`gdb -p`), and record/replay with `rr` for intermittent bugs.

**Explanation:**
- Watchpoint example: a field `threshold` changed from 100 to 40 "by itself"; `watch cfg.threshold` stopped in `record (idx=4, value=40)`, an off-by-one write past the preceding array. ASan did not report it because the overflow stayed inside one object.
- Hardware watchpoints are free until triggered; x86 has 4 debug registers, so only a few can be active. Software watchpoints single-step and are very slow.
- `rr record ./app` then `rr replay` with `reverse-continue` runs backwards to the last write of a watched variable: ideal when the corruption happens long before the crash.
- `gdb -batch -ex run -ex bt ./app` scripts a crash trace for CI.
- ❌ Common wrong answer: "I add prints until I find it." Fine for simple cases, hopeless for memory corruption whose effect appears far from the cause.
- ✅ What a strong answer adds: `x/16xb ptr` to inspect raw memory, and `set print pretty on` plus the libstdc++ pretty printers to read containers.

**Key takeaway:** Watchpoints answer "who changed this?", the hardest debugging question.

---

#### Q16: What does `-O2 -g` give you compared to `-O0 -g`, and what is `-Og`?
**Difficulty:** #beginner
**Category:** #debugging #build
**Concepts:** #debug_info #optimized_out #inlining

**Answer:**
Both have full debug info (`-g` only adds DWARF sections, it does not slow the code). At `-O2` functions are inlined, variables live in registers or vanish (`<optimized out>`), and line stepping jumps around. `-Og` enables optimizations that do not hurt debugging: a middle ground for day-to-day debug builds.

**Explanation:**
- Verified with a null-pointer crash in a small function: `-O0 -g` and `-Og -g` showed the frame `read_sensor (key="humidity")` and `p s` printed `0x0`; `-O2 -g` stopped in `main` with "No symbol "s" in current context" because the function was inlined.
- Release builds should still use `-g` (and keep debug info separately) so core dumps and profilers are readable.
- `-fno-omit-frame-pointer` improves stack walking in profilers and sanitizers.
- `-O3` is not automatically faster than `-O2` (bigger code, I-cache pressure); GCC 12+ already vectorizes some loops at `-O2`.
- ❌ Common wrong answer: "`-g` makes the binary slower." It only affects the file size and compile time.
- ✅ What a strong answer adds: `-DNDEBUG` is a separate decision; it removes `assert`, not debug info.

**Key takeaway:** Optimization level decides debuggability; `-g` only decides whether symbols exist.

---

#### Q17: What do `_GLIBCXX_ASSERTIONS`, `_GLIBCXX_DEBUG` and `_FORTIFY_SOURCE` do?
**Difficulty:** #intermediate
**Category:** #tools #hardening
**Concepts:** #libstdcxx #debug_mode #fortify

**Answer:**
`_GLIBCXX_ASSERTIONS` enables cheap precondition checks in libstdc++ (`vector::operator[]` bounds, `front()` on empty) and keeps the ABI. `_GLIBCXX_DEBUG` replaces containers with fully checked debug versions (iterator invalidation, range mismatches) and changes the ABI. `_FORTIFY_SOURCE` makes glibc string and memory functions check destination sizes known at compile time.

**Explanation:**
- An off-by-one `v[v.size()]` printed `sum=3` normally; with `_GLIBCXX_ASSERTIONS` it aborted with "Assertion '__n < this->size()' failed."; with `_GLIBCXX_DEBUG` it printed "attempt to subscript container with out-of-bounds index 3, but container only holds 3 elements".
- `_GLIBCXX_DEBUG` must be used consistently in every translation unit and library that passes containers across boundaries.
- `_FORTIFY_SOURCE=2` needs optimization; Ubuntu's GCC enables it by default at `-O1` and above. It caught a `strcpy` overflow into a struct member that ASan missed.
- libc++ equivalent: hardening modes (`_LIBCPP_HARDENING_MODE`).
- ❌ Common wrong answer: "Use `.at()` everywhere instead." That changes error handling semantics (exceptions) and code; the macros check without code changes.
- ✅ What a strong answer adds: assertions mode costs little enough that many teams ship with it.

**Key takeaway:** Library hardening turns silent container UB into an immediate, readable abort.

---

#### Q18: Which compiler warnings and static analysis do you enable beyond `-Wall`?
**Difficulty:** #beginner
**Category:** #tools #static_analysis
**Concepts:** #warnings #clang_tidy #werror

**Answer:**
`-Wall -Wextra` plus `-Wshadow`, `-Wconversion`, `-Wsign-conversion`, `-Wnull-dereference`, `-Woverloaded-virtual`, `-Wold-style-cast`, with `-Werror` in CI. Then clang-tidy (`bugprone-*`, `cppcoreguidelines-*`, `performance-*`) and an analyzer such as the Clang Static Analyzer or cppcheck.

**Explanation:**
- `-Wall` is not "all warnings": shadowing and implicit conversions are off by default.
- Some GCC warnings (`-Wmaybe-uninitialized`, `-Warray-bounds`, `-Wnull-dereference`) run inside the optimizer and are mostly silent at `-O0`: compile CI at `-O2` as well.
- `-Wreturn-type` is on by default in GCC for C++; consider `-Werror=return-type` since falling off a non-void function is UB.
- Static analysis covers paths tests never execute; sanitizers cover runtime behaviour. They complement each other.
- A `static_assert` over `constexpr` code is also a UB check: UB during constant evaluation is a compile error (see STL and Templates, topic 12).
- ❌ Common wrong answer: "Warnings are noise." Most warnings that fire in mature code point at real UB or real portability bugs.
- ✅ What a strong answer adds: introduce `-Werror` gradually, with per-warning opt-outs, so a legacy codebase can adopt it.

**Key takeaway:** Warnings and analyzers are the cheapest bug finders; turn them on early and make them fail the build.

---

#### Q19: Why should `assert` never contain side effects?
**Difficulty:** #beginner
**Category:** #debugging #build
**Concepts:** #assert #ndebug #release_build

**Answer:**
Because `-DNDEBUG` (standard in release builds) makes `assert(expr)` expand to nothing, so `expr` is never evaluated. Work hidden inside an assertion silently disappears from the release build.

**Explanation:**
- Verified: `assert(load_config());` printed `loaded=42` in a debug build and `loaded=0` with `-O2 -DNDEBUG`.
- Fix: `bool ok = load_config(); assert(ok);`, with `[[maybe_unused]]` on `ok` to avoid an unused-variable warning in release.
- `assert` is for programmer errors (violated invariants), not for input validation or recoverable conditions.
- C++26 contracts (`pre`, `post`, `contract_assert`) formalize this with selectable evaluation semantics.
- ❌ Common wrong answer: "The compiler warns if an assertion has side effects." It does not.
- ✅ What a strong answer adds: some projects keep a separate always-on check macro for invariants that must hold in production.

**Key takeaway:** Assertions check; they never do.

---
