## TOPIC: Forwarding References and Perfect Forwarding

### INTERVIEW_QA: Interview Questions with Detailed Answers

#### Q1: What is perfect forwarding, and what problem does it solve?
**Difficulty:** #beginner
**Category:** #forwarding #templates
**Concepts:** #perfect_forwarding #value_category #named_lvalue

**Answer:**
Perfect forwarding passes a wrapper's arguments to another function with the same type and value category the original caller used, so lvalues are copied or bound by reference and rvalues are moved. It needs a forwarding reference (`T&&` with `T` deduced) and `std::forward<T>(x)`.

**Explanation:**
- The problem: inside `template<class T> void wrap(T&& x)`, the expression `x` is always an lvalue because it has a name. Passing `x` on would turn every rvalue argument into an lvalue, so a callee that can move ends up copying.
- `T` remembers the original category (`U&` for lvalues, `U` for rvalues); `std::forward<T>(x)` restores it.
- Real uses: `std::make_unique`, `std::make_shared`, `emplace_back`, `std::invoke`, factories, logging and timing wrappers.
- ❌ Common wrong answer: "Perfect forwarding means passing by reference so nothing is copied." Passing by `const T&` avoids copies too, but cannot move rvalues on.
- ✅ What a strong answer adds: it is "perfect" only for arguments that can be deduced; braced lists, `0`/`NULL`, overload sets and bit-fields fail.

**Key takeaway:** Forwarding reference keeps the category in `T`; `std::forward<T>` puts it back.

---

#### Q2: Is every `T&&` in a template a forwarding reference? Give counterexamples.
**Difficulty:** #intermediate
**Category:** #forwarding #templates
**Concepts:** #forwarding_reference #rvalue_reference #class_template

**Answer:**
No. `T&&` is a forwarding reference only when it is exactly `T&&` and `T` is deduced for that very call (or it is `auto&&`). `const T&&`, `std::vector<T>&&`, and `T&&` in a member of a class template whose `T` is fixed by the class are ordinary rvalue references.

**Explanation:**
- `template<class T> struct Box { void put(T&& v); };`: `Box<std::string> b; b.put(s);` with an lvalue `s` fails: "cannot bind rvalue reference of type 'std::string&&' to lvalue".
- `template<class T> void f(const T&& x); int a; f(a);` fails: "cannot bind rvalue reference of type 'const int&&' to lvalue of type 'int'".
- A member template inside the class (`template<class U> void put(U&& v);`) is a forwarding reference: `U` is deduced per call. That is why `vector::push_back` has two overloads but `emplace_back` is one template.
- ❌ Common wrong answer: "`T&&` always means rvalue reference" or the reverse "`T&&` in any template is universal."
- ✅ What a strong answer adds: the official term since C++17 is "forwarding reference"; "universal reference" is Scott Meyers' earlier name.

**Key takeaway:** Exact form `T&&` plus deduction in this call: otherwise it is an rvalue reference.

---

#### Q3: For `template<class T> void f(T&& x)`, what is `T` for `f(a)`, `f(ca)`, `f(10)` and `f(std::move(a))` (with `int a; const int ca`)?
**Difficulty:** #intermediate
**Category:** #forwarding #type_deduction
**Concepts:** #deduction_rule #reference_collapsing #const

**Answer:**
`int&`, `const int&`, `int` and `int`. The parameter types after collapsing are `int&`, `const int&`, `int&&` and `int&&`.

**Explanation:**
- Special rule: an lvalue argument of type `U` makes `T = U&`; an rvalue makes `T = U`.
- `T&&` with `T = int&` is `int& &&`, which collapses to `int&` ("any `&` wins").
- `const` stays inside `T`: with `f(ca)`, `x = 20;` fails to compile. It is not that `T&&` cannot bind const; `x` became `const int&`.
- ❌ Common wrong answer: "`T` is `int&&` for `f(10)`." Deduction never produces `U&&`; only `f<int&&>(10)` does (explicit template argument, which compiles and gives `int&&`).
- ✅ What a strong answer adds: a type alias (`using RRef = int&&;`) does not change deduction; collapsing applies when a reference to a reference is formed through templates, `auto`, aliases or `decltype`.

**Key takeaway:** Lvalue gives `U&`, rvalue gives `U`; then collapse.

---

#### Q4: Explain reference collapsing. Can you write `int& && r` in code?
**Difficulty:** #beginner
**Category:** #forwarding #type_system
**Concepts:** #reference_collapsing #typedef #decltype

