"""Step 3: answer a question using ONLY the retrieved department documents.

Guardrails (mention these in your write-up):
  1. No relevant passages found        -> refuse without calling the model (saves quota, can't hallucinate)
  2. Model told to answer only from the given passages and to say so when it can't
  3. Every cited chunk id is checked; ids the model invents are thrown away
  4. "Answerable" answers with zero valid citations are downgraded to a refusal
  5. Refusals come with a draft email to the office that the STUDENT reviews and sends
"""
import csv
import time
from datetime import datetime

from google import genai
from google.genai import errors, types
from pydantic import BaseModel, Field

import config
from retriever import Retriever

SYSTEM_PROMPT = f"""You are the KJSIT AI-DS (Artificial Intelligence and Data Science) Student Assistant. You answer student
questions about rules, deadlines, syllabus, exams, attendance and department notices.

Rules you must follow:
- Use ONLY the numbered passages given with the question. Do not use outside knowledge, even if you
  think you know the answer. Mumbai University and KJSIT rules change, so guessing is worse than refusing.
- If the passages do not clearly contain the answer, set answerable=false, leave source_ids empty, and
  put one friendly sentence in `answer` (never leave it empty), e.g. "The department documents I have don't mention the
  hostel fee." Never say "passages" or "provided text" to the student. Never guess dates, numbers, fees or percentages.
- If answerable, keep the answer short (2-5 sentences or a short list) and in plain English a first-year
  student understands. Quote exact numbers and dates as written in the passage.
- source_ids: list every passage id (like "C12") that supports your answer. Only ids shown to you.
- conflict_note: if two passages disagree (for example an old and a new circular), say which says what,
  and prefer the one with the later issued date. Otherwise an empty string.
- escalation_email: if answerable=false, write a short polite email (subject line + 3-5 lines) that the
  student could send to {config.OFFICE_CONTACT} asking this question. Leave placeholders like
  [Your Name], [Roll No.], [Class]. Otherwise an empty string.
- Never include or ask for personal data beyond those placeholders.
- Never expand initials, short forms or abbreviations (like "SS" or "PK") into full names or
  meanings unless a passage states that expansion. If a passage only gives initials, report the initials
  and say the full name isn't listed.
"""


class ModelAnswer(BaseModel):
    answerable: bool = Field(description="True only if the passages clearly contain the answer")
    answer: str
    source_ids: list[str]
    conflict_note: str
    escalation_email: str


def _format_passages(chunks: list[dict]) -> str:
    blocks = []
    for c in chunks:
        dated = f", issued {c['issued_date']}" if c.get("issued_date") else ""
        blocks.append(f"[{c['id']}] {c['title']}{dated}, page {c['page']}\n{c['text']}")
    return "\n\n---\n\n".join(blocks)


def _append_csv(path, row: dict):
    path.parent.mkdir(parents=True, exist_ok=True)
    new = not path.exists()
    with open(path, "a", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=list(row.keys()))
        if new:
            w.writeheader()
        w.writerow(row)


def _fallback_email(question: str) -> str:
    return (f"Subject: Query regarding department information\n\n"
            f"Dear Sir/Madam,\n\nI could not find the answer to the following question in the "
            f"department documents: \"{question}\". Could you please guide me?\n\n"
            f"Thank you,\n[Your Name], [Roll No.], [Class]")


