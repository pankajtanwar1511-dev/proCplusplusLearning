## TOPIC: Casts, RTTI and Implicit Conversions

### PRACTICE_TASKS: Output Prediction and Bug Hunting

#### Q1
```cpp
// Q: Is this program well defined? What can it print?
#include <iostream>
#include <string>

struct Event { virtual ~Event() = default; };
struct Click : Event { int x = 10, y = 20; };
struct Key : Event { char code = 'k'; };

void handle(Event* e) {
    Click* c = static_cast<Click*>(e);     // "we only ever get clicks here"
    std::cout << "click at " << c->x << ',' << c->y << '\n';
}

int main() {
    Click c;
    Key k;
    handle(&c);
    handle(&k);
}
```

**Answer:**
```
Undefined behaviour on handle(&k).
First line: click at 10,20
Second line: one possible output (GCC 11, -O0, x86-64) is garbage: "click at 1892804459,32753"
(x and y overlap Key's code byte and its uninitialized padding). With -fsanitize=undefined:
runtime error: downcast of address ... which does not point to an object of type 'Click'
```

**Explanation:**
- `static_cast<Click*>(e)` compiles because `Click` derives from `Event`, but it does not check the dynamic type.
- For a `Key`, the "`Click`" members are read from bytes that hold something else (on x86-64 both classes are 16 bytes; `x` lands on `code` plus padding): UB that may print garbage, crash, or appear to work.
- `dynamic_cast<Click*>(e)` returns `nullptr` for the `Key` and lets the code react.
- **Key Concept:** A downcast whose correctness is not guaranteed by the program's structure must be a `dynamic_cast` (or, better, a virtual function).

**Fixed Version:**
```cpp
#include <iostream>

struct Event { virtual ~Event() = default; };
struct Click : Event { int x = 10, y = 20; };
struct Key : Event { char code = 'k'; };

void handle(Event* e) {
    if (auto* c = dynamic_cast<Click*>(e))
        std::cout << "click at " << c->x << ',' << c->y << '\n';
    else
        std::cout << "not a click\n";
}

int main() {
    Click c;
    Key k;
    handle(&c);   // click at 10,20
    handle(&k);   // not a click
}
```

---

#### Q2
```cpp
// Q: Which calls are well defined? What does the program print?
#include <iostream>

void reset(const int& r) {
    const_cast<int&>(r) = 0;
}

int counter = 5;
const int limit = 7;

int main() {
    int local = 3;
    reset(local);
    reset(counter);
    std::cout << local << ' ' << counter << std::endl;   // flush before the UB
    reset(limit);
    std::cout << limit << '\n';
}
```

**Answer:**
```
0 0
then undefined behaviour in reset(limit). One possible result (GCC 11, x86-64 Linux):
Segmentation fault, because the namespace-scope const object lives in read-only memory.
```

**Explanation:**
- `local` and `counter` are non-const objects that were passed through a `const int&`: removing `const` from the reference and writing is legal.
- `limit` is **defined** `const`. Writing to it through any path is UB. At namespace scope it is placed in `.rodata`, so the store faults.
- The same function is fine or UB depending only on the caller's object: `const_cast` cannot know which.
- **Key Concept:** `const_cast` is about the object's definition, not the reference you hold; never write through it unless you know the object is non-const.

---

#### Q3
```cpp
// Q: Does this compile? If not, what is the error and the smallest fix?
#include <iostream>

struct Message { int id = 1; };
struct Alert : Message { int level = 3; };

int main() {
    Alert a;
    Message* m = &a;
    if (Alert* p = dynamic_cast<Alert*>(m))
        std::cout << p->level << '\n';
}
```

**Answer:**
```
Compile error: cannot 'dynamic_cast' 'm' (of type 'struct Message*') to type 'struct Alert*'
(source type is not polymorphic)
Fix: give Message a virtual function, e.g. virtual ~Message() = default; then it prints 3.
```

**Explanation:**
- `dynamic_cast` downcasts need runtime type information, which is reached through the vptr; a class without virtual functions has none.
- A virtual destructor is the natural fix: a class meant to be used through base pointers needs one anyway (topic 05).
- Upcasts (`dynamic_cast<Message*>(&a)`) would compile without virtual functions; they need no runtime check.
- **Key Concept:** `dynamic_cast` (downcast or cross-cast) requires a polymorphic source type.

