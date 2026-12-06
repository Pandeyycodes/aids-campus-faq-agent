"""Step 2: find the document chunks most relevant to a question.

Uses BM25 keyword search: fast, free, runs offline, and easy to explain in a viva.

v2 improvements (measured with eval_retrieval.py, see docs/CHANGELOG.md):
  1. Light stemming       - "courses" matches "course", "credits" matches "credit"
  2. Abbreviation mapping - the syllabus tables say "PC", "ESE", "T-1"; students say
                            "core", "end semester exam", "term test"
  3. Number <-> Roman     - "sem 7" matches "Semester VII"
  4. More filler words    - "many", "long", "each" no longer add noise
"""
import json
import re

from rank_bm25 import BM25Plus

import config

STOPWORDS = set("""a an the is are was were be been of to in on for at by with from and or not
what when where which who whom how why do does did can could should would will shall may might
i me my we our you your it its this that these those there their they them as if than then so
about into any all also only per many much long each out get got there here""".split())

# Words that mean the same thing in college documents. Applied to BOTH documents and questions,
# so either form finds the other. Keys and values are already-stemmed tokens.
SYNONYMS = {
    "pc": ["core"], "core": ["pc"],
    "ese": ["end", "semester", "exam"], "exam": ["examination"], "examination": ["exam"],
    "t1": ["test"], "t2": ["test"], "test": ["t1", "t2"],
    "ca": ["continuous", "assessment"],
    "tw": ["term", "work"],
    "dle": ["elective"], "ile": ["elective"],
    "hod": ["head", "department"],
    "ly": ["last", "year", "final"], "final": ["ly"],
    "sem": ["semester"], "semester": ["sem"],
    "credit": ["credits"],
    "marks": ["mark"], "mark": ["marks"],
    "subject": ["course"],
}

# Table pages are hard for keyword search: every syllabus page says "course" and "semester VII".
# The course-list tables are headed "SEMESTER VII TEACHING SCHEME", so those chunks get extra
# index-only words matching how students ask ("courses / subjects in sem 7"). The text sent to
# the model is unchanged.
SCHEME_HEADING = re.compile(r"semester\s*[-–]?\s*([ivx]+)\s+teaching\s+scheme", re.I)


def _index_labels(text: str) -> str:
    m = SCHEME_HEADING.search(text)
    if not m:
        return ""
    n = m.group(1)
    return f" list of courses subjects in semester {n} sem {n} course list subject list" * 2

ROMAN = {"i": "1", "ii": "2", "iii": "3", "iv": "4", "v": "5", "vi": "6", "vii": "7", "viii": "8"}
ROMAN.update({v: k for k, v in list(ROMAN.items())})


def stem(word: str) -> str:
    """Very small English stemmer: enough for plurals and common endings."""
    if len(word) <= 3 or word.isdigit():
        return word
    for suffix, repl in (("ies", "y"), ("sses", "ss"), ("ing", ""), ("ed", ""), ("es", "e"), ("s", "")):
        if word.endswith(suffix) and len(word) - len(suffix) >= 3:
            return word[: -len(suffix)] + repl
    return word


def tokenize(text: str) -> list[str]:
    text = text.lower()
    text = re.sub(r"\bt\s*-\s*([12])\b", r"t\1", text)   # "T-1" / "T - 2" -> t1 / t2
    text = re.sub(r"\bai\s*(?:&|and)\s*ds\b|\baids\b", "ai ds", text)  # "AIDS" / "AI&DS" -> AI-DS
    tokens = []
    for t in re.findall(r"[a-z0-9]+", text):
        if t in STOPWORDS:
            continue
        t = stem(t)
        tokens.append(t)
        tokens.extend(SYNONYMS.get(t, []))
        if t in ROMAN:
            tokens.append(ROMAN[t])
    return tokens


class Retriever:
    def __init__(self):
        if not config.CHUNKS_FILE.exists():
            raise FileNotFoundError("No index yet. Add documents to data/raw and run: python ingest.py")
        with open(config.CHUNKS_FILE, encoding="utf-8") as f:
            self.chunks = [json.loads(line) for line in f if line.strip()]
        # Title is included so "academic calendar" matches the calendar document.
        # BM25Plus keeps word weights positive even with only a few documents (BM25Okapi doesn't).
        docs = [tokenize(c["title"] + " " + c["text"] + _index_labels(c["text"])) for c in self.chunks]
        self.bm25 = BM25Plus(docs)
        self.vocab = [set(d) for d in docs]
        self.by_id = {c["id"]: c for c in self.chunks}

    def search(self, question: str, k: int = config.TOP_K) -> list[dict]:
        q = tokenize(question)
        scores = self.bm25.get_scores(q)
        # only chunks that share at least one real word with the question count as matches
        matching = [i for i in range(len(scores)) if self.vocab[i] & set(q)]
        ranked = sorted(matching, key=lambda i: scores[i], reverse=True)[:k]
        return [{**self.chunks[i], "score": round(float(scores[i]), 3)} for i in ranked]

    def documents(self) -> list[dict]:
        seen = {}
        for c in self.chunks:
            seen.setdefault(c["file"], {"file": c["file"], "title": c["title"],
                                        "issued_date": c["issued_date"], "chunks": 0})
            seen[c["file"]]["chunks"] += 1
        return list(seen.values())