class DepartmentAssistant:
    def __init__(self):
        if not config.GEMINI_API_KEY:
            raise RuntimeError("GEMINI_API_KEY is not set. Copy .env.example to .env and add your key.")
        self.client = genai.Client(api_key=config.GEMINI_API_KEY)
        self.retriever = Retriever()

    def _call_model(self, question: str, passages: list[dict]) -> ModelAnswer:
        prompt = (f"PASSAGES FROM DEPARTMENT DOCUMENTS:\n\n{_format_passages(passages)}\n\n"
                  f"=====\nSTUDENT QUESTION: {question}")
        cfg = types.GenerateContentConfig(
            system_instruction=SYSTEM_PROMPT,
            response_mime_type="application/json",
            response_schema=ModelAnswer,
        )
        for attempt in range(3):
            try:
                resp = self.client.models.generate_content(model=config.MODEL, contents=prompt, config=cfg)
                if resp.parsed is not None:
                    return resp.parsed
                return ModelAnswer.model_validate_json(resp.text)
            except errors.ClientError as e:
                # 429 = free-tier rate limit. Wait and retry a couple of times, then give up.
                if e.code == 429 and attempt < 2:
                    time.sleep(20 * (attempt + 1))
                    continue
                raise
            except errors.ServerError:
                if attempt < 2:
                    time.sleep(5)
                    continue
                raise
        raise RuntimeError("unreachable")

    def ask(self, question: str, log: bool = True) -> dict:
        """log=False is used by run_eval.py so test runs don't appear in the Faculty view."""
        question = question.strip()
        passages = self.retriever.search(question)
        result = {"question": question, "status": "ok", "answerable": False, "answer": "",
                  "sources": [], "conflict_note": "", "escalation_email": "",
                  "retrieved": passages, "model": config.MODEL}

        if not passages:
            result.update(status="no_match",
                          answer="I couldn't find anything about this in the department documents.",
                          escalation_email=_fallback_email(question))
        else:
            try:
                out = self._call_model(question, passages)
            except errors.APIError as e:
                quota = getattr(e, "code", None) == 429
                result.update(
                    status="quota" if quota else "error",
                    answer=("The free Gemini quota is used up for now. Here are the most relevant "
                            "passages instead; please read them directly." if quota else
                            f"The AI service returned an error ({getattr(e, 'code', '?')}). "
                            "Showing the most relevant passages instead."),
                    sources=passages[:3])
                if log:
                    self._log(result)
                return result

            valid = {p["id"]: p for p in passages}
            cited = [valid[i] for i in dict.fromkeys(out.source_ids) if i in valid]
            # overlapping chunks can come from the same page: show each page once
            seen = set()
            cited = [c for c in cited if (c["file"], c["page"]) not in seen and not seen.add((c["file"], c["page"]))]
            result.update(answerable=out.answerable, answer=out.answer, sources=cited,
                          conflict_note=out.conflict_note, escalation_email=out.escalation_email)

            # Guardrail 4: an "answer" with no real citation is not trusted.
            if out.answerable and not cited:
                result.update(status="unsupported", answerable=False,
                              answer="I found related text but couldn't point to a passage that "
                                     "clearly answers this, so I won't guess.",
                              escalation_email=out.escalation_email or _fallback_email(question))
            # The model sometimes refuses with an empty answer: always give the student a sentence.
            if not result["answerable"] and not result["answer"].strip():
                result["answer"] = ("The department documents I have don't cover this. "
                                    "Please check with the department office.")
            if not result["answerable"] and not result["escalation_email"]:
                result["escalation_email"] = _fallback_email(question)

        if log:
            self._log(result)
        return result

    def _log(self, r: dict):
        row = {"time": datetime.now().isoformat(timespec="seconds"), "question": r["question"],
               "status": r["status"], "answerable": r["answerable"],
               "sources": "; ".join(f"{s['file']} p.{s['page']}" for s in r["sources"])}
        _append_csv(config.QA_LOG, row)
        if not r["answerable"]:
            _append_csv(config.UNANSWERED_LOG, {k: row[k] for k in ("time", "question", "status")})


if __name__ == "__main__":
    import sys
    q = " ".join(sys.argv[1:]) or "What is the minimum attendance required?"
    r = DepartmentAssistant().ask(q)
    print(f"\nQ: {q}\nStatus: {r['status']} | answerable: {r['answerable']}\n\n{r['answer']}\n")
    for s in r["sources"]:
        print(f"  source: {s['title']} (page {s['page']})")
    if r["conflict_note"]:
        print("\nConflict:", r["conflict_note"])
    if r["escalation_email"]:
        print("\nDraft email:\n" + r["escalation_email"])
