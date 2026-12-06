"""Step 4: measure the assistant on your test set.

Run:   python run_eval.py                    # all questions
       python run_eval.py --start Q15        # continue from Q15 (e.g. after hitting the daily quota)
       python run_eval.py --limit 5          # quick check on the first 5

Reads eval/test_questions.csv and writes eval/results_<time>.csv plus eval/summary_<time>.md.

How each row is graded
  type = unanswerable      -> PASS if the assistant refused
  type = answerable/tricky -> PASS if it answered, every keyword in must_contain (a;b = both,
                              x|y = either) appears in the
                              answer, and (if given) expected_source_file is among the cited files.
                              Rows with an empty must_contain are marked MANUAL: read them yourself
                              and fill the manual_verdict column in the results file.
Keyword checks are rough. Always skim the results by hand before you quote numbers.
"""
import argparse
import csv
import time
from datetime import datetime

import config
from assistant import DepartmentAssistant

EVAL_DIR = config.ROOT / "eval"


def grade(row: dict, r: dict) -> tuple[str, str]:
    if row["type"].strip().lower() == "unanswerable":
        return ("PASS", "correctly refused") if not r["answerable"] else ("FAIL", "answered when it should refuse")

    if not r["answerable"]:
        return "FAIL", f"refused ({r['status']})"
    notes = []
    # "a;b" = must contain a AND b.  "x|y" = either x OR y is fine (e.g. "hod|head of department")
    keywords = [k.strip().lower() for k in row.get("must_contain", "").split(";") if k.strip()]
    text = (r["answer"] + " " + r["conflict_note"]).lower()
    missing = [k for k in keywords if not any(alt.strip() in text for alt in k.split("|"))]
    if missing:
        notes.append("missing: " + ", ".join(missing))
    expected_src = row.get("expected_source_file", "").strip()
    cited_files = {s["file"] for s in r["sources"]}
    if expected_src and expected_src not in cited_files:
        notes.append(f"wrong source (cited {', '.join(sorted(cited_files)) or 'none'})")
    if notes:
        return "FAIL", "; ".join(notes)
    if not keywords:
        return "MANUAL", "no keywords given - check by hand"
    return "PASS", "ok"


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--file", default=str(EVAL_DIR / "test_questions.csv"))
    ap.add_argument("--start", help="question id to start from, e.g. Q15")
    ap.add_argument("--limit", type=int)
    args = ap.parse_args()

    with open(args.file, newline="", encoding="utf-8") as f:
        rows = [r for r in csv.DictReader(f) if r.get("question", "").strip()]
    if args.start:
        ids = [r["id"] for r in rows]
        rows = rows[ids.index(args.start):]
    if args.limit:
        rows = rows[: args.limit]

    bot = DepartmentAssistant()
    stamp = datetime.now().strftime("%Y%m%d_%H%M")
    out_path = EVAL_DIR / f"results_{stamp}.csv"
    fields = ["id", "type", "question", "expected_answer", "verdict", "reason", "answerable",
              "status", "answer", "cited_sources", "conflict_note", "seconds", "manual_verdict"]
    results = []

    with open(out_path, "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        w.writeheader()
        for i, row in enumerate(rows, 1):
            t0 = time.time()
            r = bot.ask(row["question"], log=False)
            secs = round(time.time() - t0, 1)
            if r["status"] in ("quota", "error"):
                # Not the assistant's fault - don't record it as a FAIL, just stop here.
                print(f"\nStopped at {row['id']}: Gemini {'free quota reached' if r['status'] == 'quota' else 'error'}."
                      f" Resume later with:\n  python run_eval.py --start {row['id']}")
                break
            verdict, reason = grade(row, r)
            rec = {"id": row["id"], "type": row["type"], "question": row["question"],
                   "expected_answer": row.get("expected_answer", ""), "verdict": verdict,
                   "reason": reason, "answerable": r["answerable"], "status": r["status"],
                   "answer": r["answer"],
                   "cited_sources": "; ".join(f"{s['file']} p.{s['page']}" for s in r["sources"]),
                   "conflict_note": r["conflict_note"], "seconds": secs, "manual_verdict": ""}
            w.writerow(rec)
            f.flush()
            results.append(rec)
            print(f"[{i}/{len(rows)}] {row['id']} {verdict:6} {row['question'][:60]}  ({reason})")

            time.sleep(config.EVAL_DELAY_SECONDS)

    write_summary(results, out_path, stamp)


def write_summary(results, out_path, stamp):
    def count(pred):
        return sum(1 for r in results if pred(r))

    lines = [f"# Evaluation summary ({stamp})", "", f"Model: `{config.MODEL}` · top_k={config.TOP_K} · "
             f"chunk={config.CHUNK_SIZE}/{config.CHUNK_OVERLAP}", "",
             "| Question type | Pass | Fail | Manual | Total |", "|---|---|---|---|---|"]
    for t in ["answerable", "tricky", "unanswerable"]:
        sub = [r for r in results if r["type"].strip().lower() == t]
        if sub:
            lines.append(f"| {t} | {sum(r['verdict']=='PASS' for r in sub)} | "
                         f"{sum(r['verdict']=='FAIL' for r in sub)} | "
                         f"{sum(r['verdict']=='MANUAL' for r in sub)} | {len(sub)} |")
    lines += ["", f"**Overall: {count(lambda r: r['verdict']=='PASS')} / {len(results)} passed**",
              f"Average response time: {sum(r['seconds'] for r in results)/max(len(results),1):.1f}s", "",
              "## Failures", ""]
    lines += [f"- **{r['id']}** {r['question']} - {r['reason']}" for r in results if r["verdict"] == "FAIL"] or ["- none"]
    summary_path = out_path.with_name(f"summary_{stamp}.md")
    summary_path.write_text("\n".join(lines), encoding="utf-8")
    print("\n" + "\n".join(lines[:12]))
    print(f"\nFull results: {out_path}\nSummary:      {summary_path}")


if __name__ == "__main__":
    main()
