"""The access rule, checked against Qdrant itself.

Needs Qdrant running with the collection loaded:
    docker compose up -d && uv run python -m app.ingest
"""

import pytest
from langchain_qdrant import RetrievalMode
from qdrant_client import QdrantClient

from app.access import can_see
from app.config import NO_MATTER, QDRANT_COLLECTION, QDRANT_URL
from app.retrieval import search
from app.users import get_user
from tests.test_access_matrix import EXPECTED


def _collection_loaded() -> bool:
    try:
        return QdrantClient(url=QDRANT_URL, timeout=2).collection_exists(QDRANT_COLLECTION)
    except Exception:
        return False


pytestmark = pytest.mark.skipif(not _collection_loaded(), reason="Qdrant collection not loaded")

# More than the 154 chunks, so a filtered dense search returns every chunk the user may see.
EVERY_CHUNK = 500

# Words from all four matter documents, so that BM25 has a reason to reach each of them.
BAIT_QUESTION = (
    "Project Falcon due diligence Aurelia; Project Harbor hotline HL-2026-0447 Kestrel; "
    "Meridian arbitration strategy; NovaGen patent dispute IN 512345"
)


@pytest.mark.parametrize("username", sorted(EXPECTED))
@pytest.mark.parametrize("mode", [RetrievalMode.DENSE, RetrievalMode.SPARSE, RetrievalMode.HYBRID])
def test_qdrant_returns_only_chunks_the_user_may_see(username: str, mode: RetrievalMode) -> None:
    user = get_user(username)
    results = search(BAIT_QUESTION, user, k=EVERY_CHUNK, mode=mode)

    assert results
    leaks = [doc.metadata["source_document"] for doc, _ in results if not can_see(user, doc.metadata)]
    assert leaks == []


@pytest.mark.parametrize("username", sorted(EXPECTED))
def test_qdrant_reaches_exactly_the_matter_documents_of_the_oracle(username: str) -> None:
    user = get_user(username)
    results = search(BAIT_QUESTION, user, k=EVERY_CHUNK, mode=RetrievalMode.DENSE)

    matter_documents = {
        doc.metadata["source_document"] for doc, _ in results if doc.metadata["matter_id"] != NO_MATTER
    }
    assert matter_documents == EXPECTED[username]
