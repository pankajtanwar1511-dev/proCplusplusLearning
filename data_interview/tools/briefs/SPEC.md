<!-- TEMPLATE (see data_interview/CHAPTER_PLAN.md). Copy to the session scratch dir, replace <N>, <TITLE>, <slug>, <SCRATCH>, the post-id prefix and the topic lists. Chapter-specific lines are examples from Ch3. -->
# Ch<N> "<TITLE>" writer spec (read fully before writing)

Repo: /home/pankaj/cplusplus/proCplusplus
Output dir: data_interview/chapter_<N>_<slug>/
Scratch for test programs: <SCRATCH>/build/<topic_NN>/
Source chats (raw material, NOT trusted): data_interview/topics/<Cxx>.md (verbatim ChatGPT exchanges)
Verified facts + outline: <SCRATCH>/outline.md (same folder as this spec). Mapper verification programs: <SCRATCH>/map/verify_<Cxx>/

## 1. Template = Chapter 4. Copy its structure exactly.
Before writing, read these as the format/depth model (whole files):
- data_interview/chapter_4_concurrency/topic_03_mutexes_locks_theory.md
- data_interview/chapter_4_concurrency/topic_03_mutexes_locks_qa.md
- data_interview/chapter_4_concurrency/topic_03_mutexes_locks_practice.md

Each topic = 3 files: `topic_NN_slug_theory.md`, `topic_NN_slug_qa.md`, `topic_NN_slug_practice.md`. Every file starts with `## TOPIC: <Title>` (same title in all 3).

theory.md:
```
## TOPIC: Title

### THEORY_SECTION: Core Concepts
#### 1. Mental model
... (about 8-10 numbered #### subsections, last one "Misconceptions to unlearn")
### EDGE_CASES: Traps and Misconceptions
#### Edge Case 1: Title      (about 7-9)
### CODE_EXAMPLES: Practical Demonstrations
#### Example 1: Title        (about 6-7, each = short bullets + full compilable program with main + expected output)
### QUICK_REFERENCE: Cheat Sheet
#### <tables / one-liners>   (include "Interview one-liners")
```
qa.md: `### INTERVIEW_QA: Interview Questions with Detailed Answers`, then `#### Qn: question?` with **Difficulty:** #beginner|#intermediate|#advanced, **Category:**, **Concepts:** tags, **Answer:** (direct, 1-3 sentences), **Explanation:** (bullets incl. "❌ Common wrong answer:" and "✅ What a strong answer adds:"), optional code, **Key takeaway:**, then `---`. 12-24 questions.
practice.md: `### PRACTICE_TASKS: Output Prediction and Bug Hunting`, then `#### Qn` (NO colon, nothing else on the line), a ```cpp block starting with `// Q: <question>` and a complete program, then **Answer:** in a ``` block, **Explanation:** bullets, last bullet `- **Key Concept:** ...`, optional fixed version, then `---`. 7-15 puzzles. Mix: output prediction, compile-or-not, find-the-bug, UB-or-not.

Depth target per topic (Chapter 4 averages): theory 450-620 lines, qa 12-24, practice 7-15. Thin source => fill from your own expert knowledge of the standard (gaps list in outline.md). Quality > count; pick the most interview-relevant items.

## 2. Hard rules
- Point-wise bullets, not prose paragraphs. NO em dash (—) or en dash (–) anywhere. Use ":", ",", ";" or "()" instead. Check with grep before finishing.
- NEVER mention any company name (source chats mention a bank/firm: e.g. company names in code strings). Use generic names ("order", "trade", "a trading firm"). run data_interview/tools/check_company_names.sh before finishing.
- Never present ChatGPT claims as fact without checking. The outline lists confirmed errors: use the corrected facts.
- Every program (theory examples, qa code that claims an output, every practice puzzle) must be compiled and run:
  `g++ -std=c++20 -Wall -Wextra -O0 file.cpp && ./a.out`; for UB/lifetime claims also `-fsanitize=address,undefined`; for threads `-fsanitize=thread` and run with `setarch -R ./a.out` (TSan needs it on this box). Compile-error puzzles: confirm it really fails, and quote the essence of the error.
  Answers must match real output. When output is implementation-specific (sizes, libstdc++ behaviour), say so ("typical x86-64 / libstdc++").
- Code on any one line should stay reasonably short (< 90 chars) where practical.
- C++ standard version tags where relevant (C++11/14/17/20/23/26).
- No duplicate questions/puzzles across topics: stay inside your topic's ownership (section 3). Cross-reference instead ("see topic 07").
- Do not edit any other files (no parser, no other chapters). Do not run git.

## 3. Topic ownership (whole chapter, so you know boundaries)
The table in <SCRATCH>/outline.md (same folder as this spec) is the ownership list: slug, title, sources,
what each topic owns, and the ChatGPT errors you must correct. Read it fully, including "Do not duplicate".
For your topics also read the map files <SCRATCH>/map/<Cxx>.md for your sources: they list the subtopics,
the best interview items (marked [PUZZLE]), VERIFIED ChatGPT errors with evidence, and gaps to fill.
Verification programs from the mappers are in <SCRATCH>/map/verify_<Cxx>/ (reuse ideas, re-run yourself).

Extra rules (example from Ch3, adapt per chapter):
- Do NOT copy string literals or names from the source chats: some contain a company name (company names in string literals). Write fresh generic code ("hello world", "order", "event", "config").
- Do not re-teach Ch2 material (see "Do not duplicate"): cross-reference "see Memory & Ownership, topic NN".
- Keep trading framing light and generic (events, messages, requests, a cache); "order" as a name is fine.
- Implementation-specific behaviour (SSO capacity, growth factor, deque block size, bucket counts, iteration
  order, sizeof) must be labelled "libstdc++ / GCC, x86-64" and never stated as standard.
- Version tags matter in this chapter (C++17/20/23/26). C++23 features GCC 11 lacks (expected, flat_map,
  deducing this, if consteval, contains): verify with docker gcc:13 (or gcc:14 if needed and present).

Topic 00 (Top picks) is built later by tooling; do not write it.

## 4. Finish checklist (do all, then report)
1. Files written in the output dir with the exact filenames.
2. `grep -nP "[\x{2013}\x{2014}]"` on your files: no hits. `data_interview/tools/check_company_names.sh <files>`: no hits.
3. Header patterns: `grep -c "^#### Q"` counts, `#### Edge Case N:`, `#### Example N:`; practice headers are exactly `#### Qn`.
4. Every program compiled + run; answers match.
5. Report back (short): per topic line counts, #edge cases, #examples, #qa, #practice; any source claim you found
   wrong beyond the map (with evidence); anything you were unsure about.
