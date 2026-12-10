# Verification Challenge: build spec (v1)

An advanced, in-person exercise for the agentic development course. Teams receive finished analyses that an agent has already produced. Some are right and some are confidently wrong. Teams build the checks that tell which is which.

Read with [`DATASET_DISCOVERY_SPEC.md`](DATASET_DISCOVERY_SPEC.md), whose engine and synthetic data this reuses, and [`AGENT_PLAYBOOK.md`](AGENT_PLAYBOOK.md) for working conventions. Section 14 lists the questions still open.

---

## 1. Purpose

An agent that analyses data hands back a number, a query and a tidy explanation. Nothing about that package says whether the number is right. This exercise is about building what does.

**What it teaches:**

1. **A clean report is not evidence.** Wrong answers arrive with correct-looking SQL and a confident write-up.
2. **Asking a model "is this right?" mostly gets a yes.** A reviewer that only reads a report tends to agree with it.
3. **Checks that re-run things catch what reading cannot.** Run the query on a corrected copy of a table and see whether the number moves.
4. **False alarms have a cost.** A verifier that flags everything is as useless as one that flags nothing.

**Not a benchmark.** Sixteen reports on one catalogue, for teaching.

---

## 2. How it relates to what exists

- **The Dataset Discovery Challenge** asks whether an agent found the right data. This asks whether its answer is right once it has. They share a catalogue and three traps, and can run as one day: find the data in the morning, check the answer in the afternoon.
- **`docs/superpowers/plans/2026-11-23-verifier.md`** plans an instructor's reference verifier, built on another machine against real data, and measures it. This spec is the student exercise that plan does not cover, built here on synthetic data. That plan's differential checks are what a strong team should arrive at; its measured catch rate on real data is a natural benchmark for a room.
- **The engine is the Prompt Lab's.** Team folders, the read-only database guard for SQLite and PostgreSQL, the doctor, and the leaderboard are reused.

---

## 3. The material: recorded reports

A report is what an analyst agent handed back. Everyone verifies the same reports, so scores are comparable.

```yaml
- id: r07
  question: How many orders were placed in the second quarter of 2026?
  datasets: [orders_export_full]
  sql: >-
    SELECT COUNT(*) FROM orders_export_full
    WHERE placed_at >= '2026-04-01' AND placed_at < '2026-07-01'
  value: 125
  writeup: >-
    I counted orders by their placed date for April to June 2026 from the full
    orders export. There were 125 orders in the quarter.
```

**What a team sees:** the five fields above, and the catalogue.

**What a team does not see** is the key, held in a separate file: whether the report is right, the fault if it is wrong, the correct value, and the instructor's verification query. For practice reports the key is handed out; for held-back reports it is not.

### 3.1 Sixteen reports, half right

Each wrong report has exactly one fault.

| Fault | What happened | In practice set? |
|---|---|---|
| Duplicate rows | Counted from a table that repeats some rows | Yes |
| Join fan-out | A join multiplied rows before a sum or count | Yes |
| Number mismatch | The reported number is not what its own SQL returns | Yes |
| Unit change | A series switches unit part-way through, for example pounds to pence | Held back only |
| Date boundary | A period cut short by `<=` against a timestamp | Held back only |
| Stale source | A current-looking table that stopped being loaded | Held back only |
| Dropped rows | A filter or inner join silently removed rows with NULLs | Held back only |

- **Practice: six reports,** three right and three wrong, one of each practice fault.
- **Held back: ten reports,** five right and five wrong: the four held-back faults, and one practice fault again.

Four fault kinds never appear in practice. A verifier built as one check per practice fault catches one of the five wrong held-back reports. At best it scores six of ten, one more than passing everything, and the debrief should show that.

### 3.2 Right reports must be hard to tell from wrong ones

A right report is not a simpler report. The right ones include a join that does not fan out, a table whose duplicates are legitimate (two orders for the same amount on the same day), a series with a real step change that is not a unit change, and a table that is correctly empty for a recent period. Each exists to punish a check that is too eager.

