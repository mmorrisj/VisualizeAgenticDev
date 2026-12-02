/*
  discovery-model.js: pure functions for the "Finding the right data" page.

  No DOM and no fetch, so tools/test_discovery.mjs can check them with Node.
  The page (discovery.js) draws what these return.

  Data comes from content/discovery-results.json: recorded sessions of the
  Dataset Discovery Challenge's engine, one per tool design and question.
*/

/** The three parts of a request's input, in the order they are stacked, and the role each is drawn as. */
export const PARTS = ["fixed", "conversation", "tool_results"];
export const PART_ROLE = { fixed: "system", conversation: "model", tool_results: "result" };

const fmt = (n) => Math.round(n).toLocaleString("en-US");

/** A design's id from the three settings a student can change. */
export function designId({ results, shows_notes, has_notes }) {
  return [results, shows_notes ? "shown" : "hidden", has_notes ? "notes" : "none"].join("-");
}

export function sessionById(results, design, question) {
  return results.sessions.find((s) => s.design === design && s.question === question) || null;
}

export function sessionFor(results, settings, question) {
  return sessionById(results, designId(settings), question);
}

export function outcomeKey(session) {
  return session.outcome;
}

/**
 * A session's budget as blocks, up to and including request `upto` (0 shows nothing).
 *
 * The engine's limit is on the input a session sends in total, so each
 * request adds its whole input to the pile. Blocks are counted from the
 * running total of each part, which keeps the pile's size right however the
 * rounding falls on any one request.
 *
 * Returns [{ request, part, role, blocks }] in the order the blocks are stacked.
 */
export function budgetSegments(session, upto, tokensPerBlock) {
  const segments = [];
  const running = { fixed: 0, conversation: 0, tool_results: 0 };
  const drawn = { fixed: 0, conversation: 0, tool_results: 0 };
  session.per_request.slice(0, upto).forEach((request, i) => {
    for (const part of PARTS) {
      running[part] += request[part];
      const blocks = Math.round(running[part] / tokensPerBlock) - drawn[part];
      drawn[part] += blocks;
      if (blocks > 0) segments.push({ request: i + 1, part, role: PART_ROLE[part], blocks });
    }
  });
  return segments;
}

/** Input sent in the first `upto` requests. */
export function inputSoFar(session, upto) {
  return session.per_request.slice(0, upto).reduce((total, r) => total + r.total, 0);
}

/** Replace {name} placeholders. Unknown names are left in place so a check can find them. */
export function fill(template, vars) {
  return template.replace(/\{([a-z_.]+)\}/g, (whole, name) => (name in vars ? String(vars[name]) : whole));
}

/** The names of the placeholders a template uses. */
export function placeholders(template) {
  return [...template.matchAll(/\{([a-z_.]+)\}/g)].map((match) => match[1]);
}

/**
 * What a session answered, as a sentence. A session that stopped at a limit
 * has no answer; say why instead of showing nothing.
 */
export function answerText(session, content, results) {
  const template = content.outcomes[session.outcome];
  return fill(template, {
    answer: session.answer ?? "",
    limit: fmt(results.limits.max_input_tokens),
    max_requests: results.limits.max_requests,
  });
}

/** Figures about one session, named for use in text: "<key>.requests", "<key>.input", ... */
function sessionVars(key, session) {
  const search = session.calls.find((call) => call.tool === "search_catalog");
  const vars = {
    requests: session.requests,
    input: fmt(session.input_tokens),
    results: fmt(session.split.tool_results),
    result_share: Math.round((100 * session.split.tool_results) / session.input_tokens),
    largest: fmt(Math.max(...session.per_request.map((r) => r.total))),
    resends: session.requests - 1,
    answer: session.answer ?? "",
    dataset: session.queried.join(", "),
    why: session.why,
  };
  if (search) {
    Object.assign(vars, {
      search_chars: fmt(search.result_chars),
      removed: search.removed_chars === null ? "" : fmt(search.removed_chars),
      listed: search.results_listed,
      first: (search.excerpt.match(/^\[1\] (\S+)/m) || [])[1] || "",
    });
  }
  return Object.fromEntries(Object.entries(vars).map(([name, value]) => [`${key}.${name}`, value]));
}

/**
 * Every figure the narrative's text may use, measured from the recorded
 * sessions. Text in content/discovery.json holds placeholders, never numbers.
 */
