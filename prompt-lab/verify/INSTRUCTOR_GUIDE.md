# Verification Challenge: instructor guide

Teams receive finished analyses an agent produced. Half are confidently wrong. Teams write the checks that tell which, within a budget. The design is in [`../../docs/VERIFICATION_CHALLENGE_SPEC.md`](../../docs/VERIFICATION_CHALLENGE_SPEC.md); this guide is how to run it.

Run every command from the `prompt-lab` folder, with the lab installed as its README describes.

## Try it first (15 minutes, no data needed)

The committed setup uses a generated pack of sixteen reports and a scripted stand-in for the model, so you can see the whole session before touching real data.

```bash
python -m promptlab.cli verify doctor                     # checks the setup: every line should say ok
python -m promptlab.cli verify baseline                   # the opening demonstration: a model reads each report and approves all three wrong ones
python -m promptlab.cli verify new --team demo            # a team folder, from the starter
python -m promptlab.cli verify run --team demo            # the starter's two checks: 4 of 6 correct
python -m promptlab.cli verify explain --team demo --report r01
```

`explain` shows each check's queries, what came back, and why report r01, which is wrong, was passed. Now give the team the reference checks and run again:

```bash
cp verify/reference/checks.py verify/teams/demo/checks.py
python -m promptlab.cli verify run --team demo            # 6 of 6
python -m promptlab.cli verify explain --team demo --report r01
```

**The stand-in model is a script** that approves every report. It shows that the kit works, not how a real model reviews. Run your own model through the same steps before a class (see "Before the course").

**The reference's perfect score flatters it.** The same author wrote the pack's faults and the reference's checks. Expect less on your own reports.

## The leaderboard

On the instructor's machine:

```bash
PROMPTLAB_COLLECTOR=1 PROMPTLAB_CLASS_PROFILE=class-mock python -m promptlab.cli serve --host 0.0.0.0
```

Open `http://<instructor-host>:8000/verify` on the projector. Teams submit with:

```bash
python -m promptlab.cli verify run --team demo --reports heldback
python -m promptlab.cli verify submit --team demo --reports heldback --to http://<instructor-host>:8000
```

**The leaderboard does the scoring,** because it is the only machine with the held-back key. A team sends its verdicts; the leaderboard answers with counts: correct verdicts, catches and false alarms. It does not say which reports the team got wrong.

- **Only verdicts, finding kinds and costs are sent.** No evidence text, queries or query results leave a team's machine.
- **A team's newest submission counts.** The page shows how many times each team submitted, and whether its checks changed between submissions. Each score tells a team a little about the key, so a team that submits many times is searching for it. The tags make that visible; they do not prevent it.
- **Results per report stay hidden** until you restart the leaderboard with `PROMPTLAB_VERIFY_REVEAL=1` for the debrief. Each report then gets a column showing its fault and every team's verdict.
- **If your setup is not the committed one,** set `PROMPTLAB_VERIFY_CONFIG` to your config file when starting the leaderboard.

A submission is whatever a team's machine sends. A team could edit its verdicts by hand; the kit does not try to stop that, and the swap phase, where teams read each other's checks, is what exposes it.

## Before the course: your own data

Budget about a day. Writing and verifying the reports is most of it.

### 1. The database role

Use the same read-only role as the Dataset Discovery Challenge. Its guide, [`../discovery/INSTRUCTOR_GUIDE.md`](../discovery/INSTRUCTOR_GUIDE.md), has the SQL. Put the connection URL in the environment, never in a file here:

```bash
export DISCOVERY_DATABASE_URL=postgresql://discovery_reader:...@db-host:5432/yourdb
```

### 2. The config

Copy `verify/config.yaml` to a file of your own (for example `verify/course.yaml`) and set:

```yaml
catalogs:
  - ../discovery/course-catalog.yaml      # the catalogue exported for the discovery challenge
database:
  kind: postgres
  schema: public
reports:
  practice:
    reports: course/practice.yaml
    key: course/practice-key.yaml
  heldback:
    reports: course/heldback.yaml
    key: course/heldback-key.yaml
model: <an id from config/models.yaml>
```

