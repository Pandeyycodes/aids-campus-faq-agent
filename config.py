"""Central settings for the KJSIT AI-DS Student Assistant."""
import os
import socket
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).parent
load_dotenv(ROOT / ".env")

# Some networks (including the dev laptop's) advertise IPv6 but can't actually route it.
# Python then waits forever on the IPv6 address. Trying IPv4 addresses first avoids the hang,
# and IPv6-only networks still work because IPv6 addresses are kept (just moved to the end).
if os.getenv("PREFER_IPV4", "1") == "1":
    _getaddrinfo = socket.getaddrinfo

    def _ipv4_first(*args, **kwargs):
        return sorted(_getaddrinfo(*args, **kwargs), key=lambda a: a[0] != socket.AF_INET)

    socket.getaddrinfo = _ipv4_first

RAW_DIR = ROOT / "data" / "raw"
INDEX_DIR = ROOT / "data" / "index"
CHUNKS_FILE = INDEX_DIR / "chunks.jsonl"
MANIFEST_FILE = ROOT / "data" / "docs_manifest.csv"
LOG_DIR = ROOT / "logs"
UNANSWERED_LOG = LOG_DIR / "unanswered.csv"
QA_LOG = LOG_DIR / "qa_log.csv"

GEMINI_API_KEY = os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
MODEL = os.getenv("GEMINI_MODEL", "gemini-3.5-flash-lite")
TOP_K = int(os.getenv("TOP_K", "10"))
EVAL_DELAY_SECONDS = float(os.getenv("EVAL_DELAY_SECONDS", "7"))

# Chunking: characters per chunk and overlap between neighbouring chunks
CHUNK_SIZE = 1200
CHUNK_OVERLAP = 200

OFFICE_CONTACT = "the AI-DS Department office, KJSIT"
