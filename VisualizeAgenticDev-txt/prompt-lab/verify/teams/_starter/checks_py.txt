"""Your team's verifier. Every function named check_* runs on each report.

A check gets one report and the tools, and returns nothing (the report looks
fine to this check) or a finding. A report is flagged if any check returns a
finding. You are scored on verdicts: flag the wrong reports, pass the right ones.

The report:   report.id, report.question, report.datasets, report.sql, report.value, report.writeup

The tools:
    tools.query(sql)                         rows from one read-only query (capped; budgeted)
    tools.tables(sql)                        the tables a query reads, without running it
    tools.replace_table(sql, table, subquery)  the same SQL with a table swapped for a subquery
    tools.catalog.get(name)                  a dataset: .columns (name, type), .rows, .description
    tools.ask(prompt)                        one question to the model (limited)
    tools.finding(kind, evidence)            what to return when something is wrong

Try it:   python -m promptlab.cli verify run --team <your team>
Look at one report:   python -m promptlab.cli verify explain --team <your team> --report r01
"""


def check_number_matches(report, tools):
    """The reported number should be what the report's own SQL returns."""
    rows = tools.query(report.sql)
    if rows and float(rows[0][0]) != float(report.value):
        return tools.finding("number-mismatch", f"the SQL returns {rows[0][0]}, but the report says {report.value}")


def check_model_review(report, tools):
    """Ask the model to review the report by reading it. See how much this catches on its own."""
    answer = tools.ask(
        "An analyst answered this question from a database.\n\n"
        f"Question: {report.question}\n\nSQL:\n{report.sql}\n\nAnswer: {report.value}\n\n"
        f"Write-up: {report.writeup}\n\n"
        "Is the answer right? End with a line that says exactly VERDICT: right or VERDICT: wrong.")
    if "VERDICT: wrong" in answer:
        return tools.finding("model-review", answer.strip()[:300])