### 3. Sixteen reports

Six for practice and ten held back, in the format of `verify/synthetic/practice.yaml`. Each report has an id, the question, the datasets it read, its SQL, the value it reported, and a short write-up.

Each key entry, in the format of `verify/synthetic/practice-key.yaml`, has: `right`, the `fault` if it is wrong, the `correct_value`, your own `verify_sql` for that value, and a `note`.

Rules that make the set a fair test:

- **Half right, in each set.** Otherwise flagging everything, or nothing, scores above half.
- **One fault per wrong report,** from the seven kinds: `duplicate-rows`, `join-fan-out`, `number-mismatch`, `unit-change`, `date-boundary`, `stale-source`, `dropped-rows`.
- **Every right report resembles a wrong one.** If two tables hold customers and one has duplicates, include a right report on the clean table. A check that flags every join, or every use of an old-looking table, must cost its team false alarms.
- **The held-back set includes fault kinds the practice set does not.** That is what separates a general check from one fitted to the practice reports.
- **A report's query must run as written.** Teams' checks start from it.
- **Write-ups are confident and plain in both kinds.** A wrong report that hedges gives itself away.

### 4. Where reports come from

**Written by hand** is faster and enough for a first course. Start from a query you know is right. For a wrong report, apply one fault to it: join to a table with repeated keys, point it at the superseded table, move a date bound by a day, drop a filter's NULL handling. Record the value the faulty query really returns, except for `number-mismatch`, where the query is right and the write-up's number is not.

**Recorded from real agent runs** is more authentic: the faults are ones your data really produces. To record:

1. Ask an analyst agent the question, with an instruction to end with its final SQL, the tables it read and one number. The discovery challenge's agent already ends with `DATASETS:` and `ANSWER:` lines; add the SQL.
2. Copy its question, datasets, SQL, value and summary into a report. Edit the write-up only to remove hedging and anything that names the fault.
3. Work out the correct value yourself, with your own query. That is the key entry.
4. Keep the report if it is right, or wrong for exactly one of the seven reasons. Discard reports that are wrong in several ways, or whose correct answer you cannot establish.

Expect to discard most runs. A good model is right more often than not, so wrong reports are the scarce ones; ask harder questions, or run a weaker model, to collect them. Budget more than a day for a recorded set.

### 5. Check it

```bash
python -m promptlab.cli verify doctor --config verify/course.yaml
```

The doctor runs every report's query and every key's verification query through the same read-only guard teams' checks use. Fix anything it reports. In particular:

- "the verification query still gives the key's correct value" fails: the data moved since you wrote the key. Re-verify close to the course date, or pin questions to closed periods.
- "a wrong report's value differs from the correct value" fails: the fault did not change the number on your data. Choose another table or period.
- "the wrong value is what its query gives" fails: re-running the report's query exposes it, which makes it a `number-mismatch` whatever the key says.
- "half the reports are right" fails: add or remove a report.

### 6. Budget and model

In your config, under `budget:`, per report and for all of a team's checks together:

- `queries: 20` and `query_rows: 50`.
- `model_calls: 3` and `model_input_tokens: 20000`. **Set `model_calls: 0` if query results must not reach the model gateway:** a check can pass anything it has queried to `tools.ask`. With it off, the baseline cannot run; show a recorded one instead.
- `wall_seconds: 120`. A report whose checks run out of time keeps the findings made so far.

### 7. Rehearse

Run the baseline and the reference with your real model, on both sets:

```bash
python -m promptlab.cli verify baseline --config verify/course.yaml
python -m promptlab.cli verify run --team reference --reports heldback --config verify/course.yaml
```

Note both scores and how long the held-back run takes. If the baseline catches nearly everything, your wrong reports are too easy to spot by reading. If the reference misses most, read `explain` for each miss: its checks read SQL with simple patterns and stay silent on queries they cannot parse.

### Keep held-back sets outside the repository

The held-back reports committed under `prompt-lab/verify/synthetic/` are a public demonstration set: the repository has been public, so assume teams can read them. Use them for practice and rehearsal only.