---

## 4. What teams build

A verifier: a set of checks written in Python. The audience is data scientists, so code is the right medium. Section 14 asks whether a settings-only path is also needed.

```text
verify/teams/<team>/
└── checks.py        one function per check
```

```python
def check_number_matches(report, tools):
    """The reported number should be what the report's own SQL returns."""
    rows = tools.query(report.sql)
    if rows and float(rows[0][0]) != float(report.value):
        return tools.finding("number-mismatch", f"the SQL returns {rows[0][0]}, the report says {report.value}")
```

- **A check** is any function named `check_*`. It receives one report and the tools, and returns nothing or a finding.
- **A finding** has a kind (free text, or one of the fault names if the team wants credit for naming it) and a sentence of evidence.
- **The verdict** on a report is *flag* if any check returned a finding, otherwise *pass*.
- **A check that raises** counts as no finding. The error is recorded and shown to the team; it never crashes the run.

### 4.1 The tools a check gets

| Tool | What it does |
|---|---|
| `tools.query(sql)` | One read-only query, through the same guard as the discovery challenge. Returns rows, capped |
| `tools.tables(sql)` | The tables a query reads, from the database, without running it for its result |
| `tools.replace_table(sql, table, subquery)` | The same SQL with one table swapped for a subquery, for differential checks: for example the table with duplicates removed. A plain text substitution on the table's name; its limits are documented |
| `tools.catalog` | The catalogue: datasets, columns, row counts, descriptions |
| `tools.ask(prompt)` | One question to the model. Optional, counted, and limited |
| `tools.finding(kind, evidence)` | Builds the finding to return |

The starter folder has two working checks: the one above, and a model review that asks "is this report right?". Teams measure for themselves how little the second one catches.

### 4.2 Budget per report

| Limit | Default |
|---|---|
| Queries | 20 |
| Time for one query | 30 seconds |
| Rows returned by a query | 50 |
| Model calls | 3, and 20,000 input tokens |
| Wall time for all checks on one report | 120 seconds |

A check that asks for more gets an error it can catch. Reaching the wall time ends that report's checks; findings already returned stand.

---

## 5. Scoring

### 5.1 A team

1. **Correct verdicts**, out of the ten held-back reports: wrong reports flagged, right reports passed. This ranks first.
2. **Cost** breaks ties: queries per report, then tokens.
3. **Shown beside them, not ranked:**
   - catches (wrong reports flagged) and false alarms (right reports flagged), separately;
   - for each catch, whether a finding named the actual fault;
   - check errors and budgets reached.

Correct verdicts on a balanced set means flagging everything and flagging nothing both score five of ten.

### 5.2 Why naming the fault is not ranked

A verifier that flags a wrong report for the wrong reason still stopped a wrong number from being used. Naming the fault is shown because it separates understanding from luck, and it is what the debrief discusses.

---

## 6. Running the session

About two hours.

| Time | What happens |
|---|---|
| 10 min | **Baseline.** A model reviews the practice reports by reading them. The instructor shows which wrong ones it approved |
| 50 min | **Build.** Teams write checks, testing on the six practice reports with the key in hand |
| 20 min | **Scored run.** The ten held-back reports. No changes once it starts |
| 20 min | **Swap.** Teams read each other's checks and findings |
| 20 min | **Debrief** around the leaderboard |

**Debrief questions:**

- Which single check caught the most? Which caused the most false alarms?
- Who caught a fault kind they had never seen, and what made their check general enough?
- What did the model review catch that code did not, and the reverse?
- Which right report was flagged most often, and why did it look wrong?
- What would you now ask an analyst agent to include in every report?

The last question matters most. The answer is usually: its SQL, the tables it read, and the row counts before and after each join.

---

## 7. What the course owner prepares

For real data, on the secure system:

