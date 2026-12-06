"""Search-only scorecard: does search put the page with the answer in front of the model?

Run:  python eval_retrieval.py            (free - no Gemini calls, takes ~2 seconds)

Uses the expected_pages column in eval/test_questions.csv:
    file:page|file:page   -> any one of these pages is enough
    a ; b                 -> both a and b must be found (conflict / two-document questions)

Reports hit@k (answer page among the top-k chunks sent to Gemini) and the rank of the best hit.
If search misses the page, Gemini can't answer, so fix search first, then spend quota on run_eval.py.
"""
import csv
import sys

import config
from retriever import Retriever


def best_rank(hits, options):
    want = {(f, int(p)) for f, p in (o.rsplit(":", 1) for o in options)}
    ranks = [i + 1 for i, h in enumerate(hits) if (h["file"], h["page"]) in want]
    return min(ranks) if ranks else None


def main(k=config.TOP_K):
    r = Retriever()
    rows = [row for row in csv.DictReader(open(config.ROOT / "eval" / "test_questions.csv", encoding="utf-8"))
            if row.get("expected_pages", "").strip()]
    hits_total = 0
    for row in rows:
        results = r.search(row["question"], k=50)
        groups = [g.split("|") for g in row["expected_pages"].split(";")]
        ranks = [best_rank(results, g) for g in groups]
        ok = all(x is not None and x <= k for x in ranks)
        hits_total += ok
        shown = ", ".join(str(x) if x else ">50" for x in ranks)
        print(f"{row['id']} {'HIT ' if ok else 'MISS'} rank {shown:10} {row['question'][:65]}")
    print(f"\nhit@{k}: {hits_total}/{len(rows)} questions have every needed page in the top {k}")
    return hits_total, len(rows)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    main()
