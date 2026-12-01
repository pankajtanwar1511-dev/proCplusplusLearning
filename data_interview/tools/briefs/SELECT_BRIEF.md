<!-- TEMPLATE (see data_interview/CHAPTER_PLAN.md). Copy to the session scratch dir, replace <N>, <TITLE>, <slug>, <SCRATCH>, the post-id prefix and the topic lists. Chapter-specific lines are examples from Ch3. -->
# Ch<N> "<TITLE>": choose Top Picks + LinkedIn post list (proposal only)

Repo: /home/pankaj/cplusplus/proCplusplus. Content (final, reviewed): data_interview/chapter_<N>_<slug>/
topic_NN_*_{theory,qa,practice}.md, 12 topics. Compact index: <SCRATCH>/index.txt (same folder as this file).
Read the actual items before choosing (practice titles in the index are generic).

## Part 1: Top Picks selection (topic_00), write JSON
Model: data_interview/tools/top_picks_ch2.json (same keys). Write data_interview/tools/top_picks_ch<N>.json with
"chapter_dir": "chapter_<N>_<slug>", "output_slug": "topic_00_top_picks",
"title": "Top 50: Must-Know <TITLE> Interview Questions".
About 50 items total (practice + qa), plus about 1 edge case per topic and a few examples, the most interview-relevant
and most surprising. Do not run the build tool.

## Part 2: LinkedIn post list proposal (no specs yet)
Per topic exactly 5 posts: 1 theory post (NN-TH) + 4 code-led puzzles. Ids: prefix `S` + 2-digit topic
(S01-TH, S01-P3 = practice Q3, S01-Q7 = qa Q7). A qa item may be chosen only if it can become a code puzzle
(a short snippet on slide 1 with a surprising output / compile error / UB and 4 short options).
Selection rules (these come from real analytics; follow them):
- Prefer classic, everyday bugs with a surprising result (dangling, invalidation, silent wrong output) over
  feature trivia. Puzzles whose snippet fits in about 16 lines of <= 46 chars.
- The 5 posts of a topic together teach the topic's main lesson; the theory post covers what puzzles do not.
- Mix answer types across the topic (output / compile error / UB), avoid 4 compile-error puzzles in a row.
- Avoid puzzles whose answer depends on one implementation unless the lesson IS that (label it then).
- NO duplicates: compare with every existing post (posted or queued) of the other chapters:
  linkedin_tasks/posts/ch4_concurrency/specs/*.json and linkedin_tasks/posts/ch2_memory_ownership/specs/*.json
  (read the puzzle code and lesson of each). Same code shape or same lesson = duplicate. Also no two posts of this chapter
  with the same lesson.
- No company names; generic framing.
Write the proposal to <SCRATCH>/post_list.md as a table:
| id | source | type | one-line hook idea | answer (short) | lesson | why not a duplicate (nearest existing post) |
Also suggest chapter.json topic_order (most engaging topics first, theory/puzzle mix).

Do not edit any content files. No git. Final reply: short summary + the path of the two files.
