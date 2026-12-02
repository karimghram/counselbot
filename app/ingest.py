"""Parse, chunk and index every document of the manifest.

Run it once before the demo:  uv run python -m app.ingest

It writes the chunks to data/processed/chunks.jsonl (read by the labs) and
recreates the Qdrant collection with a dense and a BM25 vector per chunk.
"""

import json
from collections import Counter
from functools import cache

from docling.chunking import HybridChunker
from docling.document_converter import DocumentConverter
from docling_core.transforms.chunker.tokenizer.huggingface import HuggingFaceTokenizer
from docling_core.types.doc import DocItemLabel
from langchain_core.documents import Document
from langchain_qdrant import QdrantVectorStore, RetrievalMode
from qdrant_client import models

from app.config import (
    CHUNK_MAX_TOKENS,
    CHUNKS_PATH,
    DATASET_DIR,
    EMBED_MODEL,
    MANIFEST_PATH,
    QDRANT_COLLECTION,
    QDRANT_URL,
)
from app.retrieval import dense_embeddings, sparse_embeddings

FILTERED_FIELDS = ["metadata.collection", "metadata.access_roles", "metadata.matter_id"]


def load_manifest() -> list[dict]:
    return json.loads(MANIFEST_PATH.read_text())


@cache
def _converter() -> DocumentConverter:
    # Building a converter loads the layout and table models, which takes seconds.
    return DocumentConverter()


def parse_document(entry: dict):
    """Convert one file (PDF or Markdown) into a DoclingDocument."""
    return _converter().convert(DATASET_DIR / entry["path"]).document


@cache
def _chunker() -> HybridChunker:
    # The chunker counts tokens with the embedding model's own tokenizer, so a
    # chunk that fits the limit here also fits the model.
    tokenizer = HuggingFaceTokenizer.from_pretrained(EMBED_MODEL, max_tokens=CHUNK_MAX_TOKENS)
    return HybridChunker(tokenizer=tokenizer, merge_peers=True)


HEADING_LABELS = {DocItemLabel.SECTION_HEADER, DocItemLabel.TITLE}


def _chunk_type(chunk) -> str:
    labels = {item.label for item in chunk.meta.doc_items}
    if DocItemLabel.TABLE in labels:
        return "table"
    if DocItemLabel.CODE in labels:
        return "code"
    if labels <= HEADING_LABELS:
        return "heading"
    return "text"


def chunk_document(dl_doc, entry: dict) -> list[Document]:
    """Split a DoclingDocument into LangChain Documents with the full metadata."""
    chunker = _chunker()
    documents = []
    for chunk in chunker.chunk(dl_doc=dl_doc):
        headings = chunk.meta.headings or []
        documents.append(
            Document(
                page_content=chunker.contextualize(chunk=chunk),
                metadata={
                    "source_document": entry["source_document"],
                    "collection": entry["collection"],
                    "access_roles": list(entry["access_roles"]),
                    "matter_id": entry["matter_id"],
                    "section_title": headings[-1] if headings else entry["source_document"],
                    "chunk_type": _chunk_type(chunk),
                },
            )
        )
    return documents


def save_chunks(chunks: list[Document]) -> None:
    CHUNKS_PATH.parent.mkdir(parents=True, exist_ok=True)
    with CHUNKS_PATH.open("w") as f:
        for chunk in chunks:
            f.write(json.dumps({"page_content": chunk.page_content, "metadata": chunk.metadata}) + "\n")


def load_chunks() -> list[Document]:
    with CHUNKS_PATH.open() as f:
        return [Document(**json.loads(line)) for line in f]


def index_chunks(chunks: list[Document]) -> None:
    store = QdrantVectorStore.from_documents(
        chunks,
        embedding=dense_embeddings(),
        sparse_embedding=sparse_embeddings(),
        retrieval_mode=RetrievalMode.HYBRID,
        url=QDRANT_URL,
        collection_name=QDRANT_COLLECTION,
        force_recreate=True,
        # The Qdrant/bm25 model sends every query word with weight 1. Qdrant adds
        # the rarity of each word (IDF) only when the collection asks for it.
        sparse_vector_params={"modifier": models.Modifier.IDF},
    )
    for field in FILTERED_FIELDS:
        store.client.create_payload_index(
            QDRANT_COLLECTION, field_name=field, field_schema=models.PayloadSchemaType.KEYWORD
        )


def main() -> None:
    all_chunks: list[Document] = []
    for entry in load_manifest():
        dl_doc = parse_document(entry)
        chunks = chunk_document(dl_doc, entry)
        print(f"{entry['source_document']:52} {len(chunks):4} chunks")
        all_chunks.extend(chunks)

    save_chunks(all_chunks)
    index_chunks(all_chunks)
    print(f"\nTotal: {len(all_chunks)} chunks, saved to {CHUNKS_PATH.name} and indexed in Qdrant")
    print("By chunk_type:", Counter(c.metadata["chunk_type"] for c in all_chunks))
    print("By matter_id: ", Counter(c.metadata["matter_id"] for c in all_chunks))


if __name__ == "__main__":
    main()
