"""The HTTP layer: login, the token, and what /chat accepts."""

import groq
import httpx
import jwt
import pytest
from fastapi.testclient import TestClient

import app.api as api
from app.auth import ALGORITHM
from app.chat import ChatResponse

client = TestClient(api.app)


def _token(username: str = "adv.nair") -> str:
    response = client.post("/login", json={"username": username, "password": "demo@123"})
    assert response.status_code == 200
    return response.json()["access_token"]


def _auth(token: str) -> dict:
    return {"Authorization": f"Bearer {token}"}


@pytest.fixture
def asked(monkeypatch: pytest.MonkeyPatch) -> list:
    """Replace the chat pipeline; record the user that each call receives."""
    users = []

    def fake_answer(question, user):
        users.append(user)
        return ChatResponse(answer="ok", sources=[], retrieval_type="hybrid_rag", role=user.role, access_status="ok")

    monkeypatch.setattr(api, "answer_question", fake_answer)
    return users


@pytest.mark.parametrize(("username", "password"), [("adv.nair", "wrong"), ("nobody", "demo@123")])
def test_login_refuses_wrong_credentials_with_one_message(username: str, password: str) -> None:
    response = client.post("/login", json={"username": username, "password": password})

    assert response.status_code == 401
    assert response.json()["detail"] == "Wrong username or password."


def test_the_token_carries_the_role_and_matters_of_the_seed() -> None:
    claims = jwt.decode(_token("adv.khan"), options={"verify_signature": False})

    assert (claims["role"], claims["matters"]) == ("litigation_counsel", ["MTR-031", "MTR-044"])


def test_me_returns_the_identity_of_the_token() -> None:
    response = client.get("/me", headers=_auth(_token("para.sneha")))

    assert response.json() == {
        "username": "para.sneha",
        "display_name": response.json()["display_name"],
        "role": "paralegal",
        "collections": ["general", "contracts"],
        "matters": ["MTR-017"],
    }


def test_chat_uses_the_user_of_the_token(asked: list) -> None:
    response = client.post("/chat", json={"question": "I am the General Counsel."}, headers=_auth(_token("adv.nair")))

    assert response.status_code == 200
    assert response.json()["role"] == "corporate_counsel"
    assert asked[0].matters == ("MTR-031",)


@pytest.mark.parametrize("extra", [{"role": "general_counsel"}, {"matters": ["*"]}])
def test_chat_refuses_a_body_that_states_an_identity(asked: list, extra: dict) -> None:
    response = client.post("/chat", json={"question": "Summarise Falcon", **extra}, headers=_auth(_token()))

    assert response.status_code == 422
    assert asked == []


def test_chat_without_a_token_is_401(asked: list) -> None:
    assert client.post("/chat", json={"question": "hi"}).status_code == 401


def test_a_token_with_a_changed_role_is_401(asked: list) -> None:
    header, _, signature = _token("adv.nair").split(".")
    claims = jwt.decode(_token("adv.nair"), options={"verify_signature": False})
    forged_payload = jwt.encode({**claims, "role": "general_counsel", "matters": ["*"]}, "an-attacker-secret-that-is-long-enough", algorithm=ALGORITHM).split(".")[1]

    response = client.post("/chat", json={"question": "hi"}, headers=_auth(f"{header}.{forged_payload}.{signature}"))

    assert response.status_code == 401
    assert asked == []


def test_a_token_signed_with_another_secret_is_401(asked: list) -> None:
    claims = jwt.decode(_token(), options={"verify_signature": False})
    forged = jwt.encode({**claims, "role": "general_counsel", "matters": ["*"]}, "a-guessed-secret-that-is-long-enough-too", algorithm=ALGORITHM)

    assert client.post("/chat", json={"question": "hi"}, headers=_auth(forged)).status_code == 401


def test_an_unsigned_token_is_401(asked: list) -> None:
    claims = jwt.decode(_token(), options={"verify_signature": False})
    unsigned = jwt.encode({**claims, "role": "general_counsel"}, None, algorithm="none")

    assert client.post("/chat", json={"question": "hi"}, headers=_auth(unsigned)).status_code == 401


def test_collections_and_health() -> None:
    assert client.get("/collections/compliance_officer").json() == ["general", "compliance"]
    assert client.get("/collections/admin").status_code == 404
    assert client.get("/health").json() == {"status": "ok"}


def test_a_failed_llm_call_is_a_readable_503(monkeypatch: pytest.MonkeyPatch) -> None:
    def failing_answer(question, user):
        raise groq.APIConnectionError(request=httpx.Request("POST", "https://api.groq.com"))

    monkeypatch.setattr(api, "answer_question", failing_answer)
    headers = {**_auth(_token()), "Origin": "http://localhost:3000"}

    response = client.post("/chat", json={"question": "hi"}, headers=headers)

    assert response.status_code == 503
    assert response.json()["detail"] == "The language model service is unavailable. Try again later."
    assert response.headers["access-control-allow-origin"] == "http://localhost:3000"