**Answer:**
When a reference to a reference is formed indirectly (template substitution, `auto`, typedef/alias, `decltype`), the result is an lvalue reference if either reference is `&`, and an rvalue reference only for `&& &&`. You cannot write `int& && r` directly; that is a syntax error.

**Explanation:**
- `& &` → `&`, `& &&` → `&`, `&& &` → `&`, `&& &&` → `&&`.
- `using L = int&; L&& r = x;` is legal and `r` is `int&`.
- Collapsing is what makes forwarding references work: `T = U&` turns `T&&` into `U&`.
- ❌ Common wrong answer: "References to references are simply illegal." They are illegal to write, but routinely formed and collapsed by the compiler.
- ✅ What a strong answer adds: `std::forward<T>`'s return type `T&&` uses the same collapsing to return `U&` for lvalue arguments.

**Key takeaway:** "Any lvalue reference wins" in collapsing.

---

#### Q5: What is the difference between `std::move` and `std::forward`?
**Difficulty:** #beginner
**Category:** #forwarding #move_semantics
**Concepts:** #std_move #std_forward #conditional_cast

**Answer:**
`std::move(x)` unconditionally casts `x` to an rvalue (xvalue). `std::forward<T>(x)` casts to `T&&`, which is an rvalue only if the original argument was an rvalue (`T = U`) and stays an lvalue if it was an lvalue (`T = U&`). Neither moves anything by itself.

**Explanation:**
- Simplified `forward`: `template<class T> T&& forward(std::remove_reference_t<T>& x) noexcept { return static_cast<T&&>(x); }`.
- Use `std::move` on rvalue references and objects you own and are finished with; use `std::forward` on forwarding references.
- `std::move` on a forwarding reference moves from the caller's lvalues: `std::string s = "data"; store(s);` leaves `s` empty.
- ❌ Common wrong answer: "`std::forward` converts its argument to an rvalue." Only conditionally.
- ✅ What a strong answer adds: `std::forward<U>` produces an xvalue (not a prvalue), so the callee binds a reference to the same object; nothing is copied by the cast.

**Key takeaway:** `move` = always rvalue; `forward` = rvalue only if it came in as one.

---

#### Q6: Why must you write `std::forward<T>(x)` instead of letting the compiler deduce `T`?
**Difficulty:** #intermediate
**Category:** #forwarding #templates
**Concepts:** #non_deduced_context #std_forward #named_lvalue

**Answer:**
Because the information "was it an rvalue?" exists only in `T`, not in `x`. `x` is a named variable, so deduction from it would always see an lvalue. `std::forward`'s parameter is `std::remove_reference_t<T>&`, a non-deduced context, precisely to force you to pass `T`.

**Explanation:**
- If `forward` deduced its argument, `forward(x)` would always deduce "lvalue" and always return `U&`: it would never move.
- In a generic lambda there is no `T`: `std::forward<decltype(x)>(x)`. For an rvalue, `decltype(x)` is `U&&`, and `forward<U&&>` yields `U&&` (same as `forward<U>`).
- ❌ Common wrong answer: "It's a historical quirk of the library." It is a deliberate design: deduction would lose the information.
- ✅ What a strong answer adds: `std::move` can deduce because it does not care about the original category.

**Key takeaway:** The category lives in `T`; deduction from a name would always say "lvalue".

---

#### Q7: What does this print, and what is wrong?
**Difficulty:** #beginner
**Category:** #forwarding #bugs
**Concepts:** #missing_forward #overload_resolution #named_lvalue

```cpp
#include <iostream>

void process(int&)  { std::cout << "lvalue\n"; }
void process(int&&) { std::cout << "rvalue\n"; }

template <class T>
void wrapper(T&& x) { process(x); }

int main() {
    int a = 1;
    wrapper(a);
    wrapper(20);
}
```

**Answer:**
It prints `lvalue` twice. `x` is a named parameter, so `process(x)` always selects `process(int&)`; the rvalue-ness of `20` is lost. Writing `process(std::forward<T>(x));` prints `lvalue` then `rvalue`.

**Explanation:**
- For `wrapper(20)`, `T = int` and `x` has type `int&&`, but its **type** is not its **value category**: the expression `x` is an lvalue.
- The compiler does not warn. clang-tidy's `cppcoreguidelines-missing-std-forward` catches it.
- ❌ Common wrong answer: "The second call prints rvalue because `x` is declared `int&&`."
- ✅ What a strong answer adds: the same rule applies to non-template `void f(std::string&& s)`: inside, use `std::move(s)` to pass it on as an rvalue.

**Key takeaway:** A variable's declared type can be `&&`; the expression naming it is still an lvalue.

---

