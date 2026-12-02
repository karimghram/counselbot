"""Run analytical questions through sql_rag_chain for users with different matters.

Run from the project root:  uv run python eval/sql_demo.py
Each answer is printed under the right value, computed directly on the scoped views.
"""

import logging
import sys
from contextlib import closing
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.sql_rag import scoped_connection, sql_rag_chain  # noqa: E402

USERS = {"gc.sharma": ["*"], "adv.rao": ["MTR-017"], "adv.nair": ["MTR-031"]}

CONTRACT_QUESTIONS = [
    ("How many contracts are Under Review?",
     "SELECT COUNT(*) FROM contracts WHERE status = 'Under Review'"),
    ("What is the total value of all our contracts, in crore?",
     "SELECT ROUND(SUM(contract_value_inr_lakh) / 100, 2) || ' crore' FROM contracts"),
    ("How many active contracts are in the High risk tier?",
     "SELECT COUNT(*) FROM contracts WHERE status = 'Active' AND risk_tier = 'High'"),
    ("Which contracts expire between 1 January and 31 March 2027?",
     "SELECT group_concat(contract_id, ', ') FROM contracts WHERE expiry_date BETWEEN '2027-01-01' AND '2027-03-31'"),
]
CASE_QUESTION = (
    "What is our total exposure in open cases where we are the defendant?",
    "SELECT SUM(claim_amount_inr_lakh) || ' lakh' FROM cases WHERE status = 'Open' AND our_role LIKE 'Defendant%'",
)


def truth(allowed_matters: list[str], sql: str, views: list[str]) -> str:
    with closing(scoped_connection(allowed_matters, views)) as conn:
        return str(conn.execute(sql).fetchone()[0])


def main() -> None:
    logging.basicConfig(level=logging.INFO, format="      %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    for question, check in CONTRACT_QUESTIONS:
        print(f"\n### {question}")
        for user, matters in USERS.items():
            print(f"  {user:10} right value: {truth(matters, check, ['contracts'])}")
            print(f"  {'':10} CounselBot:  {sql_rag_chain(question, matters)}")
    question, check = CASE_QUESTION
    print(f"\n### {question}  (general counsel only)")
    print(f"  gc.sharma  right value: {truth(['*'], check, ['cases'])}")
    print(f"             CounselBot:  {sql_rag_chain(question, ['*'], views=('contracts', 'cases'))}")
    print("\n### The same question, with only the contracts view (as for corporate counsel)")
    print(f"             CounselBot:  {sql_rag_chain(question, ['MTR-017'])}")


if __name__ == "__main__":
    main()
