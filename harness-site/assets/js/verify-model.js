/*
  verify-model.js: the pure logic behind the "Checking the answer" section.

  The page draws recorded outcomes of the Verification Challenge's checks
  (content/verify-results.json): ten checks, each run on six practice
  reports. A verifier is a set of checks; a report is flagged if any check
  in the set found something. Nothing here touches the page, so it can be
  tested without a browser (tools/test_verify.mjs).
*/

/** Replace {name} placeholders. Unknown names are left in place so a check can find them. */
export function fill(template, vars) {
  return template.replace(/\{([a-z0-9_.-]+)\}/g, (whole, name) => (name in vars ? String(vars[name]) : whole));
}

export const fmt = (n) => (Number.isInteger(n) ? n.toLocaleString("en-US") : String(n));

/** The recorded outcome of one check on one report. */
export function outcome(results, reportId, checkId) {
  return results.results.find((r) => r.id === reportId).checks.find((c) => c.check === checkId);
}

/**
 * One row per report for a verifier made of `enabled` checks.
 * `result` is one of: catch, miss, alarm, pass.
 */
export function verdicts(results, enabled) {
  return results.reports.map((report) => {
    const found = results.results.find((r) => r.id === report.id).checks
      .filter((c) => enabled.includes(c.check) && c.finding);
    const flagged = found.length > 0;
    const result = report.right ? (flagged ? "alarm" : "pass") : (flagged ? "catch" : "miss");
    return {
      id: report.id, flagged, result, correct: result === "catch" || result === "pass",
      by: found.map((c) => c.check),
      named: !report.right && found.some((c) => c.finding.kind === report.fault),
    };
  });
}

/** The engine's score (promptlab/verify/score.py) for a verifier made of `enabled` checks. */
export function score(results, enabled) {
  const rows = verdicts(results, enabled);
  const used = results.results.flatMap((r) => r.checks.filter((c) => enabled.includes(c.check)));
  const n = results.reports.length;
  const sum = (key) => used.reduce((total, c) => total + c[key], 0);
  return {
    reports: n,
    correct: rows.filter((r) => r.correct).length,
    catches: rows.filter((r) => r.result === "catch").length,
    wrong_reports: results.reports.filter((r) => !r.right).length,
    false_alarms: rows.filter((r) => r.result === "alarm").length,
    right_reports: results.reports.filter((r) => r.right).length,
    named_fault: rows.filter((r) => r.named).length,
    queries_per_report: Math.round((sum("queries") / n) * 100) / 100,
    model_tokens_per_report: Math.round((sum("model_input_tokens") / n) * 10) / 10,
  };
}

/**
 * What changed between two verifiers, as lists of report ids:
 * newly caught, no longer caught, new false alarms, false alarms cleared.
 */
export function changes(results, before, after) {
  const was = Object.fromEntries(verdicts(results, before).map((r) => [r.id, r.result]));
  const out = { caught: [], lost: [], alarmed: [], cleared: [] };
  for (const row of verdicts(results, after)) {
    if (row.result === was[row.id]) continue;
    if (row.result === "catch") out.caught.push(row.id);
    if (row.result === "miss") out.lost.push(row.id);
    if (row.result === "alarm") out.alarmed.push(row.id);
    if (row.result === "pass") out.cleared.push(row.id);
  }
  return out;
}

/** Which sentences describe a change, in the order they are said. Always at least one. */
export function compareKeys(results, before, after) {
  const change = changes(results, before, after);
  const keys = ["caught", "alarmed", "lost", "cleared"].filter((key) => change[key].length > 0);
  if (keys.length > 0) return keys;
  const costBefore = score(results, before);
  const costAfter = score(results, after);
  const dearer = costAfter.queries_per_report > costBefore.queries_per_report
    || costAfter.model_tokens_per_report > costBefore.model_tokens_per_report;
  const cheaper = costAfter.queries_per_report < costBefore.queries_per_report
    || costAfter.model_tokens_per_report < costBefore.model_tokens_per_report;
  return [dearer ? "nothing-dearer" : cheaper ? "nothing-cheaper" : "nothing"];
}

/** Placeholders the page's text can use: one report's fields, and each named verifier's recorded score. */
export function textVars(results, reportId) {
  const vars = {
    reports: results.reports.length,
    wrong: results.reports.filter((r) => !r.right).length,
    right: results.reports.filter((r) => r.right).length,
    checks: results.checks.length,
    budget_queries: results.budget.queries,
  };
  for (const [name, verifier] of Object.entries(results.verifiers)) {
    for (const key of ["correct", "catches", "false_alarms", "queries_per_report", "model_tokens_per_report"]) {
      vars[`${name}.${key}`] = fmt(verifier[key]);
    }
  }
  const report = results.reports.find((r) => r.id === reportId);
  if (report) {
    Object.assign(vars, {
      id: report.id, question: report.question, value: fmt(report.value), correct_value: fmt(report.correct_value),
      datasets: report.datasets.join(", "), note: report.note,
    });
  }
  return vars;
}
