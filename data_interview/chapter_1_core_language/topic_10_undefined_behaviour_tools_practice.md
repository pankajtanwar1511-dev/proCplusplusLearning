## TOPIC: Undefined Behaviour and Debugging Tools

### PRACTICE_TASKS: Output Prediction and Bug Hunting

#### Q1
```cpp
// Q: How many times does the loop run? Compare -O0 and -O2.
#include <iostream>

int main() {
    int count = 0;
    for (int i = 1; i > 0; i *= 2) ++count;   // stop when i "goes negative"
    std::cout << count << '\n';
}
```

**Answer:**
```
Undefined behaviour (signed overflow). GCC 11, x86-64: -O0 prints 31; -O2 never terminates.
```

**Explanation:**
- After 31 doublings `i` would be 2^31, which does not fit in `int`: signed overflow is UB.
- At `-O0` the hardware wraps to `INT_MIN`, `i > 0` fails and the loop prints 31.
- At `-O2` GCC reasons: `i` starts positive and is only doubled; without overflow it stays positive, so `i > 0` is always true. The loop becomes infinite. No warning is printed.
- `-fsanitize=undefined` reports "signed integer overflow: 1073741824 * 2 cannot be represented in type 'int'".
- **Key Concept:** Never use overflow as a loop exit; the optimizer assumes signed arithmetic does not overflow.

**Fixed Version:**
```cpp
#include <iostream>

int main() {
    int count = 0;
    for (unsigned i = 1; i != 0; i *= 2) ++count;   // unsigned wraps to 0: defined
    std::cout << count << '\n';                      // 32
}
```

---

#### Q2
```cpp
// Q: What does mask(32) return on x86-64? What was intended?
#include <iostream>

unsigned mask(int bits) { return (1u << bits) - 1; }   // low `bits` bits set

int main(int argc, char**) {
    std::cout << mask(8) << '\n';
    std::cout << mask(31 + argc) << '\n';   // bits == 32 at run time
}
```

**Answer:**
```
255
0
(intended 4294967295; shifting by 32 is undefined behaviour, 0 is one possible result)
```

**Explanation:**
- A shift count greater than or equal to the width of the (promoted) left operand is UB in every C++ version, including C++20.
- x86 `shl` masks the count to 5 bits, so the hardware computes `1u << 0 == 1`, and `1 - 1 == 0`. GCC 11 printed `0` at both `-O0` and `-O2`; other targets or constant folding can give other values.
- UBSan: "shift exponent 32 is too large for 32-bit type 'unsigned int'".
- `argc` keeps the count unknown at compile time; with a literal `32` GCC warns `-Wshift-count-overflow`.
- **Key Concept:** Guard the shift count; C++20 defined signed shifts, not oversized shifts.

**Fixed Version:**
```cpp
#include <iostream>

unsigned mask(int bits) { return bits >= 32 ? ~0u : (1u << bits) - 1; }

int main(int argc, char**) {
    std::cout << mask(8) << '\n';            // 255
    std::cout << mask(31 + argc) << '\n';    // 4294967295
}
```

---

#### Q3
```cpp
// Q: What is printed for sign(0)? Does it compile?
#include <iostream>

int sign(int x) {
    if (x > 0) return 1;
    if (x < 0) return -1;
}

int main() {
    std::cout << "sign(5)=" << sign(5) << '\n';
    std::cout << "sign(0)=" << sign(0) << '\n';
    std::cout << "after\n";
}
```

**Answer:**
```
Compiles with a warning (control reaches end of non-void function). sign(0) is undefined behaviour:
GCC 11 -O0 printed a garbage number for sign(0) and then "after";
GCC 11 and Clang 14 -O2 printed "sign(5)=1" and crashed with SIGSEGV;
Clang 14 -O0 printed "sign(5)=1" and died with SIGILL (it plants a trap instruction).
(Output seen in a terminal. With stdout redirected to a pipe or file, the crashing runs print nothing.)
```

**Explanation:**
- Flowing off the end of a non-`void` function (other than `main`) is UB when the caller uses the value; GCC/Clang treat the missing path as unreachable.
- At `-O2` the code after `sign(0)` was laid out assuming it never returns, so execution ran into unrelated instructions.
- `-Wreturn-type` is enabled by default in GCC for C++; promote it with `-Werror=return-type`.
- UBSan: "execution reached the end of a value-returning function without returning a value".
- Why "sign(0)=" never appears: stdout is line-buffered on a terminal and fully buffered on a pipe; text still in the buffer when the process dies from a signal is lost.
- **Key Concept:** A missing `return` is not "returns 0"; it is UB that the optimizer exploits.