#### Q8: Why can a perfect-forwarding constructor break copying, and how do you fix it?
**Difficulty:** #advanced
**Category:** #forwarding #overload_resolution
**Concepts:** #constructor_hijacking #constraints #copy_constructor

**Answer:**
For a non-const lvalue `Person p1`, `Person p2(p1);` considers the copy constructor `Person(const Person&)` (needs a const conversion) and the template `Person(T&&)` with `T = Person&` (exact match). The template wins, and its body tries to initialize a member from a `Person`, which fails to compile or does something wrong. Fix: constrain the template to reject `Person` and derived types.

**Explanation:**
```cpp
template <class T>
    requires (!std::is_base_of_v<Person, std::remove_cvref_t<T>>)
explicit Person(T&& name) : name_(std::forward<T>(name)) {}
```
- GCC 11 error without the constraint: "no matching function for call to 'std::__cxx11::basic_string<char>::basic_string(Person&)'".
- Copying a `const Person` or moving a `Person` rvalue picks the special members (ties go to the non-template).
- Derived classes whose copy constructor calls `Base(other)` pass a `Derived&` and also hit the template; `is_base_of` (not `is_same`) covers that.
- Pre-C++20: `template<class T, std::enable_if_t<!std::is_base_of_v<Person, std::decay_t<T>>, int> = 0>`.
- ❌ Common wrong answer: "A template constructor can never be a copy constructor, so copying is unaffected." It is never the copy constructor, but overload resolution can still prefer it.
- ✅ What a strong answer adds: for a single string-like parameter, `Person(std::string name) : name_(std::move(name)) {}` avoids the template entirely at the cost of one extra move.

**Key takeaway:** Unconstrained forwarding constructors out-compete the copy constructor for non-const lvalues.

---

#### Q9: Which arguments cannot be perfectly forwarded?
**Difficulty:** #advanced
**Category:** #forwarding #templates
**Concepts:** #non_deduced_context #nullptr #bit_fields #overload_sets

**Answer:**
Braced-init-lists, `0` or `NULL` used as null pointers, names of overloaded functions or function templates, bit-fields, and (until defined) `static const` data members declared only in-class. In each case the direct call works but the call through a forwarding wrapper does not.

**Explanation:**
- `fwd({1, 2, 3})`: "couldn't deduce template parameter 'T'": a braced list has no type.
- `fwd(0)` deduces `int`, `fwd(NULL)` deduces `long` with GCC on x86-64; inside, the variable is not a null pointer constant: "invalid conversion from 'int' to 'const char*'". Use `nullptr`.
- `fwd(handle)` with two `handle` overloads: "<unresolved overloaded function type>". Wrap in a lambda or cast to a specific function pointer type.
- `fwd(p.kind)` for a bit-field: "cannot bind bit-field 'p.Packet::kind' to 'unsigned int&'". Copy it into a local first.
- `static const int N = 5;` (in-class only): binding a reference odr-uses it, giving "undefined reference" at link time; `static constexpr` is implicitly `inline` since C++17 and fixes it.
- ❌ Common wrong answer: "Perfect forwarding works for anything you could pass directly."
- ✅ What a strong answer adds: each failure happens at the wrapper's deduction or binding step, so the error message points into the wrapper or the call, not the final callee.

**Key takeaway:** Forwarding needs a deducible type and a bindable object; braces, `0`, overload sets and bit-fields lack one.

---

#### Q10: What goes wrong when you forward the same argument twice?
**Difficulty:** #intermediate
**Category:** #forwarding #bugs
**Concepts:** #use_after_move #moved_from_state

**Answer:**
If the caller passed an rvalue, the first `std::forward<T>(x)` may move from it, and the second call receives a moved-from object (for `std::string`, in practice empty). With an lvalue argument both calls copy, so tests that use lvalues hide the bug.

**Explanation:**
```cpp
#include <iostream>
#include <string>
#include <utility>

void sink(std::string s) { std::cout << '[' << s << "]\n"; }

template <class T>
void twice(T&& x) {
    sink(std::forward<T>(x));
    sink(std::forward<T>(x));   // bug: x may be moved-from
}

int main() {
    twice(std::string("hello"));
}
```
- Output: `[hello]` then `[]` (libstdc++: a moved-from string is empty; the standard only says "valid but unspecified").
- Only the last use should forward; earlier uses pass `x` as an lvalue.
- Same in loops: `for (...) consume(std::forward<T>(x));` moves on the first iteration.
- ❌ Common wrong answer: "Forward is conditional, so it is safe to repeat."
- ✅ What a strong answer adds: `std::forward` itself does not move; the move happens when the callee's parameter is constructed from the xvalue (here `sink`'s by-value `std::string`). A callee taking `const std::string&` would not move, so the bug depends on the callee's signature.

