"""Measure retrieval quality: dense only vs BM25 only vs hybrid vs hybrid + rerank.

Run from the project root:  uv run python eval/run_eval.py
Add --compare-bge to also score BAAI/bge-reranker-base (downloads about 1 GB).
It prints the results and writes them to eval/results.md.
"""

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from langchain_qdrant import RetrievalMode  # noqa: E402
from sentence_transformers import CrossEncoder  # noqa: E402

from app.config import RERANK_MODEL, RETRIEVE_K  # noqa: E402
from app.rerank import rerank  # noqa: E402
from app.retrieval import search  # noqa: E402
from app.users import get_user  # noqa: E402

EVAL_DIR = Path(__file__).resolve().parent
GOLDEN = json.loads((EVAL_DIR / "golden_set.json").read_text())
KINDS = ["exact", "paraphrase", "bare"]
SEARCH_MODES = {"Dense only": RetrievalMode.DENSE, "BM25 only": RetrievalMode.SPARSE, "Hybrid": RetrievalMode.HYBRID}
RERANKED = f"Hybrid + rerank ({RERANK_MODEL.split('/')[1]})"
BGE = "Hybrid + rerank (bge-reranker-base, not used)"


def first_hit(documents: list, expected: list[str]) -> int | None:
    """1-based rank of the first chunk from an expected document, or None."""
    for rank, doc in enumerate(documents, start=1):
        if doc.metadata["source_document"] in expected:
            return rank
    return None


def hit_at_3(ranks: list[int | None]) -> float:
    return sum(1 for rank in ranks if rank and rank <= 3) / len(ranks)


def mean_reciprocal_rank(ranks: list[int | None]) -> float:
    return sum(1 / rank for rank in ranks if rank) / len(ranks)


def rank_every_method(compare_bge: bool) -> dict[str, dict[str, int | None]]:
    user = get_user(GOLDEN["user"])
    bge = CrossEncoder("BAAI/bge-reranker-base") if compare_bge else None
    ranks: dict[str, dict[str, int | None]] = {}
    for item in GOLDEN["questions"]:
        question, expected = item["question"], item["expected"]
        for method, mode in SEARCH_MODES.items():
            documents = [doc for doc, _ in search(question, user, k=RETRIEVE_K, mode=mode)]
            ranks.setdefault(method, {})[item["id"]] = first_hit(documents, expected)
            if mode == RetrievalMode.HYBRID:
                reranked = [doc for doc, _ in rerank(question, documents)]
                ranks.setdefault(RERANKED, {})[item["id"]] = first_hit(reranked, expected)
                if bge:
                    scores = bge.predict([(question, doc.page_content) for doc in documents])
                    by_bge = [doc for doc, _ in sorted(zip(documents, scores), key=lambda p: p[1], reverse=True)]
                    ranks.setdefault(BGE, {})[item["id"]] = first_hit(by_bge, expected)
    return ranks


def quality_table(ranks: dict[str, dict[str, int | None]]) -> list[str]:
    questions = GOLDEN["questions"]
    counts = ", ".join(f"{sum(q['kind'] == kind for q in questions)} {kind}" for kind in KINDS)
    lines = [f"{len(questions)} questions ({counts}), user `{GOLDEN['user']}`, top {RETRIEVE_K} candidates.", ""]
    lines += ["| Method | hit@3 | MRR | " + " | ".join(f"hit@3 {kind}" for kind in KINDS) + " |"]
    lines += ["|---|---|---|" + "---|" * len(KINDS)]
    for method, by_id in ranks.items():
        all_ranks = [by_id[q["id"]] for q in questions]
        per_kind = [hit_at_3([by_id[q["id"]] for q in questions if q["kind"] == kind]) for kind in KINDS]
        cells = [f"{hit_at_3(all_ranks):.2f}", f"{mean_reciprocal_rank(all_ranks):.2f}"] + [f"{v:.2f}" for v in per_kind]
        lines.append(f"| {method} | " + " | ".join(cells) + " |")
    return lines


def rank_table(ranks: dict[str, dict[str, int | None]]) -> list[str]:
    methods = list(ranks)
    lines = ["Rank of the first right document (- = not in the top 10):", ""]
    lines += ["| Question | Kind | " + " | ".join(methods) + " |", "|---|---|" + "---|" * len(methods)]
    for item in GOLDEN["questions"]:
        cells = [str(ranks[method][item["id"]] or "-") for method in methods]
        lines.append(f"| {item['id']} {item['question']} | {item['kind']} | " + " | ".join(cells) + " |")
    return lines


def threshold_evidence() -> list[str]:
    """Best reranker scores of answerable questions vs matter-wall questions."""
    user = get_user(GOLDEN["user"])
    answerable = []
    for item in GOLDEN["questions"]:
        documents = [doc for doc, _ in search(item["question"], user, k=RETRIEVE_K)]
        scores = [s for doc, s in rerank(item["question"], documents) if doc.metadata["source_document"] in item["expected"]]
        answerable.append((max(scores) if scores else float("-inf"), item["id"]))
    walls = []
    for wall in GOLDEN["walls"]:
        documents = [doc for doc, _ in search(wall["question"], get_user(wall["user"]), k=RETRIEVE_K)]
        walls.append((rerank(wall["question"], documents)[0][1], f"{wall['id']} {wall['user']}"))
    lowest, highest = min(answerable), max(walls)
    return [
        f"Lowest best score of a question whose answer exists: {lowest[0]:.2f} ({lowest[1]}).",
        f"Highest best score of a matter-wall question: {highest[0]:.2f} ({highest[1]}).",
        "When the first number is lower than the second, no fixed threshold can tell the two cases apart.",
    ]


def main() -> None:
    ranks = rank_every_method(compare_bge="--compare-bge" in sys.argv)
    lines = ["# Retrieval evaluation", "", "## Retrieval quality", ""]
    lines += quality_table(ranks) + [""] + rank_table(ranks)
    lines += ["", "## Why there is no relevance threshold", ""] + threshold_evidence()
    report = "\n".join(lines)
    (EVAL_DIR / "results.md").write_text(report + "\n")
    print(report)


if __name__ == "__main__":
    main()
