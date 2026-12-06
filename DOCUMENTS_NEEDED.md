# Documents to collect

Put the files in `data/raw/` (PDF, .txt or .md), then run `python ingest.py`.

**Rule: only public documents.** Nothing with student names, roll numbers, marks, phone numbers or
email addresses. If a circular has a student list on the last page, delete that page or copy only
the notice text into a `.txt` file.

## Must have (the core 6)

| # | Document | Where to get it | What questions it answers |
|---|---|---|---|
| 1 | **Academic Calendar 2026-27** (odd + even semester) | KJSIT website / notice board / class WhatsApp group | Semester start and end, IA dates, holidays, vacations |
| 2 | **Mumbai University IT syllabus** for your semesters (Sem 3-8, NEP 2020 / R-2019 "C-scheme") | mu.ac.in syllabus section, or KJSIT IT dept page | Subjects, modules, credits, lab hours, electives |
| 3 | **Examination rules**: passing criteria, grading (SGPA/CGPA), revaluation / photocopy | MU exam circulars, KJSIT exam cell notices | Passing marks, grading scale, revaluation process |
| 4 | **ATKT / promotion rules** | MU ordinance / KJSIT exam cell | "How many KTs can I carry?" |
| 5 | **Attendance policy** | Student handbook / college rules notice | Minimum attendance, medical leave, defaulter list rules |
| 6 | **Student handbook / code of conduct** | Given at admission, or the college website | Dress code, ID card, lab rules, bonafide certificate, etc. |

## Good to have (makes it more useful)

| # | Document | Why |
|---|---|---|
| 7 | Internship policy and internship circulars | Deadlines, report format, number of weeks |
| 8 | Mini project / major project guidelines | Groups, evaluation, report format |
| 9 | Honours / minor degree rules | Students often ask this |
| 10 | Lab timetables (the current semester) | "When is the DBMS lab for TE-A?" (only if it's public) |
| 11 | Recent department notices (last 2-3 months) | Freshness, and **conflict testing** |
| 12 | An **old and a revised version of the same circular** | Lets you demonstrate the "documents disagree" feature (test question Q22) |

## After adding files

1. Add one line per file to `data/docs_manifest.csv`:
   ```
   filename,title,issued_date,category,semester
   academic_calendar_2026-27.pdf,Academic Calendar 2026-27,2026-07-01,calendar,all
   ```
   The `issued_date` is what lets the assistant prefer a newer rule over an older one.
   Delete the two `EXAMPLE_...` lines.
2. Run `python ingest.py`. If it warns about pages with **no readable text**, the PDF is a scanned
   image. Either OCR it (for example Google Drive: right-click > Open with Google Docs), or type the
   important part into a `.txt` file.
3. Open `eval/test_questions.csv` and, for each question, fill `expected_answer`, a few
   `must_contain` keywords separated by `;` (for example `75%`), and `expected_source_file`. Change any
   question your documents don't cover into one they do.

## Tips
- 6-12 good documents beat 50 random ones. Fewer, cleaner documents give better answers.
- Rename files clearly: `mu_it_syllabus_sem5_sem6.pdf`, not `scan0012.pdf`.
- Keep the downloaded originals untouched in a separate folder, so you can show where each one came from.
