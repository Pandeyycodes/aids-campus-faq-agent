# What changed and why (use this in the write-up)

## v1 (6 Dec 2026): first working version
- BM25 keyword search, top 6 chunks to Gemini (`gemini-3.5-flash`), chunk size 1200 / overlap 200.
- **Search score (`eval_retrieval.py`): 21/25** questions had their answer page in the top 6.
- **Full evaluation (`run_eval.py`, partial, Q01–Q17 before the free quota ran out): 15/17 passed.**
- Failures: Q12 (core courses in Sem VII) and Q14 (total Sem VII credits). Search never sent the
  syllabus course table (page 8) to Gemini. **Gemini refused rather than guessing**, so the
  guardrails worked, but the student got no answer.

### Why search failed (diagnosis)
The course-table chunk ranked **#52** for Q12 and **#48** for Q14. Only the top 6 reach Gemini.
1. No stemming: "courses" didn't match "course", and "credits" didn't match "credit".
2. Abbreviations: the tables say **PC**, **ESE**, **T-1/T-2**, while students say "core",
   "end semester exam", "term test".
3. Filler words ("many", "long", "each") added noise.
4. Conflict questions need **two** documents, but the second one ranked about #10, so with top 6
   the model could never see the disagreement.

## v2: search improvements
| Change | Fixes |
|---|---|
| Light stemming (courses → course, credits → credit) | Q12 |
| Abbreviation/synonym map (PC↔core, ESE↔end semester exam, T-1↔test, HoD↔head of department) | Q12, Q22 |
| Roman numerals ↔ digits (VII ↔ 7) | "sem 7" questions, including Hinglish Q24 |
| More stopwords | less noise |
| Send top **10** chunks instead of 6 (same number of API requests, so no extra quota) | Q22, Q25 (second document now visible) |

**Search score: 21/25 → 24/25.**
Q12: rank 16 → 3. Q22: conflict document now included. Q25: internship grading table now included.

### Also found while testing
- Q22's expected page was too narrow. The syllabus repeats "two class tests of 20 marks each" and
  "02 Hours and 30 Minutes" on every course page, not only the page 9 table. The test set was corrected.

## v2 full evaluation (6 Dec 2026, `gemini-3.5-flash-lite`, top 10, improved search)
Switched to flash-lite because the free daily quota for `gemini-3.5-flash` (~20 requests) ran out.
**Note:** v1 → v2 changed both the model and the search, so the gain isn't only from search.

| Question type | Automatic grade | After reading every answer by hand |
|---|---|---|
| Answerable (20) | 20/20 | **19/20** (Q16 partial, see below) |
| Tricky (5) | 5/5 | **5/5** |
| Should refuse (5) | 5/5 | **5/5** |
| **Total** | **30/30** | **29/30 fully correct, 1 partial** |

Average response time: 1.5 s. Results: `eval/results_20261206_1458.csv` (see the `manual_verdict` column).

### Found by manual review (the automatic grader missed it)
- **Q16, a hallucination.** The timetable lists an NLP practical by "SS" but never says who SS is. The
  model answered "Prof. Swapnali Salunkhe", a name that appears in **no document**. The keyword check
  passed it because the correct teacher (Sagvekar) was also named.
  **Fix:** added a rule to the prompt: *never expand initials or abbreviations into names unless a
  passage states it.* Re-tested Q16: the model now names only Dr. Vidya Sagvekar. 
  **Lesson:** keyword grading alone gives false passes, so every answer must be read by a human.
- **Q14 was graded correctly after all.** The model found "24 credits" in a credit-summary table on
  syllabus page 7, which the test set hadn't listed. The test set was updated, and the search score is
  now **25/25 at top 10**.

## v2.1: interface polish (6 Dec 2026)
- Redesigned the Streamlit page: maroon header, answer cards (answered / not found / service down),
  source chips with page numbers, highlighted source passages, a "documents disagree" box, example
  buttons, and tabs for Evaluation results, Documents and the Faculty view.
- Refusals now read like a person ("The department documents I have don't mention the hostel fee.").
  While testing, flash-lite once refused with an **empty** answer, so the card showed only a label.
  Fix: the prompt says the answer must never be empty, and `assistant.py` adds a fallback sentence.
- Evaluation runs no longer write to the Faculty view logs (`log=False`).

## v2.2: a new phrasing failed while I was trying the app
- Asked **"what are the courses in sem VII of AIDS"** (no word "core", and "AIDS" instead of "AI-DS").
  It refused. Search never sent the course table (syllabus p.8, ranked **#53**), so the model correctly
  said it didn't know. The test set had only one phrasing of this question, so the evaluation missed it.
- Causes: "AIDS" was stemmed to "aid" and matched nothing; "course", "semester" and "VII" appear on
  almost every syllabus page, so the table didn't stand out.
- Fixes in `retriever.py`: "AIDS" / "AI&DS" are read as AI-DS; "subject" = "course"; and chunks headed
  "SEMESTER VII TEACHING SCHEME" get extra **index-only** labels ("list of courses / subjects in sem 7").
  The text sent to the model is unchanged.
- Result: p.8 ranks **#2** for that phrasing (and in the top 3 for "subjects in sem 7 AI&DS"); "sem 8"
  questions now find the Sem VIII table. Search score stays **25/25**. The re-asked question now lists all
  9 Sem VII courses, checked by hand against p.8.
- **Lesson:** a test set needs several phrasings of the same question, not just one.

## Still failing (honest list, ideas for v3)
- Q14 is no longer failing (see above), but table pages are still hard for keyword search.
  *v3 idea:* semantic (embedding) search, or extracting tables into labelled text.
- Conflict questions (Q21, Q22) get the right answer but don't always *point out* the older or contradicting
  wording. *v3 idea:* a second check that compares numbers across the cited passages.
- Academic calendar not loaded (the file was empty), so Q29 must be refused.
- The examination manual is only a 5-page extract, so revaluation questions (Q30) must be refused.

## Engineering problems solved along the way
- `gemini-2.5-flash` was retired for new users: switched to `gemini-3.5-flash` (found by listing models).
- The laptop's network advertises IPv6 but can't route it, so Python hung forever while `curl` worked.
  Fixed by trying IPv4 addresses first (`config.py`).
- The free tier allows about 20 requests a day, so the evaluation stops cleanly and resumes with `--start`.
  `eval_retrieval.py` was added so search can be improved **without using any quota**.