**Fixed Version:**
```cpp
#include <iostream>

struct Message {
    virtual ~Message() = default;    // now polymorphic
    int id = 1;
};
struct Alert : Message { int level = 3; };

int main() {
    Alert a;
    Message* m = &a;
    if (Alert* p = dynamic_cast<Alert*>(m))
        std::cout << p->level << '\n';   // 3
}
```

---

#### Q4
```cpp
// Q: What does this print?
#include <iostream>
#include <typeinfo>

struct Node { virtual ~Node() = default; };
struct Leaf : Node {};
struct Branch : Node {};

void inspect(Node& n) {
    try {
        Leaf& l = dynamic_cast<Leaf&>(n);
        std::cout << "leaf " << (&l == &n) << '\n';
    } catch (const std::bad_cast&) {
        std::cout << "bad_cast\n";
    }
    Leaf* p = dynamic_cast<Leaf*>(&n);
    std::cout << "pointer " << (p != nullptr) << '\n';
}

int main() {
    Leaf l;
    Branch b;
    inspect(l);
    inspect(b);
}
```

**Answer:**
```
leaf 1
pointer 1
bad_cast
pointer 0
```

**Explanation:**
- With a `Leaf`, both casts succeed; with single inheritance the `Leaf` subobject starts at the same address as the `Node` subobject, so `&l == &n` is `1`.
- With a `Branch`, the reference cast cannot return "null", so it throws `std::bad_cast`; the pointer cast returns `nullptr`.
- **Key Concept:** Pointer `dynamic_cast` fails with `nullptr`, reference `dynamic_cast` fails with `std::bad_cast`.

---

#### Q5
```cpp
// Q: What does this print?
#include <iostream>
#include <typeinfo>

struct PlainBase {};
struct PlainDerived : PlainBase {};

struct PolyBase { virtual ~PolyBase() = default; };
struct PolyDerived : PolyBase {};

int main() {
    PlainDerived pd;
    PlainBase* p1 = &pd;
    PolyDerived qd;
    PolyBase* p2 = &qd;

    std::cout << (typeid(*p1) == typeid(PlainDerived)) << ' '
              << (typeid(*p1) == typeid(PlainBase)) << ' '
              << (typeid(*p2) == typeid(PolyDerived)) << ' '
              << (typeid(p2) == typeid(PolyBase*)) << '\n';
}
```

**Answer:**
```
0 1 1 1
```

**Explanation:**
- `PlainBase` has no virtual functions, so `typeid(*p1)` is evaluated statically: the static type `PlainBase`, even though the object is a `PlainDerived`.
- `PolyBase` is polymorphic, so `typeid(*p2)` looks up the dynamic type: `PolyDerived`.
- `typeid(p2)` asks about the **pointer** expression, whose type is `PolyBase*`; pointers are not polymorphic. Forgetting the `*` is a classic bug.
- **Key Concept:** `typeid` gives the dynamic type only for a glvalue of polymorphic class type.

---

#### Q6
```cpp
// Q: What does this print?
#include <iostream>
#include <vector>

int main() {
    int balance = -5;
    unsigned limit = 10;
    std::cout << (balance < limit ? "within" : "over") << '\n';

    unsigned short small_limit = 10;
    std::cout << (balance < small_limit ? "within" : "over") << '\n';

    std::vector<int> v;
    std::cout << (v.size() - 1 > 1000) << ' ' << (static_cast<int>(v.size()) - 1) << '\n';
}
```

**Answer:**
```
over
within
1 -1
```

**Explanation:**
- `int < unsigned`: `balance` converts to `unsigned`, becoming `4294967291`, which is not less than 10.
- `unsigned short` is promoted to `int` first, so the second comparison is a signed `-5 < 10`.
- `v.size() - 1` on an empty vector wraps to `SIZE_MAX`; converting the size to `int` first gives `-1`.
- GCC `-Wall` warns `-Wsign-compare` on the first comparison only.
- **Key Concept:** Promotions to `int` happen first; then a signed operand meeting an unsigned one of equal or greater rank becomes unsigned.

---

