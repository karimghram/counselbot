"""The one Groq chat model that every LLM step of CounselBot uses."""

from functools import cache

from langchain_groq import ChatGroq

from app.config import GROQ_MODEL


@cache
def chat_model() -> ChatGroq:
    # temperature 0: the same question gives the same route, SQL and answer.
    return ChatGroq(model=GROQ_MODEL, temperature=0, reasoning_format="parsed", max_retries=2)