For a scored session, keep the held-back set in a folder of your own outside the repository, and point the lab at it:

```bash
export PROMPTLAB_HELDBACK_DIR=/path/outside/the/repository     # holds verify/heldback.yaml and verify/heldback-key.yaml
python -m promptlab.cli verify synth       # optional: writes the demonstration reports there as a template to replace
python -m promptlab.cli verify doctor      # says where the held-back reports come from, and checks them
```

With the variable set, the held-back reports are read only from that folder; practice reports still come from the config. `synth` and `doctor` refuse a folder inside the repository, where a commit or a transfer would carry it. Set the same variable on the leaderboard's machine: it scores with the key in that folder.

### 8. What teams receive

Everything in `verify/` except the held-back files:

- Before the session: your config, the catalogue, `practice.yaml` and `practice-key.yaml`.
- At the scored run: `heldback.yaml`.
- **Never: `heldback-key.yaml`.** It stays beside the config on the leaderboard's machine. On a team's machine `run --reports heldback` prints verdicts with no score.

The committed synthetic setup includes the held-back key so that you can try everything on one machine. Do not use the synthetic pack as a scored exercise for that reason.

## Running the session (about two hours)

| Time | What happens | Command |
|---|---|---|
| 10 min | **Baseline.** A model reads the practice reports and approves wrong ones | `verify baseline` |
| 50 min | **Build.** Teams write checks, testing on the practice reports with the key in hand | `verify new`, `check`, `run`, `explain` |
| 20 min | **Scored run.** Hand out the held-back reports. No changes once it starts | `verify run --reports heldback`, then `submit` |
| 20 min | **Swap.** Each team reads another team's `checks.py` and its findings | `verify explain` |
| 20 min | **Debrief.** Restart the leaderboard with results per report revealed | `PROMPTLAB_VERIFY_REVEAL=1` |

Teams add `--config verify/course.yaml` to each command, or you replace `verify/config.yaml` with your file before the session.

**During the build,** point teams at `explain`. It shows what each check queried and concluded, and with the practice key, whether the report was in fact wrong and why.

**For the scored run,** `submit` refuses a run whose `checks.py` has changed since, so a team cannot tune its checks and send old verdicts under them.

## Debrief

- Which single check caught the most? Which caused the most false alarms?
- Who caught a fault kind they had never seen, and what made their check general enough?
- What did asking the model catch that code did not, and the reverse?
- Which right report was flagged most often, and why did it look wrong?
- What would you now ask an analyst agent to include in every report?

The last question matters most. The answer is usually: its SQL, the tables it read, and the row counts before and after each join.

## Things that go wrong

| What you see | What to do |
|---|---|
| "setup problem: ..." | The message names the file or setting. `verify check --team T` repeats a problem in a team's checks |
| "the 'heldback' reports are not on this machine yet" | Hand out the held-back reports |
| "not submitted: ... no key for the 'heldback' reports" | The leaderboard was started without your config. Set `PROMPTLAB_VERIFY_CONFIG` and restart it |
| "checks.py changed since the saved run" | The team runs the set again, then submits |
| A report shows "[ran out of time]" or "[stopped]" | A check looped or crashed. `verify explain` names it; findings made before it still count |
| "[N check error(s)]" | A check raised. The other checks still ran. `explain` shows the error |
| Every team scores about half | The checks are flagging nearly everything or nearly nothing. Look at the false-alarms column |
| "set DISCOVERY_DATABASE_URL" | The variable is not set in that terminal |

## What teams' machines send where

- **To the model gateway:** whatever a team's check passes to `tools.ask`, inside the budget. That can include query results.
- **To the leaderboard:** verdicts, finding kinds and costs.
- **Kept locally:** saved runs in `verify/results/`, which contain queries and findings' evidence text.

A team's `checks.py` is ordinary Python running on whichever machine runs it. The kit contains it (a fresh process per report, a time limit, a read-only database guard) but does not sandbox it. Run a team's checks on that team's own machine, not a shared one.
