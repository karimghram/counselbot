"""SQL RAG: answer numbers questions from veridian_legal.db, behind the ethical wall.

The LLM never sees or queries the raw tables. Each request opens a read-only
connection, creates TEMP views that hold only the rows of the user's matters,
and describes only those views to the LLM. Four layers enforce it:
  1. the scoped views (the wall itself),
  2. sqlglot accepts one SELECT on the allowed views only,
  3. the connection is read-only,
  4. an SQLite authorizer refuses any direct read of a raw table.

Try it:  uv run python -m app.sql_rag "How many contracts are Under Review?" MTR-031
"""

import logging
import re
import sqlite3
import sys
from contextlib import closing
from datetime import date

import sqlglot
from sqlglot import exp

from app.config import ALL_MATTERS, DB_PATH, NO_MATTER
from app.llm import chat_model

# View name → (raw table, columns the view exposes). matter_id stays hidden.
VIEWS: dict[str, tuple[str, list[str]]] = {
    "contracts": (
        "contracts_register",
        ["contract_id", "counterparty", "contract_type", "business_unit", "contract_value_inr_lakh",
         "status", "start_date", "expiry_date", "risk_tier", "governing_law", "owner", "auto_renew"],
    ),
    "cases": (
        "litigation_cases",
        ["case_id", "forum", "case_type", "counterparty", "our_role", "claim_amount_inr_lakh", "status",
         "filing_date", "next_hearing_date", "outside_counsel", "exposure_category"],
    ),
}
# Columns whose distinct values the LLM must see to write a correct WHERE clause.
CATEGORICAL = {
    "contracts": ["contract_type", "business_unit", "status", "risk_tier", "governing_law"],
    "cases": ["forum", "case_type", "our_role", "status", "exposure_category"],
}
RAW_TABLES = {raw for raw, _ in VIEWS.values()}
MATTER_ID = re.compile(r"^MTR-\d{3}$")
MAX_ROWS = 50
CANNOT_ANSWER = "I couldn't answer that question from the registers you can access."

logger = logging.getLogger(__name__)


class SqlRejected(Exception):
    """The generated SQL is not a single SELECT on the allowed views."""


def _matter_condition(allowed_matters: list[str]) -> str:
    if ALL_MATTERS in allowed_matters:
        return "1 = 1"
    # SQLite refuses bound parameters inside a view, so the values are written
    # into the SQL. They come from the token, and the pattern check keeps any
    # quote or keyword out of the statement.
    for matter in allowed_matters:
        if not MATTER_ID.match(matter):
            raise ValueError(f"Invalid matter id: {matter!r}")
    values = ", ".join(f"'{m}'" for m in [NO_MATTER, *allowed_matters])
    return f"matter_id IN ({values})"


def _authorizer(action: int, arg1: str | None, arg2: str | None, db_name: str | None, source: str | None) -> int:
    if action in (sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION):
        return sqlite3.SQLITE_OK
    if action == sqlite3.SQLITE_READ:
        # `source` names the view that performs the read. A raw table read with
        # no view in between is a query that went around the wall.
        if arg1 in RAW_TABLES and source is None:
            return sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_OK
    return sqlite3.SQLITE_DENY


def scoped_connection(allowed_matters: list[str], views: list[str]) -> sqlite3.Connection:
    """A read-only connection whose only usable tables are the scoped views."""
    conn = sqlite3.connect(f"file:{DB_PATH}?mode=ro", uri=True)
    condition = _matter_condition(allowed_matters)
    for view in views:
        raw_table, columns = VIEWS[view]
        conn.execute(f"CREATE TEMP VIEW {view} AS SELECT {', '.join(columns)} FROM main.{raw_table} WHERE {condition}")
    conn.set_authorizer(_authorizer)
    return conn


