"""Search Qdrant for the chunks a user may see.

Try it:  uv run python -m app.retrieval comp.bose "What is complaint HL-2026-0447 about?"
         uv run python -m app.retrieval adv.rao "patent IN 512345" sparse
"""

import sys
from functools import cache

from langchain_core.documents import Document
from langchain_huggingface import HuggingFaceEmbeddings
from langchain_qdrant import FastEmbedSparse, QdrantVectorStore, RetrievalMode

from app.access import build_qdrant_filter
from app.config import EMBED_MODEL, QDRANT_COLLECTION, QDRANT_URL, RETRIEVE_K, SPARSE_MODEL
from app.rerank import rerank_top
from app.users import User, get_user


@cache
def dense_embeddings() -> HuggingFaceEmbeddings:
    return HuggingFaceEmbeddings(
        model_name=EMBED_MODEL,
        model_kwargs={"device": "cpu"},
        encode_kwargs={"normalize_embeddings": True},
    )


@cache
def sparse_embeddings() -> FastEmbedSparse:
    return FastEmbedSparse(model_name=SPARSE_MODEL)


@cache
def vector_store(mode: RetrievalMode) -> QdrantVectorStore:
    return QdrantVectorStore.from_existing_collection(
        collection_name=QDRANT_COLLECTION,
        url=QDRANT_URL,
        embedding=dense_embeddings(),
        sparse_embedding=sparse_embeddings(),
        retrieval_mode=mode,
    )


def search(
    question: str, user: User, k: int = RETRIEVE_K, mode: RetrievalMode = RetrievalMode.HYBRID
) -> list[tuple[Document, float]]:
    """Return the k best chunks among those the user may see.

    The filter travels with the query, so Qdrant applies it inside every
    search branch: a chunk the user may not see never leaves the database.
    """
    return vector_store(mode).similarity_search_with_score(
        question, k=k, filter=build_qdrant_filter(user)
    )


def retrieve_context(question: str, user: User) -> list[tuple[Document, float]]:
    """Hybrid search for RETRIEVE_K candidates, then keep the RERANK_TOP_N best."""
    candidates = [doc for doc, _ in search(question, user, k=RETRIEVE_K)]
    return rerank_top(question, candidates)


def main() -> None:
    username, question = sys.argv[1], sys.argv[2]
    mode = RetrievalMode(sys.argv[3]) if len(sys.argv) > 3 else RetrievalMode.HYBRID
    user = get_user(username)
    print(f"{user.username} ({user.role}, matters {list(user.matters)}), {mode.value} search:\n")
    for rank, (doc, score) in enumerate(search(question, user, k=5, mode=mode), start=1):
        meta = doc.metadata
        print(f"{rank}. {score:.4f}  {meta['source_document']}  [{meta['matter_id']}]")
        print(f"   {meta['section_title']}")


if __name__ == "__main__":
    main()
