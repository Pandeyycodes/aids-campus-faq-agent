"""The web app.   Run:  streamlit run app.py"""
import contextlib
import csv
import html
import io
import re
import subprocess
import sys

import pandas as pd
import streamlit as st

import config

st.set_page_config(page_title="KJSIT AI-DS Student Assistant", layout="wide")

MAROON = "#8C1D2F"

st.markdown(f"""
<style>
  .block-container {{ padding-top: 3rem; max-width: 1100px; }}
  .app-header {{ background: {MAROON}; color: #fff; padding: 22px 28px; border-radius: 10px; margin-bottom: 18px; }}
  .app-header h1 {{ color: #fff; font-size: 1.75rem; margin: 0 0 4px 0; padding: 0; font-weight: 700; }}
  .app-header p {{ color: #F3E6E8; margin: 0; font-size: 0.95rem; }}
  .label {{ display: inline-block; font-size: 0.72rem; font-weight: 700; letter-spacing: .04em;
            text-transform: uppercase; padding: 3px 9px; border-radius: 4px; margin-bottom: 8px; }}
  .label-ok {{ background: #E7F4EC; color: #1E6B43; }}
  .label-no {{ background: #FDF3E1; color: #8A5A00; }}
  .label-err {{ background: #EEF0F2; color: #4A5560; }}
  .conflict {{ border-left: 4px solid #B42318; background: #FEF3F2; padding: 10px 14px; border-radius: 6px;
               margin: 10px 0; font-size: 0.93rem; }}
  .conflict b {{ color: #B42318; }}
  .chips {{ margin: 6px 0 4px 0; }}
  .chip {{ display: inline-block; border: 1px solid #D9D2CC; background: #FAF8F6; border-radius: 999px;
           padding: 3px 11px; margin: 0 6px 6px 0; font-size: 0.8rem; color: #3A3F45; }}
  .chip span {{ color: {MAROON}; font-weight: 600; }}
  .passage {{ font-size: 0.86rem; line-height: 1.55; color: #30363D; white-space: pre-wrap; }}
  .passage mark {{ background: #FFE8A3; padding: 0 2px; border-radius: 2px; }}
  .muted {{ color: #6B7280; font-size: 0.85rem; }}
  .step {{ margin: 0 0 8px 0; font-size: 0.88rem; }}
  .step b {{ color: {MAROON}; }}
  .big-number {{ font-size: 1.9rem; font-weight: 700; color: {MAROON}; line-height: 1.15; white-space: nowrap; }}
  .stat-card {{ border: 1px solid #E5E0DB; border-radius: 10px; padding: 14px 16px; background: #fff; }}
  .stat-card .muted {{ margin-top: 4px; }}
  div[class*="st-key-ans-"] {{ border: 1px solid #E5E0DB; border-radius: 10px; padding: 14px 16px; }}
  div[class*="st-key-ans-ok"] {{ border-left: 4px solid #1E6B43; }}
  div[class*="st-key-ans-no"] {{ border-left: 4px solid #C08400; }}
  div[class*="st-key-ans-err"] {{ border-left: 4px solid #8A949E; }}
  .stButton button {{ border-radius: 999px; font-size: 0.85rem; }}
</style>
""", unsafe_allow_html=True)

# (button label, full question)
EXAMPLES = [
    ("Internship duration", "How long is the Sem VIII internship?"),
    ("Sem VII hall tickets", "When are hall tickets distributed for Sem VII?"),
    ("Elective-III options", "What are the Elective-III options in Sem VII?"),
    ("Hostel fee", "What is the hostel fee for 2026-27?"),
]


@st.cache_resource
def get_assistant():
    from assistant import DepartmentAssistant
    return DepartmentAssistant()


@st.cache_resource
def get_retriever():
    from retriever import Retriever
    return Retriever()


# ---------- helpers ----------

def highlight(text: str, question: str) -> str:
    """Escape the passage and mark the words that also appear in the question."""
    from retriever import STOPWORDS
    words = {w for w in re.findall(r"[a-zA-Z0-9%]+", question.lower()) if len(w) > 2 and w not in STOPWORDS}
    safe = html.escape(" ".join(text.split()))
    if not words:
        return safe
    pattern = re.compile(r"\b(" + "|".join(re.escape(w) for w in sorted(words, key=len, reverse=True)) + r")\w*",
                         re.IGNORECASE)
    return pattern.sub(lambda m: f"<mark>{m.group(0)}</mark>", safe)


def short_title(title: str) -> str:
    return title.split("(")[0].replace("KJSIT ", "").strip()


