<!-- TEMPLATE (see data_interview/CHAPTER_PLAN.md). Copy to the session scratch dir, replace <N>, <TITLE>, <slug>, <SCRATCH>, the post-id prefix and the topic lists. Chapter-specific lines are examples from Ch3. -->
# Independent technical review: Chapter <N> "<TITLE>" (interview prep content)

You are a senior C++ reviewer. The files are interview-prep content that will be published. Your job is to find and fix anything technically wrong, misleading or unverified. Be adversarial: assume there are errors.

Content dir: /home/pankaj/cplusplus/proCplusplus/data_interview/chapter_<N>_<slug>/
Each topic = `topic_NN_*_theory.md`, `_qa.md`, `_practice.md`.
Your scratch dir: <SCRATCH>/review/<your topics>/ (write your own extraction/run scripts there; do not use other folders' scripts).

## What to check (every item in your topics)
1. Technical correctness against the C++ standard (cite [section] or paper numbers where useful). Version tags (C++11/14/17/20/23/26) correct. Library/compiler version claims ("GCC 12 added X") correct or softened.
2. Every code block that claims an output, a compile error, a crash or a sanitizer report: extract it, compile and run it yourself. Do not trust the stated answers.
   - `g++ -std=c++20 -Wall -Wextra -O0` (GCC 11.4) and `clang++ -std=c++20` (Clang 14) where compiler differences matter.
   - UB/lifetime: `-fsanitize=address,undefined`. Threads: `-fsanitize=thread`, run with `setarch -R ./a.out`.
   - Newer compiler available: `docker run --rm -v "$PWD":/w -w /w gcc:13 g++ -std=c++20 ...` (image already pulled; use it for C++20/23 library features GCC 11 lacks and to check "GCC 12/13" claims).
   - Output that is implementation-specific (sizes, libstdc++ behaviour, glibc, timing) must be labelled as such in the text.
3. Puzzle answers: is the stated answer the only correct one? Is it UB being presented as deterministic output? Does the Explanation actually justify it?
4. Interview quality: anything misleading, outdated or that an expert interviewer would challenge. Missing a crucial caveat counts as an error.
5. Format/style rules (keep them when editing): point-wise bullets; NO em dash or en dash characters; no company names; practice headers exactly `#### Qn`; qa headers `#### Qn: ...?`; `#### Edge Case N:` / `#### Example N:`; every practice puzzle ends Explanation with `- **Key Concept:** ...`.

## What to do
- FIX confirmed problems directly in the files (minimal, precise edits, same style). Only fix what you verified by compiling or by the standard text; for judgement calls, report instead of editing.
- Do not restructure, renumber or delete items unless an item is unsalvageably wrong (then report it).
- Do not touch other topics' files, the parser, or git.

## Report back (concise)
- Per topic: number of programs you compiled/ran; list of fixes made (file:item, what was wrong, evidence in one line); list of open concerns you did not fix.
- Any duplicate question/puzzle you noticed between your topics.

## Chapter extras (example from Ch3, adapt per chapter)
- gcc:13 and gcc:14 docker images are available (`docker run --rm -v "$PWD":/w -w /w gcc:14 g++ -std=c++23 ...`).
- Implementation-specific results (SSO size, growth factor, deque block size, bucket counts, iteration order, sizeof,
  libc++/MSVC numbers) must be labelled; any libc++/MSVC number not verifiable here must be hedged ("typically")
  or removed if doubtful.
- Writers flagged these as stated FROM MEMORY (check each against the standard/papers; soften or fix):
  - topic 01/02: libc++ SSO 22 / MSVC 15, sizeof 24/32, growth 2x/1.5x; C++26 removal of no-arg string::reserve()
    (P2870); P2591 (string + string_view, C++26); span::at (C++26).
  - topic 06/07/08: libstdc++ ships std::flat_map from GCC 15; inplace_vector API (C++26); std::hive in C++26;
    LWG 2321 (container move keeps iterators valid, except array); heterogeneous erase/extract C++23 (P2077) and
    C++26 heterogeneous operator[]/at/try_emplace/insert_or_assign (P2363).
  - topic 09/10/11: P2363 note; pack indexing (C++26); static_assert(false) P2593 as DR.
- Cross-topic duplicates: report any puzzle/question that repeats another topic of this chapter or Chapter 2
  (data_interview/chapter_2_memory_ownership/) with the same code or lesson.
