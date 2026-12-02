# Lab 02: The search engine and the security filter

Read concepts 4, 5, 6 and 10 of the learning guide first.

## Part A: BM25, dense search and RRF by hand

`bm25_rrf.py` does in plain Python what Qdrant does inside:

1. `tokenize()` cuts a text into words.
2. `BM25Index` counts the words of each chunk and builds the inverted index
   (word → chunks). `idf()` gives rare words more weight. `score()` adds the
   points of each shared word, with saturation (K1) and the length correction (B).
3. `dense_search()` compares the question vector with each chunk vector.
4. `rrf()` merges the two rankings by position.
5. The filter (`can_see`) removes forbidden chunks **before** any score is computed.

```bash
uv run python labs/02_hybrid_by_hand/bm25_rrf.py comp.deshpande "HL-2026-0447 hotline"
uv run python labs/02_hybrid_by_hand/bm25_rrf.py comp.bose "HL-2026-0447 hotline"
uv run python labs/02_hybrid_by_hand/bm25_rrf.py gc.sharma "How do I report wrongdoing without giving my name?"
```

**Experiments.** Predict first, then run.

| # | Change | Question |
|---|---|---|
| 1 | Look at the IDF of `hl`, `2026` and `0447` | Which part of the ID is rare? Which is common, and why? |
| 2 | `K1 = 100` | What happens when repeats never stop adding points? |
| 3 | `RRF_K = 1` | Does one list now dominate the fusion? |

## Part B: Qdrant

`app/ingest.py` writes each chunk as one Qdrant point: a dense vector, a BM25
sparse vector, and the metadata as payload. The collection asks Qdrant for IDF
on the sparse vector, and indexes the three filtered metadata fields.

```bash
uv run python -m app.ingest
```

## Part C: The security filter

`build_qdrant_filter()` in `app/access.py` turns the three gates into Qdrant
conditions. `search()` in `app/retrieval.py` sends the filter with the query,
and LangChain puts it into both the dense and the BM25 branch.

```bash
uv run pytest tests -q
uv run python -m app.retrieval comp.deshpande "What is complaint HL-2026-0447 about?"
uv run python -m app.retrieval comp.bose "What is complaint HL-2026-0447 about?"
```

## Quiz

1. Where is the inverted index stored, and who builds it?
2. Why does the filter have to be in each branch of the hybrid search?
3. Why does `HL-2026-0447` become three words, and which of them carries the signal?