def render_answer(r: dict, idx: int):
    if r["answerable"]:
        kind, label = "ok", "Answered from documents"
    elif r["status"] in ("quota", "error"):
        kind, label = "err", "AI service unavailable - showing relevant passages"
    else:
        kind, label = "no", "Not found in the documents"

    with st.container(key=f"ans-{kind}-{idx}"):
        st.markdown(f'<div class="label label-{kind}">{label}</div>', unsafe_allow_html=True)
        st.markdown(r["answer"])

        if r["conflict_note"]:
            st.markdown(f'<div class="conflict"><b>Documents disagree.</b> {html.escape(r["conflict_note"])}</div>',
                        unsafe_allow_html=True)

        if r["sources"]:
            chips = "".join(
                f'<div class="chip"><span>{html.escape(short_title(s["title"]))}</span> &middot; page {s["page"]}</div>'
                for s in r["sources"])
            st.markdown(f'<div class="muted">Sources</div><div class="chips">{chips}</div>', unsafe_allow_html=True)
            with st.expander("Show the source passages"):
                for s in r["sources"]:
                    dated = f" &middot; issued {s['issued_date']}" if s.get("issued_date") else ""
                    st.markdown(f"**{html.escape(s['title'])}** &middot; page {s['page']}{dated}",
                                unsafe_allow_html=True)
                    st.markdown(f'<div class="passage">{highlight(s["text"], r["question"])}</div>',
                                unsafe_allow_html=True)
                    st.divider()

        if r["escalation_email"]:
            with st.expander("Draft email to the department office"):
                st.code(r["escalation_email"], language=None)
                st.caption("Nothing is sent automatically. Review, fill in your details and send it yourself.")


def latest_results():
    files = sorted((config.ROOT / "eval").glob("results_*.csv"))
    runs = []
    for f in files:
        rows = list(csv.DictReader(open(f, encoding="utf-8")))
        if not rows:
            continue
        summary = f.with_name(f.name.replace("results_", "summary_").replace(".csv", ".md"))
        model = ""
        if summary.exists():
            m = re.search(r"Model: `([^`]+)`", summary.read_text(encoding="utf-8"))
            model = m.group(1) if m else ""
        runs.append((f, model, rows))
    return runs


def verdict(row: dict) -> str:
    v = (row.get("manual_verdict") or row["verdict"]).strip().upper()
    return "PARTIAL" if v.startswith("PARTIAL") else ("PASS" if v.startswith("PASS") else "FAIL")


@st.cache_data(show_spinner=False)
def retrieval_score():
    import eval_retrieval
    with contextlib.redirect_stdout(io.StringIO()):
        return eval_retrieval.main()


# ---------- layout ----------

st.markdown("""
<div class="app-header">
  <h1>KJSIT AI-DS Student Assistant</h1>
  <p>Answers only from official department documents, with the page for every answer.
     An unofficial student project - always confirm official decisions with the department office.</p>
</div>
""", unsafe_allow_html=True)

with st.sidebar:
    st.markdown("### About")
    st.markdown('<div class="muted">A grounded question-answering assistant for AI-DS students at '
                'K J Somaiya Institute of Technology.</div>', unsafe_allow_html=True)
    if config.CHUNKS_FILE.exists():
        docs = get_retriever().documents()
        c1, c2 = st.columns(2)
        c1.metric("Documents", len(docs))
        c2.metric("Passages", sum(d["chunks"] for d in docs))
    st.markdown("### How it works")
    for i, step in enumerate([
        "Your question is matched against official PDFs (keyword search, runs locally).",
        "The 10 most relevant passages are sent to the AI model.",
        "It may answer only from those passages and must cite them.",
        "If the answer isn't there, it says so and drafts an email to the office.",
    ], 1):
        st.markdown(f'<div class="step"><b>{i}.</b> {step}</div>', unsafe_allow_html=True)
    st.markdown("### Model")
    st.markdown(f'<div class="muted">{config.MODEL} &middot; top {config.TOP_K} passages</div>',
                unsafe_allow_html=True)
    st.markdown("### Privacy")
    st.markdown('<div class="muted">Only public documents are loaded. Do not type personal details '
                '(roll number, marks, phone) into questions.</div>', unsafe_allow_html=True)

tab_ask, tab_results, tab_docs, tab_faculty = st.tabs(
    ["Ask a question", "Evaluation results", "Documents", "Faculty view"])

with tab_ask:
    try:
        assistant = get_assistant()
    except Exception as e:  # missing key or missing index
        st.error(str(e))
        st.stop()

    if "history" not in st.session_state:
        st.session_state.history = []

    st.markdown('<div class="muted">Try one of these</div>', unsafe_allow_html=True)
    for row_start in range(0, len(EXAMPLES), 2):
        for col, (label, q) in zip(st.columns(2), EXAMPLES[row_start:row_start + 2]):
            if col.button(label, help=q, use_container_width=True):
                st.session_state.pending = q

    for i, item in enumerate(st.session_state.history):
        with st.chat_message("user"):
            st.markdown(item["question"])
        with st.chat_message("assistant"):
            render_answer(item, i)

    typed = st.chat_input("Ask about attendance, exams, syllabus, internships, placements...")
    question = typed or st.session_state.pop("pending", None)
    if question:
        with st.chat_message("user"):
            st.markdown(question)
        with st.chat_message("assistant"):
            with st.spinner("Searching the department documents..."):
                result = assistant.ask(question)
            render_answer(result, len(st.session_state.history))
        st.session_state.history.append(result)

