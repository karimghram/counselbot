# CounselBot

An internal legal assistant for the (fictional) Veridian Legal Hub: Advanced RAG
with hybrid search, reranking, SQL RAG, and role and matter (ethical wall) access
control enforced at the retrieval layer.

> Codebasics AI Engineering Bootcamp, Assignment 2. All data is synthetic.

## Setup

Requirements: Docker, [uv](https://docs.astral.sh/uv/), Node 20+, a Groq API key.

```bash
cp .env.example .env          # then fill GROQ_API_KEY and JWT_SECRET
docker compose up -d          # Qdrant on localhost:6333
uv sync                       # Python 3.12 and the dependencies
uv run python -m app.ingest   # parse, chunk and index the documents (run once)
```

Backend and frontend: _to be written_.

## Demo users

All passwords are `demo@123`.

| Username | Role | Matters |
|---|---|---|
| gc.sharma | general_counsel | all (`*`) |
| adv.rao | corporate_counsel | MTR-017 |
| adv.nair | corporate_counsel | MTR-031 |
| adv.khan | litigation_counsel | MTR-031, MTR-044 |
| adv.iyer | litigation_counsel | MTR-044 |
| comp.deshpande | compliance_officer | MTR-023 |
| comp.bose | compliance_officer | none |
| para.sneha | paralegal | MTR-017 |

## Architecture

_To be written: login → role + matter filter → Hybrid RAG / SQL RAG → response._

## Adversarial prompts

_To be written: 3+ role blocks, 2+ matter blocks (one same-role pair), 1+ SQL aggregate._

## Retrieval evaluation

_To be written: dense-only vs hybrid vs hybrid + rerank on 5+ queries._

## Tool substitutions

_To be written._
