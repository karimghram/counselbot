import os
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DATASET_DIR = ROOT / "data" / "veridian_legal_dataset"
MANIFEST_PATH = DATASET_DIR / "manifest.json"
USERS_PATH = DATASET_DIR / "users_seed.json"
DB_PATH = DATASET_DIR / "veridian_legal.db"
CHUNKS_PATH = ROOT / "data" / "processed" / "chunks.jsonl"

QDRANT_URL = os.getenv("QDRANT_URL", "http://localhost:6333")
QDRANT_COLLECTION = "counselbot"

EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
SPARSE_MODEL = "Qdrant/bm25"
RERANK_MODEL = "cross-encoder/ms-marco-MiniLM-L-6-v2"
GROQ_MODEL = os.getenv("GROQ_MODEL", "openai/gpt-oss-20b")

# all-MiniLM-L6-v2 truncates its input at 256 tokens, and the heading that
# contextualize() adds also counts, so a chunk must stay well under that limit.
CHUNK_MAX_TOKENS = 128

RETRIEVE_K = 10
RERANK_TOP_N = 3

ALL_MATTERS = "*"
NO_MATTER = "NONE"

ROLE_COLLECTIONS: dict[str, list[str]] = {
    "corporate_counsel": ["general", "contracts", "ip"],
    "litigation_counsel": ["general", "litigation", "ip"],
    "compliance_officer": ["general", "compliance"],
    "paralegal": ["general", "contracts"],
    "general_counsel": ["general", "contracts", "litigation", "compliance", "ip"],
}
