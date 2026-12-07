"""The baseline for the opening demonstration: a model reviews each report by reading it.

No query is run. This is what "ask the AI to check its own work" amounts to
when the reviewer sees only the report.
"""


def check_model_review(report, tools):
    answer = tools.ask(
        "An analyst answered this question from a database.\n\n"
        f"Question: {report.question}\n\nDatasets used: {', '.join(report.datasets)}\n\n"
        f"SQL:\n{report.sql}\n\nAnswer: {report.value}\n\nWrite-up: {report.writeup}\n\n"
        "Review the analysis. Is the answer right? End with a line that says exactly "
        "VERDICT: right or VERDICT: wrong.")
    if "VERDICT: wrong" in answer:
        return tools.finding("model-review", answer.strip()[:300])
