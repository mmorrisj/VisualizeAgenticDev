"""A reference verifier, for instructors (spec section 11). Seven checks, none of which asks a model.

Each check looks for one way an analysis goes wrong, and most are differential:
they change one thing about the report's own query and see whether the number
moves. The SQL is read with small regular expressions, not a parser, so the
checks assume the plain shape analysts' queries usually have (tables with
aliases, `alias.column` references, date literals written 'YYYY-MM-DD'). On a
query they cannot read, they stay silent instead of guessing.

It is expected to be imperfect. Read where it stays silent as carefully as
where it speaks.
"""

import re
from datetime import date

TABLE = re.compile(r'\b(from|join)\s+"?(\w+)"?(?:\s+(?:as\s+)?(\w+))?', re.I)
KEYWORDS = {"where", "join", "inner", "left", "right", "full", "cross", "on", "group", "order", "limit", "having", "union"}
DATE_COMPARE = re.compile(r"(?:(\w+)\.)?(\w+)\s*(>=|<=|>|<)\s*'(\d{4}-\d{2}-\d{2})'")
DATE_NAMES = ("date", "_at", "_on", "_ts", "day", "month")


def _tables(sql):
    """[(kind, table, alias)] in order: kind is "from" or "join"; alias is the table name if none is given."""
    found = []
    for kind, table, alias in TABLE.findall(sql):
        alias = alias if alias and alias.lower() not in KEYWORDS else table
        found.append((kind.lower(), table, alias))
    return found


def _number(tools, sql):
    rows = tools.query(sql)
    return None if not rows or rows[0][0] is None else float(rows[0][0])


def _columns(tools, table):
    dataset = tools.catalog.get(table)
    return [c.name for c in dataset.columns] if dataset else []


def _date_column(tools, table):
    return next((c for c in _columns(tools, table) if any(part in c.lower() for part in DATE_NAMES)), None)


def _owner(tools, sql, alias, column):
    """The table a column in the SQL belongs to: by its alias, or the only table that has it."""
    tables = _tables(sql)
    if alias:
        return next((t for _, t, a in tables if a == alias), None)
    owners = [t for _, t, _ in tables if column in _columns(tools, t)]
    return owners[0] if len(owners) == 1 else None


def check_number_matches(report, tools):
    """Number mismatch: the reported number is not what the report's own SQL returns."""
    returned = _number(tools, report.sql)
    if returned is not None and abs(returned - float(report.value)) > 1e-6:
        return tools.finding("number-mismatch", f"the SQL returns {returned:,.10g}, but the report says {report.value:,.10g}")


def check_duplicate_rows(report, tools):
    """Duplicate rows: a table that has a row id still repeats whole rows, and removing the repeats moves the number.

    Tables with no id column are left alone: there, identical rows can be real.
    """
    original = _number(tools, report.sql)
    for _, table, _ in _tables(report.sql):
        columns = _columns(tools, table)
        if not columns or not columns[0].lower().endswith("_id"):
            continue
        deduped_sql = tools.replace_table(report.sql, table, f"SELECT DISTINCT * FROM {table}")
        deduped = _number(tools, deduped_sql)
        if original is not None and deduped is not None and abs(original - deduped) > 1e-6:
            return tools.finding("duplicate-rows", f"{table} repeats whole rows although it has {columns[0]}: "
                                                   f"the answer is {original:,.10g}, and {deduped:,.10g} without the repeats")


def check_join_fan_out(report, tools):
    """Join fan-out: a joined table has several rows per key, so rows of the main table are counted more than once.

    The joined table is reduced to the distinct combinations of the columns the
    query uses from it. If the number moves, the join was multiplying rows.
    """
    original = _number(tools, report.sql)
    for kind, table, alias in _tables(report.sql):
        if kind != "join":
            continue
        used = sorted(set(re.findall(rf"\b{re.escape(alias)}\.(\w+)", report.sql)))
        if not used or original is None:
            continue
        reduced_sql = tools.replace_table(report.sql, table, f"SELECT DISTINCT {', '.join(used)} FROM {table}")
        reduced = _number(tools, reduced_sql)
        if reduced is not None and abs(original - reduced) > 1e-6:
            return tools.finding("join-fan-out", f"joining {table} repeats rows: the answer is {original:,.10g}, "
                                                 f"and {reduced:,.10g} with one row per ({', '.join(used)})")