with tab_results:
    runs = latest_results()
    if not runs:
        st.info("No evaluation run yet. Run: python run_eval.py")
    else:
        f, model, rows = runs[-1]
        counts = {"PASS": 0, "PARTIAL": 0, "FAIL": 0}
        for r in rows:
            counts[verdict(r)] += 1
        refusals = [r for r in rows if r["type"] == "unanswerable"]
        hits, total = retrieval_score()
        avg = sum(float(r["seconds"]) for r in rows) / len(rows)

        st.markdown("#### Latest evaluation")
        st.markdown(f'<div class="muted">{len(rows)} test questions written from the documents, '
                    f'every answer checked by hand &middot; model {model}</div>', unsafe_allow_html=True)
        st.write("")
        cards = [
            (f"{counts['PASS']}/{len(rows)}", "fully correct",
             f"{counts['PARTIAL']} partial, {counts['FAIL']} wrong"),
            (f"{sum(verdict(r) == 'PASS' for r in refusals)}/{len(refusals)}", "correct refusals",
             "said 'not in the documents' instead of guessing"),
            (f"{hits}/{total}", "search hit rate", f"answer page found in the top {config.TOP_K}"),
            (f"{avg:.1f}s", "average answer time", "including search and AI"),
        ]
        for row_start in (0, 2):
            for col, (big, title, sub) in zip(st.columns(2), cards[row_start:row_start + 2]):
                col.markdown(f'<div class="stat-card"><div class="big-number">{big}</div><b>{title}</b>'
                             f'<div class="muted">{sub}</div></div>', unsafe_allow_html=True)
            st.write("")

        st.write("")
        st.markdown("#### By question type")
        by_type = []
        for t, name in [("answerable", "Answerable"), ("tricky", "Tricky (conflicts, two documents, Hinglish)"),
                        ("unanswerable", "Should refuse")]:
            sub = [r for r in rows if r["type"] == t]
            by_type.append({"Question type": name, "Correct": sum(verdict(r) == "PASS" for r in sub),
                            "Partial": sum(verdict(r) == "PARTIAL" for r in sub),
                            "Wrong": sum(verdict(r) == "FAIL" for r in sub), "Total": len(sub)})
        st.dataframe(pd.DataFrame(by_type), hide_index=True, use_container_width=True)

        st.markdown("#### Version history")
        hist = []
        for i, (rf, m, rr) in enumerate(runs, 1):
            hist.append({"Run": rf.stem.replace("results_", ""), "Model": m, "Questions run": len(rr),
                         "Correct": sum(verdict(r) == "PASS" for r in rr)})
        st.dataframe(pd.DataFrame(hist), hide_index=True, use_container_width=True)
        st.caption("The first run stopped at the free daily quota. Details of every change: docs/CHANGELOG.md")

        st.markdown("#### Every question")
        table = pd.DataFrame([{"ID": r["id"], "Type": r["type"], "Question": r["question"],
                               "Result": verdict(r), "Reviewer note": r.get("manual_verdict", ""),
                               "Sources cited": r["cited_sources"]} for r in rows])
        st.dataframe(table, hide_index=True, use_container_width=True, height=420)

with tab_docs:
    st.markdown("#### Documents the assistant knows")
    if config.CHUNKS_FILE.exists():
        docs = pd.DataFrame(get_retriever().documents()).rename(
            columns={"title": "Title", "issued_date": "Issued", "chunks": "Passages", "file": "File"})
        st.dataframe(docs[["Title", "Issued", "Passages", "File"]], hide_index=True, use_container_width=True)
    else:
        st.info("No index yet. Put PDFs in data/raw and click Rebuild.")
    if st.button("Rebuild index from data/raw"):
        out = subprocess.run([sys.executable, str(config.ROOT / "ingest.py")],
                             capture_output=True, text=True, cwd=config.ROOT)
        st.code(out.stdout + out.stderr)
        get_assistant.clear()
        get_retriever.clear()

with tab_faculty:
    st.markdown("#### What students asked")
    st.markdown('<div class="muted">Questions the assistant could not answer show what information is '
                'missing from the department\'s documents.</div>', unsafe_allow_html=True)
    if config.QA_LOG.exists():
        log = pd.read_csv(config.QA_LOG)
        answered = int(log["answerable"].astype(str).eq("True").sum())
        c1, c2, c3 = st.columns(3)
        c1.metric("Questions asked", len(log))
        c2.metric("Answered with a source", answered)
        c3.metric("Not in the documents", len(log) - answered)
    if config.UNANSWERED_LOG.exists():
        df = pd.read_csv(config.UNANSWERED_LOG)
        df["time"] = pd.to_datetime(df["time"]).dt.strftime("%d %b %Y, %H:%M")
        df["status"] = df["status"].map({"ok": "Not in documents", "no_match": "No matching document",
                                         "unsupported": "Not enough evidence", "quota": "AI quota used up",
                                         "error": "AI error"}).fillna(df["status"])
        st.dataframe(df.sort_values("time", ascending=False).rename(
            columns={"time": "Time", "question": "Question", "status": "Reason"}),
            hide_index=True, use_container_width=True)
    else:
        st.info("No unanswered questions yet.")