**Key takeaway:** Forward once, at the last use.

---

#### Q11: Should a "sink" constructor take `T&&` (forwarding), `const std::string&` + `std::string&&`, or `std::string` by value?
**Difficulty:** #intermediate
**Category:** #forwarding #api_design
**Concepts:** #pass_by_value #sink_parameter #overloads

**Answer:**
For one parameter of a known type, by value plus `std::move` is usually best: one copy for lvalues, one move for rvalues, plus one extra (cheap) move, with no template and no hijacking. Two overloads are optimal but double with each parameter. Forwarding references are optimal and generic, but are templates with greedy overload behaviour.

**Explanation:**
| Signature | lvalue argument | rvalue argument | Downsides |
|---|---|---|---|
| `Person(std::string s) : name_(std::move(s))` | copy + move | move + move | One extra move |
| `Person(const std::string&)` + `Person(std::string&&)` | copy | move | 2^N overloads for N parameters |
| `template<class S> Person(S&&)` | copy | move | Template, hijacking, header-only, code bloat |
- A `const char*` literal is better with the template (constructs the member directly from the literal) or by value (one construction plus a move).
- If the parameter is not always stored (conditionally used), by value wastes the copy; prefer `const T&`.
- ❌ Common wrong answer: "Always use forwarding references, they are perfect."
- ✅ What a strong answer adds: for assignment-like setters of long strings, by-value can lose an existing capacity reuse that `const std::string&` + assignment would get.

**Key takeaway:** By value + move for simple sinks; forwarding references for generic pass-through code.

---

#### Q12: How do you forward inside a generic lambda, and how do you capture forwarded arguments for later?
**Difficulty:** #intermediate
**Category:** #forwarding #lambdas
**Concepts:** #generic_lambda #init_capture #pack_capture

**Answer:**
Inside `[](auto&& x)`, forward with `std::forward<decltype(x)>(x)` (or name the type with a C++20 template lambda `[]<class T>(T&& x)`). To store arguments for a deferred call, use init-capture: `[x = std::forward<T>(x)]`, and in C++20 a pack init-capture `[...args = std::forward<Args>(args)]`.

**Explanation:**
- Init-capture creates a member of type `std::decay_t<T>`: lvalues are copied in, rvalues moved in. The closure owns its values.
- C++17 pack workaround: `[tup = std::make_tuple(std::forward<Args>(args)...)]() mutable { return std::apply(f, std::move(tup)); }`.
- Capturing by reference (`[&]`) does not forward anything and dangles if the closure outlives the call.
- Lambdas, captures and lifetime are covered in topic 03.
- ❌ Common wrong answer: "`[&args...]` forwards the arguments." It captures lvalue references to the wrapper's parameters, which die when the wrapper returns.
- ✅ What a strong answer adds: inside the closure, `args` are members, so they are lvalues; to move them out once, mark the lambda `mutable` and `std::move(args)...`.

**Key takeaway:** `decltype(x)` in generic lambdas; init-capture with `std::forward` for stored arguments.

---

#### Q13: Why does a wrapper that forwards a call usually return `decltype(auto)`?
**Difficulty:** #intermediate
**Category:** #forwarding #type_deduction
**Concepts:** #decltype_auto #return_forwarding #std_invoke

**Answer:**
To be transparent: if the callee returns `T&`, the wrapper must return `T&` too; if it returns a prvalue, a value. Plain `auto` would decay references into copies, and `auto&&` would return a dangling reference for prvalues.

**Explanation:**
```cpp
template <class F, class... Args>
decltype(auto) call(F&& f, Args&&... args) {
    return std::invoke(std::forward<F>(f), std::forward<Args>(args)...);
}
```
- `call(at, v, 1) = 20;` writes into the vector only with `decltype(auto)`.
- Do not store the result in a local and `return (result);`: that returns a reference to a local. If the wrapper must do work after the call, store with `decltype(auto) r = ...;` and `return r;` only when you know `r` is not a reference to a local, or handle the `void` case separately (`if constexpr (std::is_void_v<...>)`).
- ❌ Common wrong answer: "`auto&&` return is the universal choice." For a prvalue it returns a reference to a temporary that dies at the end of the return statement.
- ✅ What a strong answer adds: `std::invoke` also handles pointers to member functions and data members, which a plain `f(args...)` cannot (topic 04).

**Key takeaway:** Forward arguments with `std::forward`, forward results with `decltype(auto)`.

---