export function narrativeVars(results, content) {
  const narrative = content.narrative;
  const question = results.questions.find((q) => q.id === narrative.question);
  const vars = {
    question: question.text,
    expected: question.answer,
    right_dataset: question.datasets[0].join(", "),
    trap_dataset: question.trap ? question.trap.dataset : "",
    trap_why: question.trap ? question.trap.why : "",
    datasets: results.catalogue.datasets,
    limit: fmt(results.limits.max_input_tokens),
    result_limit: fmt(results.limits.max_result_chars),
    tokens_per_block: content.tokens_per_block,
  };
  for (const design of narrative.designs) {
    Object.assign(vars, sessionVars(design.key, sessionById(results, design.id, narrative.question)));
  }
  // The predict question is about one more recorded session.
  if (content.predict) {
    Object.assign(vars, sessionVars("predict", sessionById(results, content.predict.design, content.predict.question)));
  }
  return vars;
}

/* Sandbox ------------------------------------------------------------------------ */

/** Figures about the session a student has chosen, for the sandbox's explanations. */
export function sandboxVars(results, session) {
  const question = results.questions.find((q) => q.id === session.question);
  return {
    answer: session.answer ?? "",
    expected: question.answer,
    queried: session.queried.join(" and "),
    right_dataset: question.datasets[0].join(" and "),
    trap_dataset: question.trap ? question.trap.dataset : "",
    trap_why: question.trap ? question.trap.why : "",
    why: session.why,
    requests: session.requests,
    input: fmt(session.input_tokens),
    results_tokens: fmt(session.split.tool_results),
    largest_chars: fmt(session.largest_result_chars),
    limit: fmt(results.limits.max_input_tokens),
    datasets: results.catalogue.datasets,
  };
}

/**
 * Which explanation applies after a student changes one setting.
 *
 * `before` and `after` are { settings, session } for the same question. A
 * change that leaves the outcome as it was still gets a reason: an earlier
 * step may have made the setting irrelevant.
 */
export function compareKey(before, after, question) {
  if (before.session.design === after.session.design) return "unchanged";
  const outcome = after.session.outcome;
  if (before.session.outcome !== outcome) return `now-${outcome}`;
  if (outcome === "limit") return "unchanged-limit";
  if (outcome === "correct" && !question.trap) return "unchanged-nothing-to-fix";
  if (outcome === "trap" && after.settings.has_notes && !after.settings.shows_notes) return "unchanged-notes-hidden";
  if (outcome === "trap" && after.settings.shows_notes && !after.settings.has_notes) return "unchanged-no-notes";
  return "unchanged";
}

/** The tool calls the agent has made by the time it has sent `upto` requests' replies. */
export function callsUpTo(session, upto) {
  const made = session.per_request.slice(0, upto).reduce((n, r) => n + r.calls.length, 0);
  return session.calls.slice(0, made);
}

/** One line describing a tool result's size, chosen by whether it was cut. */
export function receivedSize(call, content, results) {
  const template = call.cut ? content.received.size_cut : content.received.size;
  return fill(template, {
    chars: fmt(call.result_chars),
    removed: call.removed_chars === null ? "" : fmt(call.removed_chars),
    listed: call.results_listed ?? "",
    datasets: results.catalogue.datasets,
  });
}

/** A tool call as the agent wrote it: search_catalog(query: "orders placed 2026"). */
export function callText(call) {
  const args = Object.entries(call.input).map(([name, value]) => `${name}: ${JSON.stringify(value)}`);
  return `${call.tool}(${args.join(", ")})`;
}

/**
 * What the "what the agent received" panel shows for a narrative step.
 * `receive` is null, { design, call } or { design, final: true }.
 */
export function received(results, content, question, receive) {
  if (!receive) return { heading: content.received.nothing_heading, call: "", text: content.received.nothing, size: "" };
  const session = sessionById(results, receive.design, question);
  if (receive.final) {
    const stopped = session.final_message === "";
    return {
      heading: content.received.final_heading,
      call: "",
      text: stopped ? answerText(session, content, results) : session.final_message,
      size: "",
    };
  }
  const call = session.calls[receive.call];
  return {
    heading: content.received.heading,
    call: callText(call),
    text: call.excerpt + (call.excerpt.length < call.result_chars ? content.received.more : ""),
    size: receivedSize(call, content, results),
  };
}
