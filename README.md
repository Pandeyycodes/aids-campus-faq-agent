# KJSIT AI-DS Student Assistant

An assistant that answers student questions **only** from official KJSIT and AI-DS department documents, cites the
page for every answer, and says *"I don't know"* (with a draft email to the office) when the
documents don't cover the question.

Built for the *Campus FAQ agent* exercise: grounding, retrieval and refusal behaviour.

| | |
|---|---|
| **Demo video (2 min)** | [Watch on Google Drive](https://drive.google.com/file/d/1DvzW2rb6VjafN_BsKr1DXMeVYG8Ia-tI/view?usp=sharing) |
| **Write-up (1 page)** | [docs/WRITEUP.pdf](docs/WRITEUP.pdf) |
| **Test set and results** | [eval/test_questions.csv](eval/test_questions.csv) · [eval/results_20261206_1458.csv](eval/results_20261206_1458.csv) (see `manual_verdict`) |
| **What failed and what changed** | [docs/CHANGELOG.md](docs/CHANGELOG.md) |
| **Results** | 29/30 fully correct · 5/5 correct refusals · search finds the right page for 25/25 |

## How it works

```
data/raw/*.pdf ──ingest.py──> chunks (doc, page, date) ──retriever.py (BM25)──> top 10 passages
                                                                          │
student question ─────────────────────────────────────────────────────────┤
                                                                          ▼
                                     assistant.py ── Gemini (free tier), JSON output ──> answer
                                        │  guardrails: refuse if no passages, verify cited ids,
                                        │  no citation = no answer, draft email on refusal
                                        ▼
                                     app.py (Streamlit UI)   run_eval.py (30-question test set)
```

| File | What it does |
|---|---|
| `ingest.py` | Reads PDFs/text, splits them into ~1200-character chunks that remember document + page + issue date |
| `retriever.py` | BM25 keyword search to find the most relevant chunks |
| `assistant.py` | Sends the question and passages to Gemini, enforces the guardrails, logs questions |
| `app.py` | Web UI: ask questions, see sources, draft emails, faculty view of unanswered questions |
| `run_eval.py` | Runs the test set and writes a results CSV and a summary |
| `eval_retrieval.py` | Free search-only scorecard: is the answer page in the top 10? (no Gemini calls) |
| `check_setup.py` | Checks your API key and lists the models you can use |

## Setup (Windows, about 10 minutes)

```powershell
cd kjsit-dept-assistant
python -m venv .venv                      # already done once; skip if .venv exists
.venv\Scripts\Activate.ps1                # run this every time you open a new terminal
python -m pip install -r requirements.txt
copy .env.example .env
```
(The project has its own `.venv` because the newest Streamlit needs a newer `starlette` than other
tools on this laptop. If PowerShell blocks `Activate.ps1`, run
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` once.)

1. Get a free API key at https://aistudio.google.com/apikey and paste it into `.env`.
2. `python check_setup.py`: confirms the key works and lists the available models.
3. Put documents in `data/raw/` (see **DOCUMENTS_NEEDED.md**) and fill `data/docs_manifest.csv`.
4. `python ingest.py`
5. `streamlit run app.py`
6. Fill in `eval/test_questions.csv`, then `python run_eval.py`.

Quick test without the UI: `python assistant.py What is the minimum attendance required?`

## Free-tier notes
- Gemini's free tier has per-minute and per-day request limits, and Google changes them. Check the
  current numbers in AI Studio.
- `run_eval.py` waits `EVAL_DELAY_SECONDS` between questions. If the daily quota runs out, it stops and
  tells you how to resume (`--start Q17`).
- When the quota is hit in the app, it shows the most relevant passages instead of failing.
- Free-tier prompts may be used by Google to improve its products. That's another reason to load
  **only public documents** and never personal data.

## Responsible use
- Only public department documents. No student names, roll numbers or marks.
- Every answer cites document and page. Answers without a valid citation are blocked.
- The assistant refuses rather than guesses, and refused questions are logged for faculty.
- Nothing is sent automatically. Escalation emails are drafts the student reviews and sends.
- The UI tells students to confirm official decisions with the department.

## Ideas for v2 (to try and measure)
- Add embedding search (hybrid with BM25) and compare eval scores.
- A deadline extractor: pull every date from circulars into an "upcoming deadlines" list.
- Answers in Marathi or Hindi.
- Split documents by semester so Sem 5 and Sem 7 rules don't get mixed.

See `docs/CHANGELOG.md` for v1 → v2 results and `docs/WRITEUP_TEMPLATE.md` for the one-page write-up.