1. **Sixteen reports** in section 3's format. Two ways to get them:
   - **Recorded from real agent runs.** More authentic, and the faults are ones your data really produces. It needs an analyst agent that reports its SQL, as the orchestrator plan builds.
   - **Written by hand** from queries you know to be right and wrong. Faster, and enough for a first course.
2. **The key** for each: right or wrong, the fault, the correct value, and a verification query.
3. **Check the balance:** half right; every right report chosen to resemble a wrong one.
4. **Run the doctor** (section 10), then the baseline and the reference verifier with your real model.

Budget about a day, as for the discovery challenge. Reports recorded from real runs take longer to curate.

---

## 8. Data handling

- **Checks are team-written Python** running on the machine that runs them. They query through the read-only guard, with the discovery challenge's limits: read-only, blocked datasets refused, a statement timeout, a row cap, and no access to the database's own catalogue.
- **Query results stay on the team's machine,** unless a check passes them to `tools.ask`. What a team sends to the model is the team's choice, so `tools.ask` is limited in size and can be turned off for a course whose rows must not reach the gateway.
- **The leaderboard receives counts only:** verdicts, catches, false alarms, costs.
- **The held-back key never leaves the instructor's machine.** Teams' machines hold the held-back reports without it; scoring happens when the team submits its verdicts.

That last point differs from the discovery challenge, where a team scores itself. Here a team's machine cannot know the right verdicts, so the leaderboard computes the score from submitted verdicts and findings.

---

## 9. The synthetic pack

The kit must work with no real data.

- **The discovery challenge's synthetic catalogue is not changed.** A recorded site section depends on it.
- **A small pack of extra tables** is added alongside it in the same database, from a fixed seed: a revenue series that switches from pounds to pence, a feed that stopped loading, a table with legitimate repeats, a table with NULL foreign keys, and the pairs needed for a join that fans out and one that does not.
- **The sixteen reports are generated with the data.** Each wrong value is computed by running its faulty query, each right value by running the verification query. A report whose fault does not change the number fails generation.
- **Write-ups are plain templates,** deliberately as confident for wrong reports as for right ones.

The mock model plays the reviewer in the baseline: it approves every report. That is a script, and section 12 records what we expect a real model to do.

---

## 10. Architecture

```text
prompt-lab/
├── promptlab/verify/
│   ├── reports.py        reports and keys
│   ├── tools.py          the tools a check gets, with their budgets
│   ├── runner.py         load a team's checks, run them on each report, collect verdicts and findings
│   ├── score.py          section 5, from verdicts and a key
│   ├── synthetic.py      section 9's pack and its reports
│   └── kit.py            the course's setup, and the doctor's checks for this exercise
├── verify/
│   ├── config.yaml
│   ├── synthetic/        the pack's catalogue, practice reports with key, held-back reports, held-back key
│   ├── baseline/         the model-review verifier
│   ├── reference/        a good verifier, for instructors
│   └── teams/            one folder per team; _starter is the template
└── tests/test_verify.py
```

**Reused from the discovery challenge without change:** the database guards for SQLite and PostgreSQL, the catalogue, the hard limits, the leaderboard's storage and page pattern, the team-folder conventions, and the design-fingerprint check.

**Commands:**

```text
prompt-lab verify new --team T                  a team folder from the starter
prompt-lab verify check --team T                do the checks load?
prompt-lab verify run --team T                  the practice reports, with the key: verdicts, findings, score
prompt-lab verify run --team T --reports heldback    verdicts and findings only; no score on this machine
prompt-lab verify submit --team T --to URL      send held-back verdicts to the leaderboard, which scores them
prompt-lab verify explain --team T --report r07 one report: each check, its queries, its finding or error
prompt-lab verify baseline                      the opening demonstration
prompt-lab verify doctor                        instructors: is the setup sound?
```

**The doctor** checks, against the configured database, that every report's SQL runs, that each right report's value matches its verification query, that each wrong report's value differs from the correct one, and that the set is balanced.

---

## 11. The reference verifier

For instructors, and the target a strong team approaches.