**Fixed Version:**
```cpp
#include <iostream>

int sign(int x) {
    if (x > 0) return 1;
    if (x < 0) return -1;
    return 0;
}

int main() {
    std::cout << "sign(5)=" << sign(5) << '\n';   // sign(5)=1
    std::cout << "sign(0)=" << sign(0) << '\n';   // sign(0)=0
    std::cout << "after\n";
}
```

---

#### Q4
```cpp
// Q: Which numbered lines are UB in C++14? What does C++17 print?
#include <iostream>

int main() {
    int i = 5;
    i = i++ * 2;                      // (1)

    int a[3] = {9, 9, 9};
    int k = 0;
    a[k++] = k;                       // (2)

    int n = 1;
    std::cout << n << ' ' << ++n << ' ' << n++ << '\n';   // (3)
    std::cout << i << ' ' << a[0] << a[1] << a[2] << ' ' << k << '\n';
}
```

**Answer:**
```
C++14: all three are UB. C++17 (defined):
1 2 2
10 099 1
```

**Explanation:**
- (1) C++17: the right operand of `=` is sequenced before the left and before the assignment. `i++` yields 5 (and sets `i` to 6), then `i = 10`.
- (2) C++17: `k` on the right is read first (0); then `a[k++]` selects `a[0]` and increments `k`. Result `a = {0, 9, 9}`, `k = 1`.
- (3) C++17: `<<` operands are evaluated left to right: `1`, then `++n` is 2, then `n++` yields 2.
- Real evidence that the standard version matters: GCC 11 with `-std=c++14` printed `10 199 1` for the second line (it evaluated `a[k++]` first).
- GCC warns `-Wsequence-point` even in C++17 mode; `k++ + k++` would still be UB.
- **Key Concept:** C++17 ordered assignment, shift and subscript operands; code that depends on it is legal but hard to read.

---

#### Q5
```cpp
// Q: Is this undefined behaviour? What is printed?
#include <iostream>

int left()  { std::cout << "L"; return 1; }
int right() { std::cout << "R"; return 2; }
int add(int a, int b) { return a + b; }

int main() {
    int s = add(left(), right());
    std::cout << ' ' << s << '\n';
}
```

**Answer:**
```
Not UB: the order of evaluating function arguments is unspecified.
GCC 11 (x86-64) prints "RL 3"; Clang 14 prints "LR 3". Both are correct.
```

**Explanation:**
- Function calls cannot interleave, and since C++17 each argument's evaluation is indeterminately sequenced with the others: one runs completely, then the other, in any order.
- GCC typically evaluates right to left on x86-64; Clang left to right. Neither is promised, even by the same compiler across versions.
- The sum is the same either way; only the side effects reveal the order.
- **Key Concept:** If the order of side effects matters, evaluate into named variables first: `int a = left(); int b = right(); add(a, b);`.

---

#### Q6
```cpp
// Q: Built with -fsanitize=address,undefined at -O0. Does a sanitizer report anything?
#include <cstring>
#include <iostream>

struct Record {
    char name[8];
    int id;
};

int main(int argc, char**) {
    Record r{};
    r.id = 7;
    const char* src = argc > 5 ? "x" : "sensor-12";   // 10 bytes with '\0'
    std::strcpy(r.name, src);                          // copy the name
    std::cout << "id=" << r.id << '\n';
}
```

**Answer:**
```
No report. It prints id=50 (corrupted). Buffer overflow into the next member: undefined behaviour.
At -O2 on Ubuntu (default _FORTIFY_SOURCE=2) it aborts: "*** buffer overflow detected ***: terminated".
```

**Explanation:**
- `"sensor-12"` plus the terminator is 10 bytes; `name` holds 8. Bytes 8 and 9 (`'2'` and `'\0'`) overwrite the low bytes of `id`: `0x32 == 50` on little-endian x86.
- ASan poisons redzones **between** objects, not between members of one struct, so the write stays in addressable memory. UBSan does not see inside `strcpy`.
- Fortify replaces `strcpy` with `__strcpy_chk`, which knows `sizeof(r.name)` at compile time; it needs optimization enabled.
- **Key Concept:** Intra-object overflows are a blind spot of ASan; bounded copies and `std::string` avoid the bug class.

**Fixed Version:**
```cpp
#include <iostream>
#include <string>

struct Record {
    std::string name;
    int id;
};

int main() {
    Record r{"sensor-12", 7};
    std::cout << "id=" << r.id << ' ' << r.name << '\n';   // id=7 sensor-12
}
```

---

#### Q7
```cpp
// Q: Find the bug. What happens when you run it? Which warning flag catches it?
#include <iostream>
#include <vector>

int main() {
    std::vector<int> v{1, 2, 3};
    for (std::size_t i = v.size() - 1; i >= 0; --i)   // print in reverse
        std::cout << v[i] << ' ';
    std::cout << '\n';
}
```

