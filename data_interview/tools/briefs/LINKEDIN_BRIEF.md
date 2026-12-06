<!-- TEMPLATE (see data_interview/CHAPTER_PLAN.md). Copy to the session scratch dir, replace <N>, <TITLE>, <slug>, <SCRATCH>, the post-id prefix and the topic lists. Chapter-specific lines are examples from Ch3. -->
# Ch<N> "<TITLE>" LinkedIn posts: writer brief (read fully)

Repo: /home/pankaj/cplusplus/proCplusplus. You write LinkedIn carousel post specs (JSON) for 3 topics of the
C++ interview chapter "<TITLE>". The same pipeline already produced Ch4 Concurrency (61 posts) and
Ch2 Memory & Ownership (60 posts).

## The approved post list (do not change items)
<SCRATCH>/post_list.md (same folder as this brief): per topic 1 theory post (SNN-TH) + 4 puzzles, with
source item, hook idea, answer, lesson. Ids: SNN-TH, SNN-Pk (= practice Qk), SNN-Qk (= qa Qk).
One change from the list: S09-P6: do not rely on string-literal merging. Ask only about lookups whose result is
guaranteed (e.g. key stored from a literal, lookup with a runtime-built char buffer => not found), so exactly one
option is defensible.

## Read first (whole files)
1. linkedin_tasks/generator/SPEC.md: spec format, slide layouts, fit rules.
2. Models (copy their patterns exactly):
   - theory: linkedin_tasks/posts/ch2_memory_ownership/specs/M03.json (M03-TH): 10 slides: cover, 5-6 concept
     slides (cards/table/chain/statement/checklist), 2 `myths` slides (3 myths each), `takeaway`.
     Body lists "Inside: 1..5" + myth slide numbers.
   - code_puzzle: linkedin_tasks/posts/ch4_concurrency/specs/T02.json (T02-P10, the best performer) and
     ch2 M01.json / M06.json puzzles. 3 slides: `puzzle` (code on slide 1 + 4 short options A-D), `answer`
     (verdict "X. ...", verdict_sub, <= 4 bullets, `wrong`), `code` (the fix or a twist, with takeaway).
   - There are NO concept posts. A qa-sourced item (S03-Q5) is a normal code_puzzle with code on slide 1.
3. Source content (verified ground truth): data_interview/chapter_<N>_<slug>/topic_NN_*_{theory,qa,practice}.md

## Text rules
- hook: concrete tension in 2-4 short lines, <= ~210 chars, no spoiler, ends with
  "Lock in your answer below, then swipe ➜ to verify." (theory posts: a strong claim/myth + "Swipe ➜ ..."). A short
  story or a confident wrong claim to challenge works best ("This passed code review.", "Only checking stock.
  So the map cannot grow. Right?"). Never "guess". body: 1-3 short lines, never gives the answer away.
- Check hook + body against EVERY option: no line may state the answer or rule out an option ("compiles
  cleanly", "no warnings", "links fine" kill the compile/link-error options). Plan slide code for about 13 lines.
- Spread correct letters across A to D within your posts (not all B/C).
- Options short (one line each), wrong options plausible (use the source's "Common wrong answer" bullets).
- Generic framing: events, messages, requests, a cache, a config, a logger. No trading jargon (market data, feed
  handler, order book, ticks, exchange). Plain "order"/"price" as names is fine. NO company names.
- Point-wise. NO em dash or en dash anywhere.
- Implementation-specific results (libstdc++, GCC version, x86-64, sizes, iteration order) labelled on the puzzle
  slide (title or kicker) AND in verdict_sub. Measured numbers are observations on that setup, never general facts.
- Version tags where they matter (C++17/20/23).
- topic_no int; source like "topic_05 practice Q1" / "topic_03 qa Q5" / "topic_05 theory"; type theory/code_puzzle.
- hashtags (5): cpp, cplusplus, 2 topic tags (e.g. stl, templates, moderncpp, datastructures, metaprogramming), interviewprep.
- topic_short: 01 "std::string", 02 "string_view & span", 03 "optional & expected", 04 "variant & any",
  05 "vector", 06 "Iterators", 07 "Sequence Containers", 08 "map & set", 09 "Unordered & Hashing",
  10 "Templates", 11 "SFINAE & Concepts", 12 "constexpr".
- No `format`, `video_text`, `first_comment`, `bonus_answer` fields.

## Correctness (non-negotiable)
- Slide code is a shortened version of the source program (aim <= 16 lines, lines <= 46 chars). EVERY slide
  snippet that claims a behaviour (output, compile error, UB) must still be true: rebuild a full program from the
  slide snippet (add includes/main), compile and run: `g++ -std=c++20 -Wall -Wextra -O0`; UB: add
  `-fsanitize=address,undefined` and/or `-D_GLIBCXX_DEBUG`; C++23: `docker run --rm -v "$PWD":/w -w /w gcc:13 g++ -std=c++23 ...`.
  Compile-error claims: confirm the error. Options must leave exactly ONE defensible answer.
- Facts must match the source files; add no unverified claims.

## Files and rendering
- Write ONLY linkedin_tasks/posts/ch<N>_<slug>/specs/SNN.json (one file per topic, a JSON list of 5 posts:
  TH first, then the puzzles in the post_list order).
- Render into YOUR scratch dir: `cd linkedin_tasks/generator && python3 render.py ../posts/ch<N>_<slug>/specs <SCRATCH>/out <ids...>`
  Fix every reported problem (overflow, code < 28px, SMALL TEXT, zoom < ~0.9), re-render. Look at the slide-1 PNG
  of every post and one theory slide (Read tool).
- Scratch: <SCRATCH>/linkedin/<group>/
- Do not run build_queue.py; do not edit series.json, chapter.json, other specs, content files. No git.
- Final check on your files: `grep -nP "[\x{2013}\x{2014}]"`, `data_interview/tools/check_company_names.sh <files>` => no hits.

## Report (short)
Per post: id, correct letter, renderer status, programs compiled (flags, observed result). Any fact doubt.