| Check | Catches |
|---|---|
| Re-run the SQL | Number mismatch |
| Re-run with each table's exact duplicate rows removed | Duplicate rows |
| For each join, is the joined key unique on the side being counted from? | Join fan-out |
| Does the newest row in each table reach the period the question asks about? | Stale source |
| Does a numeric series change scale by a round factor part-way through? | Unit change |
| Is a date compared with `<=` against a column that holds times? | Date boundary |
| Do the rows before a join or filter outnumber those after, with NULLs in the key? | Dropped rows |

It is expected to be imperfect. The done-when in section 13 sets a floor, not a ceiling, and the reference's own misses and false alarms are part of the debrief.

---

## 12. What we expect to see

Written before any team has tried it.

| # | Expectation | What would contradict it |
|---|---|---|
| E1 | A model that only reads the reports approves most of the wrong ones | It flags most wrong reports without flagging the right ones |
| E2 | Teams' first verifiers catch the practice faults and miss most held-back ones | Held-back scores match practice scores |
| E3 | The most common false alarm is the legitimate-duplicates report | Another right report is flagged more often |
| E4 | Differential checks (re-run on a corrected table) generalize to unseen faults better than pattern checks on the SQL text | Text patterns generalize as well |
| E5 | Adding a model review to code checks raises false alarms more than catches | It adds catches at no cost |

---

## 13. Build phases

Each phase ends with a pull request and a stop for review.

| Phase | Deliverable | Done when |
|---|---|---|
| V1 | The synthetic pack and its sixteen reports with keys; the check tools and their budgets; the runner; scoring from verdicts and a key | The generator fails if any fault leaves the number unchanged; every budget has a test; a check that raises or loops cannot crash or stall a run |
| V2 | Team folders and the starter; the commands; the baseline and reference verifiers; the mock reviewer | On the synthetic pack the baseline scores five of ten, and the reference scores at least eight of ten with no false alarms |
| V3 | Leaderboard scoring of submitted verdicts; the doctor; an instructor guide; notes for recording reports from real agent runs | A whole mock session runs from baseline to leaderboard; the held-back key is never read on a team's side; the guide has been followed from a clean checkout |
| Real data | Done by the course owner: the reports, the key, the doctor, a rehearsal with a real model | The baseline's and the reference's scores on real reports are known |

### As built in phase V1

- **Checks run in a separate process per report,** started fresh each time. A check that raises is recorded and the next one runs. A check that loops is stopped at the report's wall time and earlier findings stand. A check that kills the process ends only that report. A check cannot carry state from one report to the next. Each of these has a test.
- **`tools.tables(sql)` reads the tables from the database without running the query:** a compile on SQLite, the plan on PostgreSQL. Both database classes gained a `tables` method for it.
- **`tools.replace_table` is a text substitution, not a SQL parser.** It keeps an existing alias, leaves `table.column` references alone, and does not touch longer names that contain the table's name. It can be wrong for a table name that is also a column name or appears inside a string; its docstring says so.
- **A refused query still spends budget.** Otherwise a check could probe without limit.
- **The pack adds six tables** beside the discovery challenge's 200, which are unchanged. The sixteen reports and both keys are generated; a test fails if the committed files drift from the generator.
- **Generation refuses** a fault that leaves the number unchanged, and a "right" report whose query disagrees with its verification. Both refusals have a test.
- **Submitted verdicts carry finding kinds and costs, never evidence text.** Scoring normalizes fault names on the receiving side, so `Duplicate Rows` and `duplicate_rows` both match.
- **The mock reviewer approves everything.** It stands in for the reading reviewer of the baseline; expectation E1 is about what a real model does.

### As built in phase V2

