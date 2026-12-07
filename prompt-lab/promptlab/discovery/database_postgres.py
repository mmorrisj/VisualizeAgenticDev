"""Read-only access to datasets on PostgreSQL, with the same interface as SQLiteDatabase.

Every query runs in its own transaction that is read-only, has a statement
timeout, and is always rolled back. Before a query runs, its plan is read
(EXPLAIN, which does not execute it) to learn which tables it would touch.
That is how blocked datasets and the system catalogues are refused, and how
the scorer knows which datasets a session used, without parsing SQL text.

**These are the engine's guards, not the security boundary.** The boundary is
the database role in the connection URL. Give the exercise a role that can
only SELECT from the datasets teams may query, with no rights on blocked ones.
`prompt-lab discovery doctor` checks the guards against your database.

Datasets should be tables or materialized views. A plain view is planned as
the tables under it, so its own name never appears in what a query read.

The driver (psycopg) is imported only when this class is used:
    pip install "psycopg[binary]"
"""

from __future__ import annotations

import json

from .database import SYSTEM_REFUSAL, QueryRefused, QueryResult

SYSTEM_SCHEMAS = {"pg_catalog", "information_schema", "pg_toast"}


def plan_relations(plan) -> list[tuple[str, str]]:
    """(schema, table) for every relation in an EXPLAIN (FORMAT JSON, VERBOSE) plan, in first-seen order."""
    found: list[tuple[str, str]] = []

    def walk(node):
        if isinstance(node, dict):
            if "Relation Name" in node:
                entry = (str(node.get("Schema", "")), str(node["Relation Name"]))
                if entry not in found:
                    found.append(entry)
            for value in node.values():
                walk(value)
        elif isinstance(node, list):
            for item in node:
                walk(item)

    walk(json.loads(plan) if isinstance(plan, str) else plan)
    return found


class PostgresDatabase:
    dialect = "PostgreSQL"

    def __init__(self, url: str, blocked: set[str] | None = None, timeout_s: float = 30.0, schema: str = "public"):
        try:
            import psycopg  # noqa: F401 - checked here so the message is about the driver, not SQLAlchemy
        except ImportError:
            raise RuntimeError('PostgreSQL needs the psycopg driver: pip install "psycopg[binary]"') from None
        from sqlalchemy import create_engine
        if url.startswith("postgresql://") or url.startswith("postgres://"):
            url = "postgresql+psycopg://" + url.split("://", 1)[1]
        self.engine = create_engine(url, pool_pre_ping=True)
        self.blocked = {b.lower() for b in (blocked or set())}
        self.timeout_s = timeout_s
        self.schema = schema

    def _name(self, schema: str, table: str) -> str:
        """A table's name as the catalogue writes it: bare in the exercise's schema, qualified elsewhere."""
        return table.lower() if schema in ("", self.schema) else f"{schema}.{table}".lower()

    def tables(self, sql: str) -> list[str]:
        """The tables a query would read, without running it: only its plan is read."""
        return self.query(sql, 0, plan_only=True).tables

    def query(self, sql: str, max_rows: int, plan_only: bool = False) -> QueryResult:
        sql = sql.strip().rstrip(";").strip()
        if not sql:
            raise QueryRefused("the query is empty")
        if ";" in sql:
            raise QueryRefused("send one statement at a time (a semicolon is not allowed inside the query)")
        import psycopg.errors as pg

        with self.engine.connect() as conn:
            transaction = conn.begin()
            try:
                conn.exec_driver_sql("SET TRANSACTION READ ONLY")
                conn.exec_driver_sql(f"SET LOCAL statement_timeout = {max(1, int(self.timeout_s * 1000))}")
                conn.exec_driver_sql(f'SET LOCAL search_path = "{self.schema}"')
                plan = conn.exec_driver_sql("EXPLAIN (FORMAT JSON, VERBOSE) " + sql).scalar()
                relations = plan_relations(plan)
                if any(schema in SYSTEM_SCHEMAS for schema, _ in relations):
                    raise QueryRefused(SYSTEM_REFUSAL)
                tables = [self._name(schema, table) for schema, table in relations]
                for table in tables:
                    if table in self.blocked:
                        raise QueryRefused(f"the dataset {table} may not be queried")
                if plan_only:
                    return QueryResult([], [], False, sorted(tables))
                result = conn.exec_driver_sql(sql)
                if not result.returns_rows:
                    raise QueryRefused("only read queries are allowed")
                columns = list(result.keys())
                rows = [tuple(row) for row in result.fetchmany(max_rows + 1)]
            except QueryRefused:
                raise
            except Exception as err:  # noqa: BLE001 - every database error becomes a message for the agent
                cause = getattr(err, "orig", err)
                if isinstance(cause, pg.QueryCanceled):
                    raise QueryRefused(f"the query ran longer than {self.timeout_s:g} seconds and was stopped") from None
                if isinstance(cause, pg.ReadOnlySqlTransaction):
                    raise QueryRefused("only read queries are allowed") from None
                if isinstance(cause, pg.InsufficientPrivilege):
                    raise QueryRefused("the database refused that: this role may only read the datasets "
                                       "it has been granted") from None
                raise QueryRefused("SQL error: " + str(cause).strip().splitlines()[0]) from None
            finally:
                transaction.rollback()
        return QueryResult(columns, rows[:max_rows], len(rows) > max_rows, sorted(tables))

    def role_problems(self) -> list[str]:
        """What is wrong with the connection's role, for the doctor. Empty means nothing found."""
        problems = []
        with self.engine.connect() as conn:
            superuser = conn.exec_driver_sql("SELECT current_setting('is_superuser')").scalar()
            writable = conn.exec_driver_sql(
                "SELECT count(*) FROM information_schema.role_table_grants WHERE grantee = current_user "
                "AND privilege_type IN ('INSERT', 'UPDATE', 'DELETE', 'TRUNCATE')").scalar()
            conn.rollback()
        if superuser == "on":
            problems.append("the role is a superuser: create a role that can only SELECT from the datasets")
        if writable:
            problems.append(f"the role has write privileges on {writable} table grant(s): revoke them")
        return problems