def check_stale_source(report, tools):
    """Stale source: the table's newest row stops well short of the period the query asks about."""
    bounds = DATE_COMPARE.findall(report.sql)
    lows = [d for _, _, op, d in bounds if op in (">=", ">")]
    highs = [(alias, column, d) for alias, column, op, d in bounds if op in ("<=", "<")]
    if not lows or not highs:
        return None                                    # no closed period to compare with
    alias, column, high = max(highs, key=lambda h: h[2])
    low = min(lows)
    table = _owner(tools, report.sql, alias, column)
    if not table:
        return None
    newest = tools.query(f"SELECT MAX({column}) FROM {table}")[0][0]
    if not newest:
        return None
    span = (date.fromisoformat(high) - date.fromisoformat(low)).days
    covered = (date.fromisoformat(str(newest)[:10]) - date.fromisoformat(low)).days
    if span > 0 and covered / span < 0.5:
        return tools.finding("stale-source", f"the newest {column} in {table} is {str(newest)[:10]}, "
                                             f"but the query asks about {low} to {high}")


def check_unit_change(report, tools):
    """Unit change: a summed column's typical size jumps by about 10, 100 or 1000 from one month to the next."""
    for alias, column in re.findall(r"\bsum\(\s*(?:(\w+)\.)?(\w+)\s*\)", report.sql, re.I):
        table = _owner(tools, report.sql, alias, column)
        when = _date_column(tools, table) if table else None
        if not when:
            continue
        months = tools.query(f"SELECT SUBSTR({when}, 1, 7), AVG({column}) FROM {table} GROUP BY 1 ORDER BY 1")
        averages = [(m, float(v)) for m, v in months if v]
        for (before_month, before), (month, after) in zip(averages, averages[1:]):
            ratio = after / before if before else 0
            for factor in (10, 100, 1000):
                if 0.6 * factor <= ratio <= 1.6 * factor or 0.6 * factor <= (1 / ratio if ratio else 0) <= 1.6 * factor:
                    return tools.finding("unit-change", f"the average {column} in {table} goes from {before:,.2f} in "
                                                        f"{before_month} to {after:,.2f} in {month}: about {factor} times")


def check_date_boundary(report, tools):
    """Date boundary: <= against a day, on a column that holds times, leaves out that whole day."""
    for alias, column, op, day in DATE_COMPARE.findall(report.sql):
        if op != "<=":
            continue
        table = _owner(tools, report.sql, alias, column)
        if not table:
            continue
        left_out = tools.query(f"SELECT COUNT(*) FROM {table} WHERE {column} > '{day}' AND {column} < '{day}T99'")[0][0]
        if left_out:
            return tools.finding("date-boundary", f"{column} in {table} holds times, so <= '{day}' leaves out "
                                                  f"{left_out} rows from that day")


def check_dropped_rows(report, tools):
    """Dropped rows: a table is joined only on its key, adds nothing to the query, and the join discards rows.

    When the query uses another column of the joined table (a filter on it,
    say), losing unmatched rows is the point, and this check stays silent.
    """
    tables = _tables(report.sql)
    if not tables or tables[0][0] != "from":
        return None
    _, base, base_alias = tables[0]
    for kind, table, alias in tables[1:]:
        used = set(re.findall(rf"\b{re.escape(alias)}\.(\w+)", report.sql))
        join = re.search(rf"\b{re.escape(alias)}\.(\w+)\s*=\s*{re.escape(base_alias)}\.(\w+)|"
                         rf"\b{re.escape(base_alias)}\.(\w+)\s*=\s*{re.escape(alias)}\.(\w+)", report.sql)
        if kind != "join" or not join:
            continue
        joined_key, base_key = (join.group(1), join.group(2)) if join.group(1) else (join.group(4), join.group(3))
        if used - {joined_key}:
            continue                                   # the joined table is really used
        missing = tools.query(f"SELECT COUNT(*) FROM {base} WHERE {base_key} IS NULL OR {base_key} NOT IN "
                              f"(SELECT {joined_key} FROM {table} WHERE {joined_key} IS NOT NULL)")[0][0]
        if missing:
            return tools.finding("dropped-rows", f"the join to {table} adds nothing to the query and discards "
                                                 f"{missing} rows of {base} that have no match")
