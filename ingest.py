"""Step 1: read every document in data/raw and split it into searchable chunks.

Run:  python ingest.py

Supported files: .pdf, .txt, .md
Each chunk remembers which document and page it came from, so every answer can cite it.
Document titles and dates come from data/docs_manifest.csv (optional but recommended).
"""
import csv
import json
import re
import sys

from pypdf import PdfReader

import config


def load_manifest() -> dict:
    """filename -> {title, issued_date, category, semester}"""
    manifest = {}
    if config.MANIFEST_FILE.exists():
        with open(config.MANIFEST_FILE, newline="", encoding="utf-8") as f:
            for row in csv.DictReader(f):
                manifest[row["filename"].strip()] = {k: (v or "").strip() for k, v in row.items()}
    return manifest


def clean(text: str) -> str:
    text = text.replace(" ", " ")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def read_pages(path) -> list[tuple[int, str]]:
    """Return [(page_number, text), ...]. Text files count as one page."""
    if path.suffix.lower() == ".pdf":
        reader = PdfReader(str(path))
        return [(i + 1, clean(p.extract_text() or "")) for i, p in enumerate(reader.pages)]
    return [(1, clean(path.read_text(encoding="utf-8", errors="ignore")))]


def split(text: str, size: int, overlap: int) -> list[str]:
    """Split text into overlapping pieces, preferring to break at paragraph or sentence ends."""
    if len(text) <= size:
        return [text] if text else []
    pieces, start = [], 0
    while start < len(text):
        end = min(start + size, len(text))
        if end < len(text):
            window = text[start:end]
            cut = max(window.rfind("\n\n"), window.rfind(". "), window.rfind("\n"))
            if cut > size * 0.5:
                end = start + cut + 1
        pieces.append(text[start:end].strip())
        if end >= len(text):
            break
        start = max(end - overlap, start + 1)
    return [p for p in pieces if p]


def main():
    files = sorted(p for p in config.RAW_DIR.iterdir()
                   if p.suffix.lower() in {".pdf", ".txt", ".md"})
    if not files:
        print(f"No documents found in {config.RAW_DIR}. See DOCUMENTS_NEEDED.md.")
        sys.exit(1)

    manifest = load_manifest()
    config.INDEX_DIR.mkdir(parents=True, exist_ok=True)
    n_chunks, empty_pages, missing_meta = 0, [], []

    with open(config.CHUNKS_FILE, "w", encoding="utf-8") as out:
        for path in files:
            meta = manifest.get(path.name)
            if meta is None:
                missing_meta.append(path.name)
                meta = {}
            title = meta.get("title") or path.stem.replace("_", " ")
            for page, text in read_pages(path):
                if len(text) < 30:
                    empty_pages.append(f"{path.name} p.{page}")
                    continue
                for piece in split(text, config.CHUNK_SIZE, config.CHUNK_OVERLAP):
                    n_chunks += 1
                    out.write(json.dumps({
                        "id": f"C{n_chunks}",
                        "file": path.name,
                        "title": title,
                        "page": page,
                        "issued_date": meta.get("issued_date", ""),
                        "category": meta.get("category", ""),
                        "semester": meta.get("semester", ""),
                        "text": piece,
                    }, ensure_ascii=False) + "\n")
            print(f"  indexed {path.name}")

    print(f"\nDone: {len(files)} documents -> {n_chunks} chunks -> {config.CHUNKS_FILE}")
    if empty_pages:
        print(f"\nWARNING: {len(empty_pages)} pages had no readable text (probably scanned images).")
        print("  Run OCR on these PDFs or type the important parts into a .txt file:")
        for p in empty_pages[:15]:
            print("   -", p)
    if missing_meta:
        print("\nTIP: add these files to data/docs_manifest.csv (title + issued date) "
              "so answers show proper titles and the assistant can tell newer rules from older ones:")
        for name in missing_meta:
            print("   -", name)


if __name__ == "__main__":
    main()