#### Q7
```cpp
// Q: What does this print?
#include <cstdint>
#include <iostream>

int main() {
    std::uint8_t a = 250, b = 10;
    auto sum = a + b;
    std::uint8_t wrapped = a + b;
    char c = 'A';
    auto next = c + 1;
    std::cout << sum << ' ' << +wrapped << ' ' << next << ' ' << char(next) << ' '
              << sizeof(sum) << ' ' << sizeof(a + b) << '\n';
}
```

**Answer:**
```
260 4 66 B 4 4
```

**Explanation:**
- `a + b` promotes both `uint8_t` operands to `int`: `sum` is an `int` 260 (4 bytes).
- Assigning 260 to a `uint8_t` keeps 260 mod 256 = 4; unary `+` prints it as a number.
- `c + 1` is also `int` (66); printing it gives a number, `char(next)` gives `B`.
- `sizeof(a + b)` is `sizeof(int)`.
- **Key Concept:** Any arithmetic on types narrower than `int` happens in `int`.

---

#### Q8
```cpp
// Q: What does this print?
#include <iostream>
#include <string>

void put(int)    { std::cout << "int "; }
void put(double) { std::cout << "double "; }
void put(const std::string&) { std::cout << "string "; }
void put(bool)   { std::cout << "bool "; }

int main() {
    short s = 1;
    float f = 1.5f;
    put(s);
    put(f);
    put('x');
    put("hello");
    put(std::string("hi"));
    std::cout << '\n';
}
```

**Answer:**
```
int double int bool string 
```

**Explanation:**
- `short` promotes to `int`; `float` promotes to `double`; `char` promotes to `int`. Promotion outranks the conversions to the other arithmetic overloads.
- `"hello"` is `const char[6]`, which decays to `const char*` (exact match category) and then converts to `bool` (standard conversion). That beats the user-defined conversion to `std::string`.
- Only an actual `std::string` argument selects the string overload.
- **Key Concept:** Standard conversions (even pointer to `bool`) beat user-defined conversions; add a `const char*` overload to fix string literals (a `std::string_view` overload does not help: it is also a user-defined conversion, so `bool` still wins).

---

#### Q9
```cpp
// Q: Which lines compile?
#include <iostream>
#include <string>

struct Title {
    std::string text;
    Title(std::string t) : text(std::move(t)) {}
};

void print(const Title& t) { std::cout << t.text << '\n'; }

int main() {
    print(std::string("one"));   // (1)
    print("two");                // (2)
    print({"three"});            // (3)
    Title a("four");             // (4)
    Title b = "five";            // (5)
}
```

**Answer:**
```
(1), (3), (4) compile; (2) and (5) are errors:
(2) invalid initialization of reference of type 'const Title&' from expression of type 'const char [4]'
(5) conversion from 'const char [5]' to non-scalar type 'Title' requested
```

**Explanation:**
- An implicit conversion sequence may contain only **one** user-defined conversion. `"two"` would need `const char*` to `std::string`, then `std::string` to `Title`: two.
- (1) needs only `std::string` to `Title`.
- (3) list-initializes the `Title` parameter by calling `Title(std::string)`; turning `"three"` into that constructor's argument is a separate single conversion.
- (4) is direct initialization: the constructor is called explicitly and converts its own argument.
- (5) is copy-initialization from `const char[5]`, needing two user-defined conversions again.
- **Key Concept:** One user-defined conversion per implicit conversion; direct- and list-initialization of the target make the constructor call explicit.

---

#### Q10
```cpp
// Q: Which numbered lines compile?
#include <iostream>
#include <memory>

struct Socket {
    int fd = -1;
    explicit operator bool() const { return fd >= 0; }
};

int main() {
    Socket s{4};
    if (s) std::cout << "open\n";           // (1)
    bool ok = s;                            // (2)
    bool ok2 = static_cast<bool>(s);        // (3)
    int n = s + 1;                          // (4)
    std::cout << (!s ? "closed" : "ready") << '\n';   // (5)
    std::unique_ptr<int> p = new int(1);    // (6)
    std::unique_ptr<int> q(new int(2));     // (7)
    (void)ok2; (void)q;
}
```

**Answer:**
```
(1), (3), (5), (7) compile; (2), (4), (6) are errors:
(2) cannot convert 'Socket' to 'bool' in initialization
(4) no match for 'operator+' (operand types are 'Socket' and 'int')
(6) conversion from 'int*' to non-scalar type 'std::unique_ptr<int>' requested
```

