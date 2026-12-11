# Interview Prep catalog: chapter plan, progress and workflow

Agreed with the user on 2026-11-23, workflow refined through Ch2 and Ch3. Follow this for every new chapter.
Source groups live in `topics/` (see `topics/INDEX.md`). The company name in them is replaced by "xyzxyz".

## Progress

| Ch | Title | Source topic files | Exchanges | Content | LinkedIn posts |
|---|---|---|---|---|---|
| 1 | Core Language & Object Model | C10, C11, C17, C20, C21, C22, C27, C28, C29, C30 | ~171 | Done 2026-12-06 | 65 (`C..`), in series |
| 2 | Memory & Ownership | C01-C06, C23-C26 | ~117 | Done 2026-11-24 (b1a2205) | 60 (`M..`), in series |
| 3 | STL & Templates | C07, C08, C09, C12-C16, C18, C19 | ~216 | Done 2026-11-25 (3365123) | 60 (`S..`), in series |
| 4 | Concurrency | T01 to T11 | 234 | Done 2026-11-17 | 61 (`T..`), in series |
| 5 | Systems & Performance | S01 to S06 | 80 | Planned | |
| 6 | Networking | N01 to N04 | 173 | Planned | |
| 7 | Trading Systems & Design | F01 to F04 | 117 | Planned (keep it generic) | |
| 8 | Coding Problems | K01, K02 | 295 | Planned (needs walkthrough format) | |
| 9 | Quant & Aptitude | Q01, Q02 | 77 | Planned (small) | |
| 10 | Behavioral | B01, B02 | 149 | Skip (personal, company-specific) | |
| - | Study plans / misc | M01, M02 | 172 | Skip (not content) | |

LinkedIn series (as of 2026-12-06): Ch4 + Ch2 + Ch3 + Ch1 mixed by the random chapter picker, 2 posts a day
(11:30 and 23:00 JST), last planned post 2027-03-20. Post-id prefixes in use: `T`, `M`, `S`, `C` (pick a new
unused letter per chapter). The LinkedIn token in `linkedin_tasks/series.json` (`token_expires_on`) must be
renewed before it expires or posting stops.

## Workflow for a new chapter

Briefs for every agent step are templates in `tools/briefs/` (copy to the session scratch dir, fill the
placeholders). Writers and reviewers work in parallel groups of about 3 topics each; reviewers never review
their own group. Cheap reading steps (mapping) can run on a smaller model; writing and reviews use the strongest.
Every step below with **USER** waits for the user's approval.

### Stage A: chapter content (`data_interview/chapter_<N>_<slug>/`)

1. **Map the sources** (`MAP_BRIEF.md`, about 4 parallel readers). Each source file gets a map: subtopics,
   best questions (puzzle candidates marked), ChatGPT errors verified by compiling, gaps, content routed to other
   chapters. ChatGPT answers are raw material, never trusted facts.
2. **Outline** (scratch `outline.md`): about 12 topics, slug, title, sources, what each topic owns, the ChatGPT
   errors to fix, and a "do not duplicate" list against earlier chapters. **USER approves the outline.**
3. **Write** (`SPEC.md`, about 4 writers x 3 topics). Per topic `_theory.md`, `_qa.md`, `_practice.md` in the
   strict parser format (see Chapter 4 topic_03 as the model):
   - Depth: theory about 450 to 600 lines (about 9 sections, 8 edge cases, 7 examples, quick reference);
     12 to 24 interview questions; 7 to 15 practice puzzles (Answer, Explanation bullets, Key Concept).
   - Point-wise bullets, no em/en dashes, version tags, implementation-specific results labelled.
   - Never copy literals from the source chats (they contain a company name); write fresh generic code.
   - Every program compiled and run: `g++ -std=c++20 -Wall -Wextra -O0`, ASan/UBSan for UB,
     `-fsanitize=thread` + `setarch -R` for threads, `-D_GLIBCXX_DEBUG` for iterator claims,
     `docker run --rm -v "$PWD":/w -w /w gcc:13 (or gcc:14) g++ -std=c++23 ...` for newer features.
4. **Early format check**: `./manage.sh check:interview` while reviews run (catches parser problems).
5. **Independent review** (`REVIEW_BRIEF.md`, about 4 reviewers). Re-runs every program, checks claims against the
   standard, fixes in place, reports duplicates. Pass the writers' "stated from memory" items to the reviewers.
