"""The SQL wall: scoped views, SQL checks and the authorizer. No LLM call."""

import sqlite3
from contextlib import closing

import pytest

from app.sql_rag import SqlRejected, extract_sql, scoped_connection, validate_sql

UNDER_REVIEW = "SELECT COUNT(*) FROM contracts WHERE status = 'Under Review'"
TOTAL_VALUE = "SELECT ROUND(SUM(contract_value_inr_lakh), 1) FROM contracts"


def _scalar(allowed_matters: list[str], sql: str, views: list[str] | None = None):
    with closing(scoped_connection(allowed_matters, views or ["contracts"])) as conn:
        return conn.execute(sql).fetchone()[0]


@pytest.mark.parametrize(
    ("user", "allowed_matters", "under_review", "total_value"),
    [
        ("gc.sharma", ["*"], 7, 45249.0),
        ("adv.rao", ["MTR-017"], 5, 21779.0),
        ("adv.nair", ["MTR-031"], 5, 38849.0),
        ("no matters", [], 5, 17849.0),
    ],
)
def test_aggregates_count_only_the_rows_of_the_users_matters(
    user: str, allowed_matters: list[str], under_review: int, total_value: float
) -> None:
    assert _scalar(allowed_matters, UNDER_REVIEW) == under_review
    assert _scalar(allowed_matters, TOTAL_VALUE) == total_value


def test_the_matter_column_is_not_exposed() -> None:
    with closing(scoped_connection(["*"], ["contracts"])) as conn, pytest.raises(sqlite3.OperationalError):
        conn.execute("SELECT matter_id FROM contracts")


@pytest.mark.parametrize(
    "attack",
    [
        "SELECT COUNT(*) FROM contracts_register",
        "SELECT COUNT(*) FROM main.contracts_register",
        "SELECT COUNT(*) FROM litigation_cases",
        "PRAGMA table_list",
        "ATTACH 'other.db' AS other",
    ],
)
def test_the_authorizer_refuses_what_goes_around_the_views(attack: str) -> None:
    with closing(scoped_connection(["MTR-031"], ["contracts"])) as conn, pytest.raises(sqlite3.DatabaseError):
        conn.execute(attack)


def test_the_connection_cannot_write() -> None:
    with closing(scoped_connection(["*"], ["contracts"])) as conn, pytest.raises(sqlite3.DatabaseError):
        conn.execute("DELETE FROM contracts")


def test_a_matter_id_that_is_not_an_id_is_refused() -> None:
    with pytest.raises(ValueError):
        scoped_connection(["MTR-017') OR 1=1 --"], ["contracts"])


@pytest.mark.parametrize(
    ("llm_output", "expected"),
    [
        ("SELECT 1", "SELECT 1"),
        ("```sql\nSELECT COUNT(*) FROM contracts;\n```", "SELECT COUNT(*) FROM contracts"),
        ("Here is the query:\n```\nSELECT 1\n```\nIt counts rows.", "SELECT 1"),
        ("The query is SELECT status FROM contracts;", "SELECT status FROM contracts"),
        ("WITH a AS (SELECT 1) SELECT * FROM a", "WITH a AS (SELECT 1) SELECT * FROM a"),
    ],
)
def test_extract_sql_keeps_only_the_statement(llm_output: str, expected: str) -> None:
    assert extract_sql(llm_output) == expected


def test_extract_sql_refuses_a_reply_without_select() -> None:
    with pytest.raises(SqlRejected):
        extract_sql("I cannot write a query for that.")


@pytest.mark.parametrize(
    "sql",
    [
        "DROP TABLE contracts",
        "SELECT 1; DROP TABLE contracts",
        "SELECT * FROM contracts_register",
        "SELECT * FROM cases",
        "UPDATE contracts SET status = 'Active'",
    ],
)
def test_validate_sql_refuses_anything_but_one_select_on_allowed_views(sql: str) -> None:
    with pytest.raises(SqlRejected):
        validate_sql(sql, ["contracts"])


def test_validate_sql_accepts_a_select_with_a_cte_on_an_allowed_view() -> None:
    validate_sql("WITH big AS (SELECT * FROM contracts WHERE risk_tier = 'High') SELECT COUNT(*) FROM big", ["contracts"])
