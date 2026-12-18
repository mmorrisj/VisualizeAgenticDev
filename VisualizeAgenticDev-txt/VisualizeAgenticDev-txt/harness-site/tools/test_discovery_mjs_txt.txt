// Optional development check: node harness-site/tools/test_discovery.mjs
// No npm install or browser required; does not participate in site runtime.
import assert from 'node:assert/strict';
import { readFileSync } from 'node:fs';
import {
  PARTS, answerText, budgetSegments, callText, callsUpTo, compareKey, designId, fill, inputSoFar, narrativeVars,
  outcomeKey, placeholders, received, sandboxVars, sessionById, sessionFor,
} from '../assets/js/discovery-model.js';

const load = (name) => JSON.parse(readFileSync(new URL(`../content/${name}.json`, import.meta.url)));
const results = load('discovery-results');
const content = load('discovery');
const perBlock = content.tokens_per_block;
let cases = 0;

// Every combination of the three settings, on every question, has exactly one recorded session.
for (const question of results.questions) {
  for (const resultsSetting of ['few', 'everything']) {
    for (const shows_notes of [true, false]) {
      for (const has_notes of [true, false]) {
        cases++;
        const settings = { results: resultsSetting, shows_notes, has_notes };
        const session = sessionFor(results, settings, question.id);
        assert(session, `no session for ${designId(settings)} on ${question.id}`);
        assert.equal(session.design, designId(settings));
        assert.equal(outcomeKey(session), session.outcome);

        // The pile's blocks are the session's input, within half a block for each part.
        const segments = budgetSegments(session, session.requests, perBlock);
        for (const part of PARTS) {
          const blocks = segments.filter((s) => s.part === part).reduce((n, s) => n + s.blocks, 0);
          assert(Math.abs(blocks * perBlock - session.split[part]) <= perBlock / 2, `${session.design}/${question.id} ${part}`);
        }
        assert.equal(inputSoFar(session, session.requests), session.input_tokens);
        assert.deepEqual(budgetSegments(session, 0, perBlock), []);
        // Stepping forward only ever adds blocks, so Back and Next agree.
        let before = 0;
        for (let upto = 1; upto <= session.requests; upto++) {
          const count = budgetSegments(session, upto, perBlock).reduce((n, s) => n + s.blocks, 0);
          assert(count >= before);
          before = count;
        }

        // A session always has something to say where its answer goes.
        const answer = answerText(session, content, results);
        assert(answer.length > 0 && !/undefined|null|\{/.test(answer), answer);
        if (session.outcome === 'limit') assert(answer.includes('60,000'), answer);
        else assert(answer.includes(session.answer), answer);
      }
    }
  }
}
assert.equal(cases, results.sessions.length);

// The narrative: three designs on one question, and every placeholder in its text is a measured figure.
const narrative = content.narrative;
const vars = narrativeVars(results, content);
assert.equal(narrative.designs.length, 3);
const byKey = Object.fromEntries(narrative.designs.map((d) => [d.key, sessionById(results, d.id, narrative.question)]));
for (const [key, session] of Object.entries(byKey)) assert(session, `narrative design ${key} has no session`);

const templates = [content.block_scale, content.scope_note, ...Object.values(content.scene),
  ...Object.values(content.outcomes), ...Object.values(content.received), ...content.steps.map((s) => s.text)];
const local = new Set(['answer', 'limit', 'max_requests', 'requests', 'input', 'chars', 'removed', 'listed', 'datasets']);
templates.push(content.predict.question_text, content.predict.reveal, ...content.predict.choices);
for (const template of content.steps.map((s) => s.text).concat([content.block_scale, content.scope_note,
  content.predict.question_text, content.predict.reveal, ...content.predict.choices])) {
  for (const name of placeholders(template)) assert(name in vars, `no measured figure for {${name}}`);
  const text = fill(template, vars);
  assert(!/\{[a-z_.]+\}/.test(text) && !/undefined|NaN/.test(text), text);
}
for (const template of templates) {
  for (const name of placeholders(template)) assert(name in vars || local.has(name), `unknown placeholder {${name}}`);
}

// Each step refers to requests and tool calls that were recorded.
content.steps.forEach((step, i) => {
  for (const [key, shown] of Object.entries(step.state.shown)) {
    assert(byKey[key], `step ${i + 1} names design ${key}`);
    assert(shown === 'all' || (Number.isInteger(shown) && shown >= 0 && shown <= byKey[key].requests), `step ${i + 1} ${key}`);
  }
  const receive = step.state.receive;
  if (receive) {
    assert(byKey[receive.design], `step ${i + 1} receive names ${receive.design}`);
    if (!receive.final) assert(byKey[receive.design].calls[receive.call], `step ${i + 1} call ${receive.call}`);
  }
  const panel = received(results, content, narrative.question, receive && { ...receive, design: narrative.designs.find((d) => d.key === receive.design).id });
  assert(panel.heading && panel.text && !/undefined/.test(panel.text + panel.size + panel.call));
});

// The signature moment, as recorded: one design runs out of budget, the cheapest one is wrong, one is right.
assert.equal(byKey.naive.outcome, 'limit');
assert.equal(byKey.trap.outcome, 'trap');
assert.equal(byKey.right.outcome, 'correct');
assert(byKey.trap.input_tokens < byKey.right.input_tokens && byKey.right.input_tokens < byKey.naive.input_tokens);
assert(byKey.naive.input_tokens > results.limits.max_input_tokens);
assert(!byKey.trap.calls[0].excerpt.includes(vars.right_dataset), 'the right dataset should be missing from design two\'s search');
assert(byKey.right.calls[0].excerpt.includes('note:'));
assert.equal(callText(byKey.trap.calls[0]), 'search_catalog(query: "orders placed 2026")');
assert.equal(vars['trap.first'], vars.trap_dataset);

// The predict question: notes written but not shown. The recording must bear out what the reveal says.
const predicted = sessionById(results, content.predict.design, content.predict.question);
assert.equal(predicted.outcome, 'trap');
assert.equal(vars['predict.answer'], vars['trap.answer']);
assert(predicted.calls[0].excerpt.includes(vars.right_dataset), 'the right dataset should be found once notes are written');
assert(!predicted.calls[0].excerpt.includes('note:'), 'and its note should not be shown');
assert.equal(new Set(content.predict.choices.map((c) => fill(c, vars))).size, content.predict.choices.length);

// The sandbox: every setting has its labels, every outcome and every kind of change has an explanation.
const sandbox = content.sandbox;
const settingsList = [];
for (const r of sandbox.controls.results.options) for (const s of sandbox.controls.shows_notes.options) for (const h of sandbox.controls.has_notes.options) {
  settingsList.push({ results: r.value, shows_notes: s.value, has_notes: h.value });
}
assert.equal(settingsList.length, results.designs.length);
assert(sessionFor(results, sandbox.default, sandbox.default.question), 'the sandbox default must be a recorded session');
let comparisons = 0;
const seenKeys = new Set();
for (const question of results.questions) {
  assert(sandbox.controls.question.kinds[question.kind], `no label for question kind ${question.kind}`);
  for (const a of settingsList) {
    const before = { settings: a, session: sessionFor(results, a, question.id) };
    const sv = sandboxVars(results, before.session);
    const explained = fill(sandbox.explain[before.session.outcome], sv);
    assert(explained && !/\{[a-z_.]+\}|undefined|NaN/.test(explained), explained);
    if (before.session.outcome !== 'limit') assert(explained.includes(String(before.session.answer)));
    assert.equal(callsUpTo(before.session, 0).length, 0);
    assert.equal(callsUpTo(before.session, before.session.requests).length, before.session.calls.length);
    for (const b of settingsList) {
      comparisons++;
      const after = { settings: b, session: sessionFor(results, b, question.id) };
      const key = compareKey(before, after, question);
      seenKeys.add(key);
      assert(sandbox.compare[key], `no explanation for ${key}`);
      assert(!/\{[a-z_.]+\}/.test(fill(sandbox.compare[key], sandboxVars(results, after.session))));
      const same = before.session.outcome === after.session.outcome;
      assert.equal(key.startsWith('now-'), !same && designId(a) !== designId(b));
      if (designId(a) === designId(b)) assert.equal(key, 'unchanged');
      // Notes that exist but are not shown: said so exactly when that is why the wrong answer stayed.
      const hidden = designId(a) !== designId(b) && same && after.session.outcome === 'trap' && b.has_notes && !b.shows_notes;
      assert.equal(key === 'unchanged-notes-hidden', hidden, `${designId(a)} -> ${designId(b)} on ${question.id}`);
      if (same && after.session.outcome === 'limit' && designId(a) !== designId(b)) assert.equal(key, 'unchanged-limit');
    }
  }
}
for (const key of Object.keys(sandbox.compare)) {
  if (key !== 'now-wrong') assert(seenKeys.has(key), `the explanation for ${key} is never used`);
}

console.log(`discovery model: ${comparisons} setting changes explained;`);
console.log(`discovery model: ${cases} sessions and ${content.steps.length} narrative steps passed`);
