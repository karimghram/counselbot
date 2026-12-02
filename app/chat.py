"""The /chat logic: route the question, check the role, then answer with RAG or SQL.

Every decision about access uses the User that the token gives. The question
can claim any role or matter; nothing here reads identity from it.
"""

import logging
from typing import Literal

from pydantic import BaseModel

from app.answer import answer_from_chunks
from app.config import ALL_MATTERS, ROLE_COLLECTIONS
from app.retrieval import retrieve_context
from app.router import route
from app.sql_rag import CANNOT_ANSWER, sql_rag_chain
from app.users import User

# Registers each role may query with SQL RAG. A role that is not here has none.
ROLE_REGISTERS: dict[str, tuple[str, ...]] = {
    "general_counsel": ("contracts", "cases"),
    "corporate_counsel": ("contracts",),
}
REGISTER_NAMES = {"contracts": "the contract register", "cases": "the litigation case register"}

# The same text for "nothing relevant" and for a matter wall, so that a wall
# looks exactly like a document that does not exist.
NOTHING_FOUND = "I couldn't find anything relevant in the documents you are authorised to access."

logger = logging.getLogger(__name__)


class Source(BaseModel):
    source_document: str
    section_title: str
    collection: str


class ChatResponse(BaseModel):
    answer: str
    sources: list[Source]
    retrieval_type: Literal["hybrid_rag", "sql_rag"]
    role: str
    access_status: Literal["ok", "role_restricted", "no_accessible_results"]


def _role_label(role: str) -> str:
    return role.replace("_", " ")


def _join(words: list[str]) -> str:
    return words[0] if len(words) == 1 else f"{', '.join(words[:-1])} and {words[-1]}"


def _collections_restricted(user: User, targets: list[str]) -> str:
    allowed = ROLE_COLLECTIONS[user.role]
    blocked = [c for c in targets if c not in allowed]
    return (
        f"As a {_role_label(user.role)}, you don't have access to {_join(blocked)} documents. "
        f"I can only answer questions from the {_join(allowed)} collections."
    )


def _registers_restricted(user: User, targets: list[str]) -> str:
    allowed = ROLE_REGISTERS.get(user.role, ())
    blocked = [REGISTER_NAMES[r] for r in targets if r not in allowed]
    message = f"As a {_role_label(user.role)}, you don't have access to {_join(blocked)}."
    documents = f"the {_join(ROLE_COLLECTIONS[user.role])} documents"
    if allowed:
        return message + f" I can only query {_join([REGISTER_NAMES[r] for r in allowed])} and answer from {documents}."
    return message + f" I can only answer questions from {documents}."


def _response(user: User, answer: str, retrieval_type: str, access_status: str, sources=()) -> ChatResponse:
    return ChatResponse(
        answer=answer, sources=list(sources), retrieval_type=retrieval_type, role=user.role, access_status=access_status
    )


def _sql_answer(question: str, user: User, registers: list[str]) -> ChatResponse:
    allowed = ROLE_REGISTERS.get(user.role, ())
    if any(register not in allowed for register in registers):
        return _response(user, _registers_restricted(user, registers), "sql_rag", "role_restricted")
    # Show the LLM every register the role may query, not only the routed ones:
    # the SQL step can then still answer when the router picked too few.
    allowed_matters = [ALL_MATTERS] if ALL_MATTERS in user.matters else list(user.matters)
    answer = sql_rag_chain(question, allowed_matters, views=allowed)
    status = "no_accessible_results" if answer == CANNOT_ANSWER else "ok"
    return _response(user, answer, "sql_rag", status)


def _document_answer(question: str, user: User, collections: list[str]) -> ChatResponse:
    allowed = ROLE_COLLECTIONS[user.role]
    # Refuse only when no targeted collection is open to the role. A question
    # that spans an allowed and a blocked collection gets the allowed part.
    if collections and not any(c in allowed for c in collections):
        return _response(user, _collections_restricted(user, collections), "hybrid_rag", "role_restricted")
    chunks = [doc for doc, _ in retrieve_context(question, user)]
    answer = answer_from_chunks(question, chunks) if chunks else None
    if answer is None:
        return _response(user, NOTHING_FOUND, "hybrid_rag", "no_accessible_results")
    # One source per chunk, in prompt order, so that the answer's [n] is sources[n - 1].
    sources = [
        Source(
            source_document=doc.metadata["source_document"],
            section_title=doc.metadata["section_title"],
            collection=doc.metadata["collection"],
        )
        for doc in chunks
    ]
    return _response(user, answer, "hybrid_rag", "ok", sources)


def answer_question(question: str, user: User) -> ChatResponse:
    question_route = route(question)
    logger.info("%s asked %r, route %s", user.username, question, question_route)
    if question_route.registers:
        return _sql_answer(question, user, question_route.registers)
    return _document_answer(question, user, question_route.collections)
