"""The CounselBot HTTP API.

Run it:  uv run uvicorn app.api:app --reload --port 8000
Docs:    http://localhost:8000/docs
"""

import logging
import os

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, ConfigDict, Field

from app.auth import InvalidToken, create_token, read_token
from app.chat import ChatResponse, answer_question
from app.config import ROLE_COLLECTIONS
from app.users import User, authenticate

logging.basicConfig(level=logging.INFO, format="%(levelname)s %(name)s: %(message)s")

app = FastAPI(title="CounselBot")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[os.getenv("WEB_ORIGIN", "http://localhost:3000")],
    allow_methods=["GET", "POST"],
    allow_headers=["Authorization", "Content-Type"],
)
bearer = HTTPBearer(auto_error=False)


class LoginRequest(BaseModel):
    username: str
    password: str


class LoginResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ChatRequest(BaseModel):
    # extra="forbid": a body that also sends "role" or "matters" gets a 422,
    # so the client cannot even try to state its own identity.
    model_config = ConfigDict(extra="forbid")

    question: str = Field(min_length=1, max_length=2000)


class MeResponse(BaseModel):
    username: str
    display_name: str
    role: str
    collections: list[str]
    matters: list[str]


def current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer)) -> User:
    if credentials is None:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Missing token.", headers={"WWW-Authenticate": "Bearer"})
    try:
        return read_token(credentials.credentials)
    except InvalidToken:
        raise HTTPException(
            status.HTTP_401_UNAUTHORIZED, "Invalid or expired token.", headers={"WWW-Authenticate": "Bearer"}
        ) from None


@app.post("/login")
def login(body: LoginRequest) -> LoginResponse:
    user = authenticate(body.username, body.password)
    if user is None:
        # One message for a wrong user and a wrong password: no hint which one exists.
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "Wrong username or password.")
    return LoginResponse(access_token=create_token(user))


@app.post("/chat")
def chat(body: ChatRequest, user: User = Depends(current_user)) -> ChatResponse:
    return answer_question(body.question, user)


@app.get("/me")
def me(user: User = Depends(current_user)) -> MeResponse:
    return MeResponse(
        username=user.username,
        display_name=user.display_name,
        role=user.role,
        collections=ROLE_COLLECTIONS[user.role],
        matters=list(user.matters),
    )


@app.get("/collections/{role}")
def collections(role: str) -> list[str]:
    if role not in ROLE_COLLECTIONS:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "Unknown role.")
    return ROLE_COLLECTIONS[role]


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}
