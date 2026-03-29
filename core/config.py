import os
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parent.parent
DATABASE_PATH = os.getenv("DATABASE_PATH", str(BASE_DIR / "ollix.db"))

DEMO_ADMIN_PASSWORD = os.getenv("DEMO_ADMIN_PASSWORD", "admin123")
DEMO_TEACHER_PASSWORD = os.getenv("DEMO_TEACHER_PASSWORD", "teacher123")
DEMO_STUDENT_PASSWORD = os.getenv("DEMO_STUDENT_PASSWORD", "student123")

# --- Local Ollama / RAG (no cloud) -------------------------------------------------

OLLAMA_BASE_URL = os.getenv("OLLAMA_BASE_URL", "http://localhost:11434").rstrip("/")
OLLAMA_CHAT_MODEL = os.getenv("OLLAMA_CHAT_MODEL", "llama3.2:1b")
OLLAMA_EMBED_MODEL = os.getenv("OLLAMA_EMBED_MODEL", "nomic-embed-text:latest")

LOCAL_ONLY = os.getenv("LOCAL_ONLY", "true").lower() in ("1", "true", "yes")

MAX_DOCUMENT_SIZE_MB = int(os.getenv("MAX_DOCUMENT_SIZE_MB", "20"))
RAG_TOP_K = int(os.getenv("RAG_TOP_K", "5"))
CHUNK_SIZE = int(os.getenv("CHUNK_SIZE", "1000"))
CHUNK_OVERLAP = int(os.getenv("CHUNK_OVERLAP", "200"))

ALLOW_EXAM_SOLUTIONS = os.getenv("ALLOW_EXAM_SOLUTIONS", "false").lower() in ("1", "true", "yes")
ALLOW_DIRECT_ANSWERS = os.getenv("ALLOW_DIRECT_ANSWERS", "false").lower() in ("1", "true", "yes")

OLLAMA_REQUEST_TIMEOUT_SEC = int(os.getenv("OLLAMA_REQUEST_TIMEOUT_SEC", "120"))
CHAT_HISTORY_MESSAGE_LIMIT = int(os.getenv("CHAT_HISTORY_MESSAGE_LIMIT", "24"))
