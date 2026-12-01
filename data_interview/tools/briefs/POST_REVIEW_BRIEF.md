<!-- TEMPLATE (see data_interview/CHAPTER_PLAN.md). Copy to the session scratch dir, replace <N>, <TITLE>, <slug>, <SCRATCH>, the post-id prefix and the topic lists. Chapter-specific lines are examples from Ch3. -->
# Independent review of LinkedIn posts before they go out (brief, read fully)

Repo: /home/pankaj/cplusplus/proCplusplus. You are a senior C++ reviewer and a careful editor.
These are LinkedIn carousel posts (JSON specs) for C++ interview prep, read mostly by software engineers
in India (about 38% entry level, 36% senior). They will be published automatically. Assume there are errors.

## Read first
- linkedin_tasks/generator/SPEC.md (spec format, layouts, fit rules).
- linkedin_tasks/posted.json: ids listed there are ALREADY POSTED. Never edit them.
- Source content (ground truth, already independently reviewed):
  posts T.. -> data_interview/chapter_4_concurrency/topic_NN_*_{theory,qa,practice}.md
  posts M.. -> data_interview/chapter_2_memory_ownership/...; posts S.. -> data_interview/chapter_<N>_<slug>/topic_NN_*_{theory,qa,practice}.md
  Each post's `source` field names the item.

## Check every unposted post in your files (soonest-posting first: order given in your task)
1. Correctness. Every claim on every slide (puzzle, answer bullets, verdict_sub, wrong-option reasons,
   takeaway, tips, theory slides and myths) matches the C++ standard and the source. Version tags right.
2. Re-verify code yourself (do not trust earlier runs): rebuild each slide snippet that claims a behaviour
   into a full program and run it. `g++ -std=c++20 -Wall -Wextra -O0`; UB/lifetime add
   `-fsanitize=address,undefined`; threads `-fsanitize=thread`, run with `setarch -R ./a.out`; also -O2 where
   the post claims optimizer behaviour; C++20/23 library features GCC 11 lacks:
   `docker run --rm -v "$PWD":/w -w /w gcc:13 g++ ...`; compile-error claims: reproduce the error.
3. The marked answer must be the ONLY defensible option. Wrong options must be plausible but clearly wrong.
   If an expert could argue for a second option, fix the options or the question.
4. No overclaiming. Measured numbers from one machine (timings, counts, "20x", "5 to 330 ms") must be worded as
   observations on that setup, never as general facts. Implementation-specific results (sizes, GCC/libstdc++,
   x86-64, glibc) must be labelled on the slide.
5. Audience fit. Replace trading-specific framing (market data, feed handler, order book, ticks, strategy
   thread, exchange) with generic scenarios (events, messages, requests, a cache, a logger, a job queue) when it
   does not change the lesson. Plain "order"/"Order" as a variable/class name is fine.
6. Hook quality (text.hook): concrete tension in 2-4 short lines, <= ~210 chars, no spoiler, ends with the
   call to action (puzzles: "Lock in your answer below, then swipe ➜ to verify."). body: no spoiler.
7. Style: NO em dash or en dash; no company names (`data_interview/tools/check_company_names.sh <files>`); short point-wise text.

## Rules for edits
- Fix confirmed problems directly in the spec JSON (minimal, same style). Do not restructure posts, change ids,
  types, `source`, or the order of posts in a file. Do not replace posts. If a post is unsalvageable, report it.
- Edit ONLY your assigned spec files. Never touch posted ids, queue.json, series.json, posted.json, out/ dirs,
  content files, render.py. No git. Do not run build_queue.py.
- Render every post you changed into YOUR scratch dir and fix renderer problems (overflow, code < 28px,
  SMALL TEXT, zoom < ~0.9):
  `cd linkedin_tasks/generator && python3 render.py ../posts/<chapter>/specs <SCRATCH>/out <ids...>`
  Look at slide-1 PNG of changed posts.
- Scratch: <SCRATCH>/review_posts/<group>/

## Report (concise)
- Per post: id, OK or list of fixes (what was wrong, one-line evidence), programs run.
- Anything you could not verify, and any post you think should be replaced (with reason).

## Chapter extras (example from Ch3, adapt per chapter)
- Your posts are in linkedin_tasks/posts/ch<N>_<slug>/specs/SNN.json (none are posted yet). Chapter folder for
  render: ../posts/ch<N>_<slug>/specs.
- 8. Duplicates: compare each post's code and lesson with every post in linkedin_tasks/posts/ch2_memory_ownership/specs/
  and ch4_concurrency/specs/, and with the other spec files of this chapter. Report duplicates (do not replace posts).
- 9. Theory posts must not give away the answer of a puzzle in the same topic.
- gcc:13 / gcc:14 docker images are available for C++23 claims.
