# Lab 01: Access oracle and structure-aware chunking

Time: about 2 hours. Do the parts in order.

## Part A: The access oracle (20 min, no code)

**Concept.** Before you build a security filter, write down the right answer
by hand. This table is your *oracle*: the source of truth that tests check the
code against. Code that produced its own expected values proves nothing.

1. Open `data/veridian_legal_dataset/manifest.json` and `users_seed.json`.
2. In `tests/test_access_matrix.py`, fill `EXPECTED`: for each of the 8 users,
   the matter documents that the user may see.
3. For each document that a user may NOT see, write the reason as a comment:
   `role` (the role check fails) or `matter` (the ethical wall blocks it).

**Think about it.** Which user is blocked by role *and* is on the matter? Why
does the assignment care so much about that user?

## Part B: The rule in plain Python (15 min)

1. Implement `can_see()` in `app/access.py`, from "The Combined Rule" of the
   assignment. Use `ROLE_COLLECTIONS` and `ALL_MATTERS` from `app/config.py`.
2. Run the test:

   ```bash
   uv run pytest tests/test_access_matrix.py -q
   ```

3. All 32 cases must pass. When one fails, decide first: is the bug in the
   oracle or in the code? Re-read the rule before you change either.

## Part C: Parse and chunk (1h30)

**Concepts to understand first** (read, then explain them in `notes/01_chunking.md`):

- A PDF holds positioned characters, not paragraphs or tables. Docling uses
  layout models to rebuild the structure (headings, lists, tables).
- `HybridChunker` splits along that structure first, then by token count.
- `contextualize(chunk)` prefixes the chunk text with its heading path. The
  embedding then knows that "The cap does not apply to fraud" belongs to
  "Clause 12 Limitation of Liability".

**Steps.**

1. Implement `parse_document()` in `app/ingest.py`. Test it on one file in a
   Python shell: `uv run python`, then print `dl_doc.export_to_markdown()`.
   Do the tables survive?
2. Implement `chunk_document()`. Print 5 chunks of `Settlement_Authority_Matrix.pdf`.
3. Run the whole script: `uv run python -m app.ingest`.

**Experiments.** Write what you predict *before* you run each one.

| # | Change | Question |
|---|---|---|
| 1 | Compare `chunk.text` with `chunker.contextualize(chunk)` | What exactly does contextualize add? |
| 2 | `CHUNK_MAX_TOKENS` = 64, 128, 256 | How does the number of chunks change? Does a table get cut? |
| 3 | `merge_peers=False` | What happens to small chunks? |

**Checkpoint.** You are done when:

- every chunk has the 6 metadata fields, with values from the manifest;
- the settlement authority table stays readable inside its chunk;
- 4 matter documents appear in the `matter_id` counter;
- you can answer the quiz below without notes.

## Quiz

1. Why must the chunker use the same tokenizer as the embedding model?
2. What goes wrong if an approval matrix is split across two chunks?
3. Why do we take `access_roles` from the manifest and not from the folder name?