#### Q14: Inside `template<class T> void f(T&& x)`, how do you test whether the caller passed an lvalue or an rvalue? Why is `std::is_rvalue_reference_v<T>` the wrong test?
**Difficulty:** #intermediate
**Category:** #forwarding #type_traits
**Concepts:** #deduced_T #is_lvalue_reference #decltype_of_parameter

**Answer:**
Test `std::is_lvalue_reference_v<T>`: `T` is `U&` for an lvalue argument and plain `U` (not a reference) for an rvalue. `std::is_rvalue_reference_v<T>` is therefore `false` for both kinds of call. `decltype(x)` (the collapsed declared type) also works; `decltype((x))` and the expression `x` itself are always lvalues.

**Explanation:**
```cpp
template <class T>
void store(T&& x) {
    std::cout << std::is_rvalue_reference_v<T>                  // wrong test
              << std::is_lvalue_reference_v<T>                  // right test
              << std::is_rvalue_reference_v<decltype(x)>        // also right
              << std::is_rvalue_reference_v<decltype((x))> << ' ';   // x is an lvalue
}
// store(s); store(std::string("tmp")); store(std::move(s));
// prints: 0100 0010 0010
```
- The first digit is `0` for all three calls: deduction never produces `T = U&&` (only an explicit `store<std::string&&>(...)` does).
- Typical use: `if constexpr (std::is_lvalue_reference_v<T>) { copy } else { steal }` when the two paths differ by more than a `std::forward`.
- When the only difference is copy vs move, do not branch at all: `std::forward<T>(x)` already encodes the same test.
- ❌ Common wrong answer: "Check `std::is_rvalue_reference_v<T>`; `T&&` means `T` is an rvalue reference." It compiles, is always `false` after deduction, and silently takes the "lvalue" path for temporaries.
- ✅ What a strong answer adds: `decltype(x)` is `U&` or `U&&` after collapsing, so it can be tested either way; `decltype((x))` is always `U&` because a named parameter is an lvalue.

**Key takeaway:** An rvalue argument shows up as a non-reference `T`; test `is_lvalue_reference_v<T>`, never `is_rvalue_reference_v<T>`.

---

#### Q15: Given `void f(const Widget&)` and `template<class T> void f(T&&)`, which is called for a non-const lvalue, a const lvalue and an rvalue?
**Difficulty:** #advanced
**Category:** #forwarding #overload_resolution
**Concepts:** #overload_ranking #exact_match #template_vs_non_template

**Answer:**
Non-const lvalue: the template (`T = Widget&` is an exact match without adding const). Const lvalue: the non-template (both exact, ties go to the non-template). Rvalue: the template (`Widget&&` binds an rvalue better than `const Widget&`).

**Explanation:**
- Overload ranking prefers the binding that does not add `const`, and prefers rvalue references for rvalues; only after those does "non-template beats template" apply.
- That is why mixing a forwarding-reference overload with concrete overloads is fragile: the template catches almost everything.
- Alternatives: one forwarding template with `if constexpr` inside, constraints on the template, or tag dispatch.
- ❌ Common wrong answer: "The non-template always wins over the template."
- ✅ What a strong answer adds: the same ranking explains the constructor-hijacking problem (Q8).

**Key takeaway:** A forwarding reference is the best match for nearly everything except a const lvalue tie.

---

#### Q16: What is `std::forward_like` (C++23) for?
**Difficulty:** #advanced
**Category:** #forwarding #cpp23
**Concepts:** #forward_like #deducing_this #member_forwarding

**Answer:**
`std::forward_like<Owner>(member)` returns `member` with the value category and constness of `Owner`: forwarding a member as if forwarding the object that owns it. It pairs with deducing `this` so one accessor returns `T&`, `const T&` or `T&&` depending on how the object was accessed.

**Explanation:**
- `template<class Self> auto&& get(this Self&& self) { return std::forward_like<Self>(self.value); }`.
- For `const Doc&` it yields `const T&`; for an rvalue `Doc` it yields `T&&`, so the caller can move the member out of a temporary.
- Useful when the member is reached through something that does not propagate the owner's category (a captured object in a lambda, a pointer or `optional` member).
- Library support: libstdc++ 14 (GCC 14); not available in GCC 13 (verified).
- ❌ Common wrong answer: "It is `std::forward` with a different name." `forward<T>(x)` uses `x`'s own type; `forward_like<T>(x)` takes the category and const from `T` and applies them to `x`.
- ✅ What a strong answer adds: before C++23 the same accessor needed four overloads (`&`, `const&`, `&&`, `const&&`).

**Key takeaway:** `forward_like` forwards a part with the category of the whole.

---
