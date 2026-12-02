"""The reranker orders the candidates and keeps the RERANK_TOP_N best."""

import pytest
from langchain_core.documents import Document

from app.config import RERANK_TOP_N
from app.rerank import rerank, rerank_top
from tests.test_qdrant_access import _collection_loaded

LIABILITY = Document(
    page_content="12. Limitation of Liability\n12.2 The cap in Clause 12.1 does not apply to fraud, "
    "wilful misconduct, breach of Clause 7 (Confidentiality) or the indemnity in Clause 11.1.",
    metadata={"source_document": "Vendor_MSA_Template.pdf"},
)
GOVERNING_LAW = Document(
    page_content="6. Governing Law\nThis Agreement is governed by the laws of India. The courts at Mumbai "
    "have exclusive jurisdiction.",
    metadata={"source_document": "NDA_Clause_Library.md"},
)
TRADEMARKS = Document(
    page_content="1. Veridian's Registered Marks\nVERIDIAN (word), classes 1, 5, 35, TM-4851122, renewed 14 March 2026.",
    metadata={"source_document": "Trademark_and_Brand_Protection_Guide.pdf"},
)


def test_rerank_puts_the_chunk_that_answers_first() -> None:
    ranked = rerank("Does the liability cap apply to fraud?", [TRADEMARKS, GOVERNING_LAW, LIABILITY])

    assert ranked[0][0] is LIABILITY
    assert [score for _, score in ranked] == sorted((score for _, score in ranked), reverse=True)


def test_rerank_top_keeps_only_the_best_few() -> None:
    documents = [TRADEMARKS, GOVERNING_LAW, LIABILITY, TRADEMARKS, GOVERNING_LAW]

    assert len(rerank_top("Does the liability cap apply to fraud?", documents)) == RERANK_TOP_N


def test_rerank_of_no_candidate_is_empty() -> None:
    assert rerank("anything", []) == []


@pytest.mark.skipif(not _collection_loaded(), reason="Qdrant collection not loaded")
@pytest.mark.parametrize(
    ("username", "question", "expected_first"),
    [
        ("adv.rao", "Summarise the Falcon due diligence", "Project_Falcon_Due_Diligence_Memo.pdf"),
        ("comp.deshpande", "What is complaint HL-2026-0447 about?", "Project_Harbor_Investigation_Interim_Report.pdf"),
        ("gc.sharma", "TM-4851123", "Trademark_and_Brand_Protection_Guide.pdf"),
    ],
)
def test_retrieve_context_brings_the_answer_first(username: str, question: str, expected_first: str) -> None:
    from app.retrieval import retrieve_context
    from app.users import get_user

    context = retrieve_context(question, get_user(username))

    assert len(context) == RERANK_TOP_N
    assert context[0][0].metadata["source_document"] == expected_first