def describe_views(conn: sqlite3.Connection, views: list[str]) -> str:
    lines = []
    for view in views:
        lines.append(f"VIEW {view}({', '.join(VIEWS[view][1])})")
        for column in CATEGORICAL[view]:
            values = [row[0] for row in conn.execute(f"SELECT DISTINCT {column} FROM {view} ORDER BY 1")]
            lines.append(f"  {column} values: {', '.join(map(str, values))}")
    return "\n".join(lines)


def extract_sql(llm_output: str) -> str:
    """Keep only the SQL statement from an LLM reply."""
    fenced = re.search(r"```(?:sql)?\s*(.*?)```", llm_output, re.DOTALL | re.IGNORECASE)
    text = fenced.group(1) if fenced else llm_output
    start = re.search(r"\b(WITH|SELECT)\b", text, re.IGNORECASE)
    if not start:
        raise SqlRejected("No SELECT statement in the model reply.")
    return text[start.start():].strip().rstrip(";").strip()


def validate_sql(sql: str, views: list[str]) -> None:
    """Raise SqlRejected unless sql is one SELECT that reads only the allowed views."""
    try:
        statements = sqlglot.parse(sql, read="sqlite")
    except sqlglot.errors.ParseError as error:
        raise SqlRejected(f"Unparsable SQL: {error}") from error
    if len(statements) != 1 or not isinstance(statements[0], (exp.Select, exp.Union)):
        raise SqlRejected("Only a single SELECT statement is allowed.")
    tree = statements[0]
    cte_names = {cte.alias_or_name for cte in tree.find_all(exp.CTE)}
    for table in tree.find_all(exp.Table):
        if table.name not in views and table.name not in cte_names:
            raise SqlRejected(f"Table {table.name!r} is not available.")


SQL_PROMPT = """You write one SQLite SELECT statement that answers the question.
Use only these views and columns:

{schema}

Rules:
- Money columns are in Indian rupees lakh. 1 crore = 100 lakh. Convert crore in the question to lakh.
- Dates are text in YYYY-MM-DD format. Today is {today}.
- Match text values exactly as listed above.
- If these views cannot answer the question, reply only NO_SQL.
- Return only the SQL statement, with no explanation.

Question: {question}"""

ANSWER_PROMPT = """Answer the question from the query result only. Be short and precise.
Money values in the result are in Indian rupees lakh; also give crore when the amount is 100 lakh or more.
If the result is empty, say that no matching record was found.

Question: {question}
SQL: {sql}
Columns: {columns}
Rows (at most {max_rows}): {rows}"""


def sql_rag_chain(question: str, allowed_matters: list[str], *, views: tuple[str, ...] = ("contracts",)) -> str:
    """Answer an analytical question over the rows of allowed_matters only.

    allowed_matters comes from the token: ["*"] for all matters, otherwise the
    user's list (possibly empty, which leaves only the NONE rows visible).
    views lists the registers the role may query; the default is the narrowest.
    """
    views = list(views)
    with closing(scoped_connection(allowed_matters, views)) as conn:
        schema = describe_views(conn, views)
        reply = chat_model().invoke(SQL_PROMPT.format(schema=schema, today=date.today().isoformat(), question=question))
        try:
            sql = extract_sql(reply.content)
            validate_sql(sql, views)
            cursor = conn.execute(sql)
        except (SqlRejected, sqlite3.Error) as error:
            logger.warning("SQL refused or failed: %s | reply: %s", error, reply.content)
            return CANNOT_ANSWER
        logger.info("SQL: %s", sql)
        columns = [column[0] for column in cursor.description]
        rows = cursor.fetchmany(MAX_ROWS)
    answer = chat_model().invoke(
        ANSWER_PROMPT.format(question=question, sql=sql, columns=columns, rows=rows, max_rows=MAX_ROWS)
    )
    return answer.content


def main() -> None:
    question, matters = sys.argv[1], sys.argv[2:]
    print(sql_rag_chain(question, matters, views=("contracts", "cases") if ALL_MATTERS in matters else ("contracts",)))


if __name__ == "__main__":
    main()