6. **Duplicates**: compile the reviewers' duplicate lists (within the chapter and against earlier chapters).
   **USER confirms which items to replace**; one writer replaces them, one reviewer checks only those items.
7. **Top picks** (`SELECT_BRIEF.md` part 1): `tools/top_picks_ch<N>.json`, then
   `python3 tools/build_top_picks.py tools/top_picks_ch<N>.json`.
8. **Final checks**: `./manage.sh check:interview` passes 4/4 (add the chapter's keywords to the interview table
   in `verification_scripts/verify_critical_content.py`); no dashes (`grep -rnP "[\x{2013}\x{2014}]"`);
   `tools/check_company_names.sh chapter_<N>_<slug>` clean.

### Stage B: LinkedIn posts (`linkedin_tasks/posts/ch<N>_<slug>/`)

9. **Post list** (`SELECT_BRIEF.md` part 2): per topic 1 theory post + 4 code-led puzzles (no text-only concept
   posts; a Q&A item may become a puzzle only with code on slide 1). Rules from the analytics: everyday bugs with
   surprising results, mixed answer types (output / compile error / UB), at most a few implementation-specific
   puzzles (labelled). Duplicate check against every posted and queued post of all chapters (same code or same
   lesson). **USER approves the list.**
10. **Write specs** (`LINKEDIN_BRIEF.md`, about 4 writers). `chapter.json` (title, topic_order: everyday topics
    first). Hooks: concrete tension, <= ~210 chars, puzzle CTA "Lock in your answer below, then swipe ➜ to verify.",
    no spoilers. Generic framing (no trading jargon, no company names). Every slide snippet rebuilt into a full
    program and run. Render with `generator/render.py` into scratch; fix overflow, code < 28px, SMALL TEXT.
11. **Independent post review** (`POST_REVIEW_BRIEF.md`, about 4 reviewers, cross groups). Must check:
    one defensible answer per puzzle, no overclaiming, hooks, duplicates, and that **theory posts do not contain
    the answers of their own topic's puzzles or of later topics' puzzles** (Ch3: 10 of 12 theory posts did).
    If a theory post must state a puzzle's answer (the topic's core lesson), queue that puzzle before the theory post.
12. **Build**: `python3 generator/render.py ../posts/ch<N>_<slug>/specs ../posts/ch<N>_<slug>/out` (0 problems),
    `python3 generator/build_queue.py posts/ch<N>_<slug>`; manual queue moves in `queue.json` are kept by later runs.
13. **Add to the series**: append `posts/ch<N>_<slug>` to `linkedin_tasks/series.json` `chapters`; preview with
    `python3 bot/post_next.py --status` (and `series.build_view()` for dates). Check the last planned date against
    `token_expires_on`.

### Stage C: finish

14. `git fetch` + `git merge --ff-only origin/main` first (the bot pushes `posted.json` commits), then commit and
    push **only when the USER asks**. Never add `linkedin_automation*`.
15. Update this file's Progress table.

## Hard rule: no company names

- Never mention any company name in chapter content, Q&A, practice tasks, LinkedIn posts or committed docs.
  Keep it generic ("a trading firm", "a low-latency team", "the interview").
- The check always blocks the "xyzxyz" placeholder; real names go only in `~/.config/company_names.txt`; run
  `tools/check_company_names.sh <paths>` before finishing any chapter or post batch.

## Lessons learned

- Ch2: concept posts got a median of 306 impressions with code and 54 without, vs about 620 for code puzzles (first week): every post is code-led now.
- Ch2: run the independent post review before a batch enters `series.json`, not after.
- Ch2: a hard-coded "C++ Concurrency" cover label: the cover kicker now comes from `chapter.json`.
- Ch3: theory posts summarised the topic's best facts, which were exactly the puzzle answers: rule in step 11.
- Ch3: the main-catalog keyword check was applied to interview chapters by number: interview has its own table.
- Ch3: about 40 ChatGPT errors per chapter is normal; the mapping step finds most, the review finds the rest.
- Ch1: hooks and bodies leaked answers or ruled out options ("links fine", "no warnings" kills a compile/link-error
  option; "does not even compile" states it): about 30 fixes in step 11. Writers must check hook + body against every
  option, not only the correct one.
- Ch1: the renderer keeps code >= 28px only up to about 13 lines + 4 options; plan snippets for 13 lines, not 16.
- Ch1: writers and reviewers found 3 content errors after Stage A (string_view overload, C++14 noexcept alias, a
  reviewer's wrong Clang claim that turned out true): re-verify a reported content error yourself before editing.
