"""Lab 02, part A: BM25, dense search and RRF, by hand, on the 154 real chunks.

Run from the project root, after `uv run python -m app.ingest`:
    uv run python labs/02_hybrid_by_hand/bm25_rrf.py comp.deshpande "HL-2026-0447 hotline"
    uv run python labs/02_hybrid_by_hand/bm25_rrf.py comp.bose "HL-2026-0447 hotline"
"""

import json
import math
import re
import sys
from collections import Counter, defaultdict
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[2]))

from sentence_transformers import SentenceTransformer  # noqa: E402

from app.access import can_see  # noqa: E402
from app.config import CHUNKS_PATH, EMBED_MODEL  # noqa: E402
from app.users import get_user  # noqa: E402

STOP_WORDS = {"a", "an", "and", "are", "by", "for", "in", "is", "it", "of", "on", "or", "the", "to", "what", "with"}
K1 = 1.2  # how fast repeats of a word stop adding points
B = 0.75  # how much a long chunk is penalised
RRF_K = 60


def tokenize(text: str) -> list[str]:
    # Like Qdrant/bm25, this cuts on every non-letter: HL-2026-0447 gives hl, 2026, 0447.
    return [word for word in re.findall(r"[a-z0-9]+", text.lower()) if word not in STOP_WORDS]


class BM25Index:
    def __init__(self, texts: list[str]) -> None:
        self.word_counts = [Counter(tokenize(text)) for text in texts]
        self.lengths = [sum(counts.values()) for counts in self.word_counts]
        self.average_length = sum(self.lengths) / len(self.lengths)
        self.inverted_index: dict[str, list[int]] = defaultdict(list)
        for chunk_id, counts in enumerate(self.word_counts):
            for word in counts:
                self.inverted_index[word].append(chunk_id)

    def idf(self, word: str) -> float:
        total = len(self.word_counts)
        containing = len(self.inverted_index.get(word, []))
        return math.log(1 + (total - containing + 0.5) / (containing + 0.5))

    def score(self, query_words: set[str], chunk_id: int) -> float:
        counts = self.word_counts[chunk_id]
        length_ratio = self.lengths[chunk_id] / self.average_length
        total = 0.0
        for word in query_words:
            repeats = counts[word]
            if repeats:
                saturated = repeats * (K1 + 1) / (repeats + K1 * (1 - B + B * length_ratio))
                total += self.idf(word) * saturated
        return total

    def search(self, question: str, allowed: set[int], k: int) -> list[int]:
        query_words = set(tokenize(question))
        candidates = {chunk_id for word in query_words for chunk_id in self.inverted_index.get(word, [])}
        # The filter runs before scoring: a forbidden chunk is never scored.
        candidates &= allowed
        return sorted(candidates, key=lambda chunk_id: self.score(query_words, chunk_id), reverse=True)[:k]


def dense_search(question: str, model: SentenceTransformer, vectors, allowed: set[int], k: int) -> list[int]:
    query_vector = model.encode([question], normalize_embeddings=True)[0]
    similarities = vectors @ query_vector  # cosine, because every vector has length 1
    return sorted(allowed, key=lambda chunk_id: similarities[chunk_id], reverse=True)[:k]


def rrf(*rankings: list[int]) -> list[int]:
    fused: dict[int, float] = defaultdict(float)
    for ranking in rankings:
        for rank, chunk_id in enumerate(ranking, start=1):
            fused[chunk_id] += 1 / (RRF_K + rank)
    return sorted(fused, key=fused.get, reverse=True)


def main() -> None:
    username, question = sys.argv[1], sys.argv[2]
    user = get_user(username)
    chunks = [json.loads(line) for line in CHUNKS_PATH.open()]
    allowed = {i for i, chunk in enumerate(chunks) if can_see(user, chunk["metadata"])}
    print(f"{username} may see {len(allowed)} of {len(chunks)} chunks\n")

    bm25 = BM25Index([chunk["page_content"] for chunk in chunks])
    print("Question words and their rarity (IDF):")
    for word in tokenize(question):
        print(f"  {word:14} in {len(bm25.inverted_index.get(word, [])):3} chunks   idf {bm25.idf(word):.2f}")

    model = SentenceTransformer(EMBED_MODEL)
    vectors = model.encode([chunk["page_content"] for chunk in chunks], normalize_embeddings=True)

    k = 10
    dense = dense_search(question, model, vectors, allowed, k)
    sparse = bm25.search(question, allowed, k)
    hybrid = rrf(dense, sparse)[:k]

    for name, ranking in [("Dense", dense), ("BM25", sparse), ("Hybrid (RRF)", hybrid)]:
        print(f"\n{name}, top 3:")
        for rank, chunk_id in enumerate(ranking[:3], start=1):
            meta = chunks[chunk_id]["metadata"]
            print(f"  {rank}. {meta['source_document']} [{meta['matter_id']}] / {meta['section_title']}")


if __name__ == "__main__":
    main()