**Explanation:**
- `explicit operator bool` works in contextual conversions: `if (s)`, `!s`, the condition of `?:`. It also works with an explicit `static_cast<bool>`.
- Copy-initialization `bool ok = s;` and arithmetic `s + 1` are ordinary implicit conversions, which `explicit` forbids.
- `std::unique_ptr`'s raw-pointer constructor is `explicit`, so `= new int(1)` fails while direct initialization works.
- **Key Concept:** `explicit` blocks implicit conversions; contextual bool conversions and direct initialization still work.

---

#### Q11
```cpp
// Q: Which declarations compile with g++ -std=c++20 (default warnings)?
#include <iostream>

int main() {
    double d = 2.7;
    long big = 100;
    const long small = 100;

    int a = d;          // (1)
    int b{d};           // (2)
    int c{2.7};         // (3)
    int e{small};       // (4)
    int f{big};         // (5)
    char g{300};        // (6)
    unsigned h = -1;    // (7)
    std::cout << a << ' ' << h << '\n';
    (void)b; (void)c; (void)e; (void)f; (void)g;
}
```

**Answer:**
```
(1), (4), (7) compile cleanly.
(3) error: narrowing conversion of '2.7000000000000002e+0' from 'double' to 'int'
(6) error: narrowing conversion of '300' from 'int' to 'char'
(2), (5) are ill-formed narrowing, but GCC 11 only warns [-Wnarrowing] and compiles them.
With (3) and (6) removed it prints: 2 4294967295
```

**Explanation:**
- `=` initialization truncates silently: `a` is 2, `h` is `UINT_MAX` (conversion to unsigned is modulo 2^32).
- Braces reject narrowing. For **constants** GCC gives a hard error when the value does not fit (3, 6) and accepts it when it fits (4).
- For **non-constant** sources (2, 5) the standard says ill-formed, but GCC emits only a warning by default. Add `-Werror=narrowing` (or `-pedantic-errors`) to make the brace check effective.
- **Key Concept:** Brace initialization forbids narrowing; with GCC, enforce it with `-Werror=narrowing`.

---

#### Q12
```cpp
// Q: What does this print?
#include <iostream>

int main() {
    std::cout << static_cast<int>(-3.9) << ' '
              << static_cast<int>(3.99f) << ' '
              << static_cast<unsigned>(-1) << ' '
              << static_cast<char>(321) << ' '
              << static_cast<int>(static_cast<signed char>(200)) << '\n';
}
```

**Answer:**
```
-3 3 4294967295 A -56
```

**Explanation:**
- Floating to integer truncates toward zero: `-3.9` gives `-3`, not `-4`.
- `-1` to `unsigned` is defined modulo 2^32: `4294967295`.
- `321` to `char` keeps the low 8 bits: 321 - 256 = 65, `'A'`.
- `200` to `signed char` does not fit; since C++20 the result is defined modulo 2^8: 200 - 256 = -56 (implementation-defined before C++20, same result on every mainstream compiler).
- Converting an out-of-range **floating** value (`static_cast<int>(1e10)`) would be UB instead.
- **Key Concept:** Integer narrowing wraps (defined since C++20), float to int truncates toward zero, and out-of-range float to int is UB.

---

#### Q13
```cpp
// Q: Which casts compile?
#include <iostream>

struct Logger { void log() const { std::cout << "log\n"; } };
struct Service : private Logger {
    void run() const { log(); }
};

int main() {
    Service s;
    s.run();
    // const Logger* a = &s;                          // (1)
    // const Logger* b = static_cast<const Logger*>(&s);  // (2)
    const Logger* c = (const Logger*)&s;              // (3)
    c->log();
}
```

**Answer:**
```
(3) compiles (and the program prints "log" twice); (1) and (2), if uncommented, fail:
error: 'Logger' is an inaccessible base of 'Service'
```

**Explanation:**
- Private inheritance hides the base from outside code: neither the implicit conversion (1) nor `static_cast` (2) is allowed.
- The C-style cast ignores access control and performs the conversion anyway, breaking the class's encapsulation. It compiles without a warning (unless `-Wold-style-cast`).
- **Key Concept:** C-style casts can do things no named cast is allowed to do; that is a reason to ban them, not to use them.

---
