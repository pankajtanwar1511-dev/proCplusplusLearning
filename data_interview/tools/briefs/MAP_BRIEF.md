<!-- TEMPLATE (see data_interview/CHAPTER_PLAN.md). Copy to the session scratch dir, replace <N>, <TITLE>, <slug>, <SCRATCH>, the post-id prefix and the topic lists. Chapter-specific lines are examples from Ch3. -->
# Ch<N> "<TITLE>": source mapping brief (read fully)

Repo: /home/pankaj/cplusplus/proCplusplus. We are building Chapter 3 of an interview-prep catalog
(same recipe as data_interview/chapter_2_memory_ownership/). This step is ONLY mapping and fact-checking
the raw source; nobody writes chapter content yet.

Sources: data_interview/topics/<Cxx>_*.md = verbatim ChatGPT interview-prep exchanges (raw material,
NOT trusted: ChatGPT answers contain errors). Read your assigned files IN FULL.

## Chapter boundaries (do not map content that belongs elsewhere; just list it under "Routed out")
- Ch1 Core Language owns: type deduction/auto/decltype, forwarding refs, lambdas, OOP/virtual, casts, exceptions, ODR/linkage.
- Ch2 Memory & Ownership (done) owns: lifetime, rule of 0/3/5, move semantics, copy elision, RAII, smart pointers,
  new/delete, pools + std::pmr, alignment. (the new chapter may reference these, not re-teach them.)
- Ch4 Concurrency (done) owns all thread topics (concurrent containers, atomics).
- Ch5 Systems owns cache/false sharing/branch prediction depth; Ch6 networking; Ch7 trading design.
- Ch3 owns: std::string, string_view/span, optional/variant/any/expected, vector internals, iterator
  invalidation, deque/list/array/other sequence containers, map/set, unordered containers + hashing,
  algorithms as they relate to containers, templates/specialization/SFINAE/concepts/metaprogramming, constexpr/consteval.

## Output: ONE file per assigned source, at
<SCRATCH>/map/<Cxx>.md
Format (compact, bullets, no em/en dashes):
1. `## Subtopics found`: list of distinct interview-worthy subtopics with exchange refs (use the source's own
   headings/ids, e.g. "exch 12"), and a one-line note on depth (deep/medium/thin).
2. `## Best interview questions and puzzles`: the 10-25 strongest items (question + the correct short answer).
   Mark items that make great CODE puzzles (short snippet, surprising output/compile error/UB) with [PUZZLE].
3. `## ChatGPT errors (verified)`: every claim you found wrong or misleading. VERIFY by compiling:
   `g++ -std=c++20 -Wall -Wextra -O0` (GCC 11.4), add `-fsanitize=address,undefined` for UB; C++20/23 library
   features GCC 11 lacks: `docker run --rm -v "$PWD":/w -w /w gcc:13 g++ -std=c++23 ...`. Give the corrected fact
   and one-line evidence (output/error). Put test programs in .../<SCRATCH>/map/verify_<Cxx>/.
4. `## Gaps`: important interview subtopics the source misses for this area (fill from expert knowledge).
5. `## Routed out`: content that belongs to other chapters (one line each, with target chapter).
6. `## Company names`: the source mentions a company; list nothing, just confirm you will never copy it (output
   files must not contain any company name; check `data_interview/tools/check_company_names.sh <files>` on your outputs: no hits).

Keep each map file under ~250 lines. Do not edit any repo file. No git.
Final reply: 5-10 lines: per source, number of subtopics, number of verified errors, the 3 strongest puzzle ideas.