**Answer:**
```
Prints "3 2 1", then garbage values (e.g. "0 33 0 0 ..."), then crashes with SIGSEGV:
out-of-bounds reads, undefined behaviour.
(Terminal output. Redirected to a pipe or file, only whole 4 KiB buffer blocks reach it; the tail is lost.)
```

**Explanation:**
- `std::size_t` is unsigned, so `i >= 0` is always true. After `i == 0`, `--i` wraps to `SIZE_MAX` and `v[SIZE_MAX]` reads memory before the buffer (pointer arithmetic wraps), then walks backwards until it hits an unmapped page.
- `-Wextra` (via `-Wtype-limits`) warns: "comparison of unsigned expression in '>= 0' is always true".
- `-D_GLIBCXX_ASSERTIONS` turns the first bad access into "Assertion '__n < this->size()' failed." and `abort()`.
  - libstdc++ 11 prints that message to **stdout**, so in a terminal you see "3 2 1 " then the message; with stdout piped to a file or `grep`, both are lost in the buffer at the abort (exit code 134 is the only trace).
- **Key Concept:** Unsigned wrap is defined, but it turns a reverse loop into an infinite one; read `-Wextra` warnings.

**Fixed Version:**
```cpp
#include <iostream>
#include <vector>

int main() {
    std::vector<int> v{1, 2, 3};
    for (std::size_t i = v.size(); i-- > 0;)          // test, then decrement
        std::cout << v[i] << ' ';
    std::cout << '\n';                                 // 3 2 1
}
```

---

#### Q8
```cpp
// Q: GCC 11, -O2 -Wall -Wextra. Any warning? What is printed when run with no arguments?
#include <cstdio>

int pick(int x) {
    int y;
    if (x > 0) y = 1;
    return y;
}

int main(int argc, char**) {
    if (pick(argc - 1) == 1) std::puts("one");
    else std::puts("other");
}
```

**Answer:**
```
No warning. Prints "one" (one possible result of undefined behaviour: y is read uninitialized).
```

**Explanation:**
- With no arguments `argc - 1 == 0`, so `y` is never assigned and its value is indeterminate.
- GCC's optimizer may choose any value for an uninitialized variable; it chose `1`, folded `pick` to `return 1`, and the uninitialized-use warning never fired. GCC printed no warning at `-O0` or `-O1` either.
- Clang 14 `-Wall` warns: "variable 'y' is used uninitialized whenever 'if' condition is false".
- Clang `-fsanitize=memory -O0` reports `use-of-uninitialized-value` at the `if` in `main`. ASan and UBSan stay silent.
- C++26 makes this erroneous behaviour (defined value, still a bug).
- **Key Concept:** Initialize every local at its declaration; do not rely on GCC to warn.

**Fixed Version:**
```cpp
#include <cstdio>

int pick(int x) {
    int y = 0;                          // always initialized
    if (x > 0) y = 1;
    return y;
}

int main(int argc, char**) {
    if (pick(argc - 1) == 1) std::puts("one");
    else std::puts("other");            // other
}
```

---

#### Q9
```cpp
// Q: Does this compile? What happens at run time?
#include <iostream>

int main() {
    char* name = const_cast<char*>("widget");
    name[0] = 'W';
    std::cout << name << '\n';
}
```

**Answer:**
```
Compiles without warnings. Undefined behaviour (modifying a string literal).
One possible result: GCC 11 (-O0 and -O2) and Clang 14 -O0 crashed with SIGSEGV;
Clang 14 -O2 removed the write and printed "widget".
```

**Explanation:**
- A string literal has type `const char[N]` and is stored in read-only memory (`.rodata`) on typical Linux toolchains; when the write is actually emitted, it faults.
- The optimizer may also assume the literal never changes and drop or reorder the write, so "it did not crash" proves nothing.
- `const_cast` removes the type-system protection but not the memory protection; modifying an object defined `const` is UB (see topic 07).
- `char* p = "abc";` without the cast is ill-formed since C++11; GCC still accepts it with a warning ("ISO C++ forbids converting a string constant to 'char*'"), Clang warns "ISO C++11 does not allow conversion from string literal to 'char *'".
- **Key Concept:** If you need a modifiable string, copy the literal into an array or `std::string`.

**Fixed Version:**
```cpp
#include <iostream>

int main() {
    char name[] = "widget";             // array copy: modifiable
    name[0] = 'W';
    std::cout << name << '\n';          // Widget
}
```

---