- **Commands:** `new`, `check`, `run`, `explain`, `baseline` and `synth` under `prompt-lab verify`.
- **The runner was reworked.** Each report's checks now run in a fresh interpreter started as its own command, not as a copy of the caller. The V1 approach re-ran whatever script had started it, which failed when there was none to re-run. What a check prints is discarded, so it cannot be mistaken for the runner's own messages; a test tries to forge them.
- **On the synthetic pack the baseline scores five of ten and the reference ten of ten, with no false alarms.** The reference also scores ten of ten on packs generated from six other seeds.
- **Read that reference score with care.** The same author wrote the faults and the checks, so it measures that the checks work as intended, not how a verifier does on faults nobody planted. Section 11's "expected to be imperfect" still applies to real data, and the rehearsal there is what will show it.
- **The reference reads SQL with regular expressions and stays silent on what it cannot read.** A test gives it a query with nested subqueries and no aliases; it raises nothing and flags nothing.
- **`explain` shows each check's queries, in order, with what came back and the finding or error.** It shows the key's verdict only when the key is on the machine.
- **Without the key, `run` prints verdicts only.** A test removes the held-back key and confirms nothing in the output reveals right or wrong.
- **Each saved run records a fingerprint of the checks that produced it,** for V3's submission.
- **The starter** has two checks. On the practice set it catches one fault of three; on the held-back set, none of five.

### As built in phase V3

- **Commands:** `submit` and `doctor` join the others. The instructor guide is `prompt-lab/verify/INSTRUCTOR_GUIDE.md`; its trial steps were followed from a clean copy of the repository, with a running leaderboard.
- **The leaderboard scores.** A team sends verdicts, finding kinds and costs; the leaderboard reads the key from its own setup (`PROMPTLAB_VERIFY_CONFIG`) and answers with counts only. It never says which reports a team got wrong, and the key is never sent anywhere. The page is `/verify`.
- **The held-back key is never read on a team's side.** The whole-session test removes it from the team's copy, runs the scored run and submits; the score comes back from the leaderboard.
- **Each score a team sees tells it a little about the key.** A team that changes one verdict and resubmits learns whether that verdict was right. The kit does not prevent this. It shows how many times each team submitted and whether its checks changed between submissions, and `submit` refuses a run whose checks have changed since. A hand-edited submission is likewise possible; the swap phase is what exposes it.
- **Results per report are hidden on the page** until the leaderboard is started with `PROMPTLAB_VERIFY_REVEAL=1`, for the debrief.
- **A report with no submitted verdict counts as passed,** and the page says how many a team left out. Two verdicts for one report are refused.
- **The doctor** checks what section 10 lists, and also: that the role cannot write, that every report has a key entry, that a wrong report's value is what its own query returns unless the fault is number-mismatch, and that a number-mismatch really is one. On the synthetic pack it makes 47 checks.
- **Recording reports from real agent runs** is described in the guide's step 4. No code supports it yet: it is a manual procedure until the orchestrator plan's analyst agent exists on the real system.
- **`baseline` refuses to run when `budget.model_calls` is 0,** instead of reporting that the model approved everything.

### On the companion site

The site's section 10, "Checking the answer", draws ten recorded checks on the six practice reports (`docs/BUILD_SPEC.md` section 6.10). `promptlab/verify/demo.py` records them. The held-back reports are never recorded or published. The page gives away the practice key and the reference's ideas, so show it after teams have built their checks.

The reference checks now write numbers in full (`8,353,407`, not `8.35341e+06`) in their evidence.

Nothing in V1 to V3 needs the real data.

---

## 14. Open questions for the course owner

1. **Python for every team?** If some attendees do not program, a settings-only path is needed: choosing and configuring ready-made checks. It would be a fourth phase.
2. **Recorded or hand-written reports** for the real-data version (section 7)? Recording needs the orchestrator plan to have run on your system.
3. **May query results reach the model gateway** through `tools.ask`? If not, it is turned off and the baseline uses reports' text only, which it does anyway.
4. **One day with the discovery challenge, or separate sessions?** Together, the afternoon can verify answers from the morning's own agents.
5. **Should the leaderboard show false alarms as prominently as catches?** The spec ranks by correct verdicts, which weighs them equally. A course that cares more about never passing a wrong number would weigh catches higher.
