// Optional development check: node harness-site/tools/test_verify.mjs
// No npm install or browser required; does not participate in site runtime.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import { changes, compareKeys, fill, outcome, score, textVars, verdicts } from '../assets/js/verify-model.js';

const load = (name) => JSON.parse(readFileSync(new URL(`../content/${name}.json`, import.meta.url)));
const results = load('verify-results');
const content = load('verify');
const all = results.checks.map((c) => c.id);
let cases = 0;

// The page's arithmetic gives the engine's own score for every named verifier.
for (const [name, verifier] of Object.entries(results.verifiers)) {
  const worked = score(results, verifier.checks);
  for (const key of ['reports', 'correct', 'catches', 'wrong_reports', 'false_alarms', 'right_reports', 'named_fault',
    'queries_per_report', 'model_tokens_per_report']) {
    cases++;
    assert.equal(worked[key], verifier[key], `${name}.${key}`);
  }
}

// Every one of the 1,024 verifiers: counts are consistent, and every change from it has words.
for (let mask = 0; mask < 2 ** all.length; mask++) {
  const enabled = all.filter((_, i) => mask & (1 << i));
  const s = score(results, enabled);
  const rows = verdicts(results, enabled);
  assert.equal(s.correct, s.catches + (s.right_reports - s.false_alarms));
  assert.equal(rows.filter((r) => r.flagged).length, s.catches + s.false_alarms);
  for (const row of rows) assert(row.flagged === (row.by.length > 0));
  for (const id of all) {
    cases++;
    const next = enabled.includes(id) ? enabled.filter((c) => c !== id) : [...enabled, id];
    const keys = compareKeys(results, enabled, next);
    assert(keys.length > 0);
    const moved = changes(results, enabled, next);
    for (const key of keys) {
      const sentence = fill(content.sandbox.compare[key], { ids: (moved[key] || []).join(', ') });
      assert(sentence && !/\{[a-z]/.test(sentence), `${key}: ${sentence}`);
    }
    // Switching a check on can only add flags; switching it off can only remove them.
    if (enabled.includes(id)) assert.equal(moved.caught.length + moved.alarmed.length, 0);
    else assert.equal(moved.lost.length + moved.cleared.length, 0);
  }
}

// The narrative's claims, from the recorded outcomes.
assert.equal(outcome(results, 'r01', 'check_model_review').finding, null);
assert.equal(outcome(results, 'r01', 'check_number_matches').finding, null);
assert.equal(outcome(results, 'r01', 'check_join_fan_out').finding.kind, 'join-fan-out');
assert(outcome(results, 'r05', 'check_flags_every_join').finding);
assert.equal(outcome(results, 'r05', 'check_join_fan_out').finding, null);
assert.deepEqual(compareKeys(results, [], ['check_model_review']), ['nothing-dearer']);
assert.deepEqual(compareKeys(results, ['check_join_fan_out'], ['check_join_fan_out', 'check_flags_every_join']), ['alarmed']);
assert.deepEqual(compareKeys(results, ['check_flags_every_join'], []), ['lost', 'cleared']);

// Every piece of text the page fills comes out with no placeholder left in it.
const local = { evidence: 'x', fault: 'x', correct: 1, ids: 'x', n: 1, total: 1, queries: 1, tokens: 1 };
const strings = (value) => (typeof value === 'string' ? [value]
  : value && typeof value === 'object' ? Object.values(value).flatMap(strings) : []);
for (const string of strings(content)) {
  cases++;
  const filled = fill(string, { ...textVars(results, 'r01'), ...local });
  assert(!/\{[a-z0-9_.-]+\}/.test(filled), filled);
}

console.log(`verify model: ${cases} cases passed`);