#### Q10
```cpp
// Q: Compare the output at -O0 and -O2.
#include <iostream>

// Searches for a counterexample to Fermat's last theorem for n = 3.
// None exists, so the loop never finds one.
bool fermat_disproved() {
    const unsigned max = 1000;
    unsigned a = 1, b = 1, c = 1;
    while (true) {
        if (a * a * a == b * b * b + c * c * c) return true;
        ++a;
        if (a > max) { a = 1; ++b; }
        if (b > max) { b = 1; ++c; }
        if (c > max) { c = 1; }
    }
    return false;
}

int main() {
    std::cout << (fermat_disproved() ? "disproved\n" : "not disproved\n");
}
```

**Answer:**
```
-O0: runs forever (no output).
-O2: prints "disproved" (GCC 11 and Clang 14). Undefined behaviour: an infinite loop without side effects.
```

**Explanation:**
- All arithmetic is unsigned and fits (1000 cubed is 10^9), so there is no overflow; the only UB is the loop itself.
- Forward progress rule: the compiler may assume a loop without I/O, volatile accesses, atomics or synchronization terminates. The only way out is `return true`, so the function becomes `return true`.
- C++26 (P2809) only exempts trivial loops such as `while (true) {}`; this one is still UB.
- **Key Concept:** A side-effect-free loop must terminate, or the compiler may pretend it does.

---

#### Q11
```cpp
// Q: All operands are unsigned. Is this UB? What is printed at -O0 and -O2?
#include <cstdint>
#include <iostream>

std::uint32_t area(std::uint16_t w, std::uint16_t h) {
    return w * h;                          // width * height in pixels
}

int main(int argc, char**) {
    std::uint16_t side = 65534 + argc;     // 65535 at run time
    std::cout << area(100, 200) << '\n';
    std::cout << area(side, side) << '\n';
}
```

**Answer:**
```
Undefined behaviour (signed int overflow) for area(65535, 65535). One possible result:
GCC 11 and GCC 14 -O0: 20000 then 4294836225 (looks correct)
GCC 11 and GCC 14 -O2: 20000 then 18446744073709420545 (a uint32_t printing a 64-bit value)
Clang 14 printed 4294836225 at every level.
```

**Explanation:**
- Integral promotion: both `std::uint16_t` operands are promoted to **`int`** (signed) before `*`, because `int` can hold every `uint16_t` value.
- `65535 * 65535 == 4294836225` does not fit in a 32-bit `int`: signed overflow, UB, even though no signed type appears in the source.
- At `-O2` GCC inlines `area` and assumes the `int` product is non-negative, so it widens it to 64 bits with a sign extension (`movslq`) where a zero extension of the `uint32_t` was needed. The wrapped product is `-131071`, so the "impossible" value is 2^64 - 131071.
- At `-O0` the hardware wraps and the conversion to `uint32_t` happens to restore the right answer, so tests at `-O0` pass.
- `-fsanitize=undefined` reports "signed integer overflow: 65535 * 65535 cannot be represented in type 'int'". No warning from `-Wall -Wextra`.
- Same trap with any pair of `unsigned short` (or `char16_t`) operands whose product exceeds `INT_MAX`.
- **Key Concept:** Types narrower than `int` do their arithmetic in signed `int`; widen one operand to an unsigned type first.

**Fixed Version:**
```cpp
#include <cstdint>
#include <iostream>

std::uint32_t area(std::uint16_t w, std::uint16_t h) {
    return std::uint32_t{w} * h;           // multiply in unsigned 32-bit
}

int main(int argc, char**) {
    std::uint16_t side = 65534 + argc;
    std::cout << area(100, 200) << '\n';    // 20000
    std::cout << area(side, side) << '\n';  // 4294836225 at every -O level
}
```

---

#### Q12
```cpp
// Q: UB, unspecified, or implementation-defined? What does it print on x86-64 Linux?
#include <iostream>

int main() {
    char c = 200;
    if (c > 127) std::cout << "big\n";
    else std::cout << "small: " << int(c) << '\n';
}
```

**Answer:**
```
Implementation-defined (not UB). x86-64 Linux: small: -56
```

**Explanation:**
- Whether plain `char` is signed is implementation-defined. It is signed on x86-64 Linux and unsigned on ARM/AArch64 Linux (GCC flag `-funsigned-char` printed `big`).
- With signed 8-bit `char`, `200` converts to `-56`: implementation-defined before C++20, defined as modulo 2^8 since C++20 (two's complement). It is a conversion, not overflow, so it is not UB.
- `-Wextra` warns: "comparison is always false due to limited range of data type".
- **Key Concept:** Use `unsigned char`, `std::uint8_t` or `std::byte` for raw bytes; plain `char` signedness varies by platform.

---
