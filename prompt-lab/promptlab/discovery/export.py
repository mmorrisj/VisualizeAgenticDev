"""Build a raw catalogue from a database's own metadata (spec section 8, step 1).

For an estate with no catalogue to export, or a thin one: table names, column
names and types, table comments where the database has them, and row counts.
The result is a starting point. Blocked datasets and better descriptions are
added by hand afterwards.
"""

from __future__ import annotations

from sqlalchemy import create_engine, inspect, text

from .catalog import Catalog, Column, Dataset


def export_catalog(url: str, schema: str | None = None, counts: bool = False) -> Catalog:
    """Every table and materialized view in `schema`. `counts` runs COUNT(*) on each, which can be slow;
    without it, PostgreSQL's own estimate is used and other databases get no count."""
    engine = create_engine(url)
    inspector = inspect(engine)
    names = sorted(inspector.get_table_names(schema=schema))
    if engine.dialect.name == "postgresql":
        names = sorted(set(names) | set(inspector.get_materialized_view_names(schema=schema)))
    datasets = []
    with engine.connect() as conn:
        estimates = {}
        if engine.dialect.name == "postgresql" and not counts:
            estimates = {row[0]: int(row[1]) for row in conn.execute(text(
                "SELECT c.relname, c.reltuples FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE n.nspname = :schema AND c.reltuples >= 0"), {"schema": schema or "public"})}
        for name in names:
            try:
                comment = (inspector.get_table_comment(name, schema=schema) or {}).get("text") or ""
            except NotImplementedError:
                comment = ""
            qualified = f'"{schema}"."{name}"' if schema else f'"{name}"'
            rows = conn.execute(text(f"SELECT COUNT(*) FROM {qualified}")).scalar() if counts else estimates.get(name)
            datasets.append(Dataset(
                name=name, description=" ".join(comment.split()), rows=rows,
                columns=[Column(name=c["name"], type=str(c["type"])) for c in inspector.get_columns(name, schema=schema)]))
    engine.dispose()
    return Catalog(datasets=datasets)
