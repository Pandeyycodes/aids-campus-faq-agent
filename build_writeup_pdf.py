"""Turn docs/WRITEUP.md into docs/WRITEUP.pdf (uses Microsoft Edge's built-in print to PDF).

Run:  python build_writeup_pdf.py      (run it again every time you edit WRITEUP.md)
"""
import subprocess
from pathlib import Path

import markdown

ROOT = Path(__file__).parent
SRC = ROOT / "docs" / "WRITEUP.md"
HTML = ROOT / "docs" / "_writeup.html"
PDF = ROOT / "docs" / "WRITEUP.pdf"
EDGE = Path(r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe")

CSS = """
@page { size: A4; margin: 11mm 14mm; }
body { font-family: 'Segoe UI', Arial, sans-serif; font-size: 9.3pt; line-height: 1.33; color: #1F2328; }
h1 { font-size: 17pt; color: #8C1D2F; margin: 0 0 2px; }
h1 + p { color: #666; margin-top: 0; font-size: 9pt; }
h2 { font-size: 11.5pt; color: #8C1D2F; border-bottom: 1px solid #e3d3d6; padding-bottom: 2px;
     margin: 8px 0 3px; }
p, ul { margin: 3px 0; }
ul { padding-left: 18px; }
li { margin: 1.5px 0; }
table { border-collapse: collapse; width: 100%; margin: 5px 0; font-size: 9pt; }
th, td { border: 1px solid #d9d4d0; padding: 3px 6px; text-align: left; }
th { background: #F6F4F2; }
code { font-family: Consolas, monospace; font-size: 8.8pt; background: #F6F4F2; padding: 0 3px; }
"""


def main():
    body = markdown.markdown(SRC.read_text(encoding="utf-8"), extensions=["tables"])
    HTML.write_text(f"<!DOCTYPE html><html><head><meta charset='utf-8'><style>{CSS}</style></head>"
                    f"<body>{body}</body></html>", encoding="utf-8")
    subprocess.run([str(EDGE), "--headless", "--disable-gpu", "--no-pdf-header-footer",
                    f"--print-to-pdf={PDF}", HTML.resolve().as_uri()], check=True, timeout=60)
    HTML.unlink()
    print(f"Saved {PDF}")


if __name__ == "__main__":
    main()
