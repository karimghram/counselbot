"""Rerank the hybrid candidates with a cross-encoder.

The scores only compare the chunks of one question. eval/results.md shows that
no fixed score separates "the answer exists" from "nothing relevant", so the
answer step decides that, not a threshold here.
"""

from functools import cache

from langchain_core.documents import Document
from sentence_transformers import CrossEncoder

from app.config import RERANK_MODEL, RERANK_TOP_N


@cache
def cross_encoder() -> CrossEncoder:
    return CrossEncoder(RERANK_MODEL)


def rerank(question: str, documents: list[Document]) -> list[tuple[Document, float]]:
    """Score each document against the question, read together, best first."""
    if not documents:
        return []
    scores = cross_encoder().predict([(question, doc.page_content) for doc in documents])
    return sorted(zip(documents, map(float, scores)), key=lambda pair: pair[1], reverse=True)


def rerank_top(question: str, documents: list[Document]) -> list[tuple[Document, float]]:
    """The RERANK_TOP_N best documents: the only ones that reach the LLM."""
    return rerank(question, documents)[:RERANK_TOP_N]
