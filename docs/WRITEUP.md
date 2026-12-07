# KJSIT AI-DS Student Assistant: project write-up

*Campus FAQ agent · built December 2026 · unofficial student project*

## 1. Problem
AI-DS students keep asking the same questions: how long the internship is, when hall tickets come out,
which electives run in Sem VII, what attendance is required. The answers do exist, but they are spread
across a 71-page syllabus, exam notices, timetables and policy PDFs. A general chatbot will confidently
make up an answer, and for rules and deadlines a wrong answer is worse than no answer.
For example, "which courses are in Sem VII?" is answered by one table on page 8 of the 71-page syllabus, and
the hall-ticket dates are split across two separate notices.

## 2. Approach
- **Documents:** 11 public documents (syllabus, internship policy, timetable, two hall-ticket notices,
  exam timetable, exam manual extract, academic processes, placement handbook, welfare policies, AI-DS
  library list), with issue dates recorded in `data/docs_manifest.csv`. These were split into
  **329 passages** with their page numbers.
- **Search:** BM25 keyword search runs locally. It also handles stemming, abbreviations
  (PC = core, ESE = end semester exam, T-1 = term test) and "VII" = "7".
- **Answer:** the top 10 passages go to Google Gemini (`gemini-3.5-flash-lite`, free tier). The model must
  answer only from them and cite the passage ids.
- **Guardrails:** no relevant passage means a refusal without calling the model · invented citation ids
  are discarded · an answer with no valid citation becomes a refusal · when documents disagree, the later
  issue date wins · initials are never expanded into names.

## 3. How it was measured
A test set of **30 questions**: 20 normal, 5 tricky (two documents disagree, a Hinglish question, an
edge case) and 5 that **must be refused** (for example the hostel fee, or "my marks").
Every answer was graded automatically by keywords and its source, **and then read by hand**.

| Version | What changed | Normal | Tricky | Correct refusals | Total |
|---|---|---|---|---|---|
| v1 | first version, top 6 passages | 15/17* | not run | not run | 15/17 |
| v2 | better search, top 10, flash-lite | 19/20 + 1 partial | 5/5 | 5/5 | **29/30** |

\*The free daily quota ran out after Q17. Search on its own (no API cost): **21/25 → 25/25** questions
had the right page in the top 10. Average answer time: 1.5 s.

## 4. What failed, and what I did about it
- **Search missed table pages (v1, Q12 and Q14).** The Sem VII course table ranked #52, so the model
  never saw it and correctly refused, but the student got no answer. The cause was keyword mismatch
  ("courses" vs "course", "core" vs "PC"). Stemming and an abbreviation map moved it to #3.
- **A hallucination that the automatic grader passed (Q16).** The timetable lists a teacher only as
  "SS". The model invented the full name "Prof. Swapnali Salunkhe", which appears in no document.
  The keyword check still passed it, because the correct teacher was also named. I found it only by
  reading every answer. I added a rule (never expand initials unless a document does), and the re-test
  passed. **Lesson: keyword grading gives false passes, so a person must read the answers.**
- **An empty refusal.** While testing the interface, the model once refused with a blank answer.
  The prompt now forbids that, and the code adds a fallback sentence.
- **Not fixed yet:** conflict questions get the right answer but don't always point out the older rule;
  the academic calendar PDF was empty, so date questions are refused. *v3 ideas:* semantic search, and a
  check that compares numbers across sources.

## 5. Responsible use
- **No personal data:** public department documents only; the assistant never asks for personal details.
  The API key stays in `.env`, which is never uploaded.
- **Sources cited:** every answer shows the document name and page, and the passage can be opened.
- **Human approval:** when it can't answer, it drafts an email that the **student** reviews and sends.
  The **Faculty view** shows staff the unanswered questions, so the office decides what to publish.
  The interface says it is unofficial and that decisions should be confirmed with the office.

**Demo video (2 min):** [drive.google.com/file/d/1DvzW2rb6VjafN_BsKr1DXMeVYG8Ia-tI](https://drive.google.com/file/d/1DvzW2rb6VjafN_BsKr1DXMeVYG8Ia-tI/view?usp=sharing)
· **GitHub:** [github.com/Pandeyycodes/aids-campus-faq-agent](https://github.com/Pandeyycodes/aids-campus-faq-agent)
· Full change log: `docs/CHANGELOG.md`
