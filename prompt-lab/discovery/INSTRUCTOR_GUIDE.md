# Dataset Discovery Challenge: instructor guide

Teams get questions but are not told which dataset answers them. They design the tools and catalogue notes that let an agent find the right data, within a budget. The design is in [`../../docs/DATASET_DISCOVERY_SPEC.md`](../../docs/DATASET_DISCOVERY_SPEC.md); this guide is how to run it.

Run every command from the `prompt-lab` folder, with the lab installed as its README describes.

## Try it first (15 minutes, no data needed)

The committed setup uses a generated catalogue of 200 small tables and a scripted stand-in for the model, so you can see the whole session before touching real data.

```bash
python -m promptlab.cli discovery doctor                  # checks the setup: every line should say ok
python -m promptlab.cli discovery baseline                # the opening demonstration: every session hits its limit
python -m promptlab.cli discovery new --team demo         # a team folder, from the starter
python -m promptlab.cli discovery run --team demo         # default settings, no notes: 2 of 6 correct
python -m promptlab.cli discovery log --team demo --question p2
```

The log shows the agent searching, picking `orders_export_full`, and answering confidently from the wrong dataset. Now give the team the reference notes and run again:

```bash
cp discovery/reference/notes.yaml discovery/teams/demo/notes.yaml
python -m promptlab.cli discovery run --team demo         # 6 of 6
```

That jump, from notes alone, is what teams should discover for themselves.

**The stand-in model is a script.** It shows that the kit works, not how a real model behaves. Run your own model through the same steps before a class (see "Before the course").

## The leaderboard

On the instructor's machine:

```bash
PROMPTLAB_COLLECTOR=1 PROMPTLAB_CLASS_PROFILE=class-mock python -m promptlab.cli serve --host 0.0.0.0
```

Open `http://<instructor-host>:8000/discovery` on the projector. Teams submit with:

```bash
python -m promptlab.cli discovery submit --team demo --questions heldback --to http://<instructor-host>:8000
```

Only counts and names are sent: correct sessions, tokens, and which trap a team fell into. No query results, prompts or answers leave a team's machine. A team's newest submission replaces its earlier one.

## Before the course: your own data

Budget about a day. Writing and verifying the questions is most of it.

### 1. A read-only database role

This role is the real protection; the kit's own checks sit on top of it.

```sql
CREATE ROLE discovery_reader LOGIN PASSWORD '...';
GRANT USAGE ON SCHEMA public TO discovery_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA public TO discovery_reader;
-- For any dataset teams must never query:
REVOKE ALL ON sensitive_table FROM discovery_reader;
```

Put its connection URL in the environment, never in a file here:

```bash
export DISCOVERY_DATABASE_URL=postgresql://discovery_reader:...@db-host:5432/yourdb
pip install "psycopg[binary]"       # the PostgreSQL driver; already in requirements.lock
```

### 2. The catalogue

Copy `discovery/config.yaml` to a file of your own (for example `discovery/course.yaml`) and set:

```yaml
database:
  kind: postgres
  schema: public
```

Then export a starting catalogue from the database's own metadata:

```bash
python -m promptlab.cli discovery export-catalog --config discovery/course.yaml --out discovery/course-catalog.yaml
```

It lists every table and materialized view with its columns, its comment if it has one, and a row count. Review it:

- **Leave descriptions thin.** Improving them is the teams' job. Do not tidy the catalogue.
- **Mark anything that must never be queried** by changing its `blocked: false` to `blocked: true`. It stays in the catalogue as a distractor. Do this for every table the role has no grant on, or the doctor will report it.
- **Datasets should be tables or materialized views.** A plain view is reported as the tables underneath it, which confuses scoring. If a question needs a view, name its base tables as the acceptable datasets.

Point `catalog:` in your config at the file.

### 3. The questions

Write eight, in this mix, in the format of `discovery/synthetic/practice.yaml` (you can leave out the `mock` block):

| Kind | Count | How to find one |
|---|---|---|
| Straightforward | 2 | One dataset with an honest name |
| Misleading | 3 | A table and its archived predecessor; a raw table and a deduplicated one; two systems that both record "customers"; a rollup that disagrees with its source |
| Needs two datasets | 2 | A join across datasets that do not reference each other by name |
| Unanswerable | 1 | Something the estate looks as if it should hold, and does not |

For each question record the answer, every acceptable set of datasets, your own verification query, and for misleading ones the trap dataset and why it is wrong.

Put three in a practice file (one straightforward, one misleading, one two-dataset) and five in a held-back file. **Keep the held-back file off teams' machines until the scored run.**

### Keep held-back sets outside the repository

The held-back questions committed under `prompt-lab/discovery/synthetic/` are a public demonstration set: the repository has been public, so assume teams can read them. Use them for practice and rehearsal only.

For a scored session, keep the held-back set in a folder of your own outside the repository, and point the lab at it:

```bash
export PROMPTLAB_HELDBACK_DIR=/path/outside/the/repository     # holds discovery/heldback.yaml
python -m promptlab.cli discovery synth       # optional: writes the demonstration questions there as a template to replace
python -m promptlab.cli discovery doctor      # says where the held-back questions come from, and checks them
```

With the variable set, the held-back questions are read only from that folder; practice questions still come from the config. `synth` and `doctor` refuse a folder inside the repository, where a commit or a transfer would carry it. Set the same variable on the leaderboard's machine.

### 4. Check it

```bash
python -m promptlab.cli discovery doctor --config discovery/course.yaml
```

The doctor tries every limit against your database and runs every question's verification query. Fix anything it reports. In particular:

- "the role is a superuser" or "has write privileges": go back to step 1.
- "the verification query still gives the recorded answer" fails: the data moved since you wrote the question. Re-verify it close to the course date, or pin the question to a closed period.
- "reads an acceptable set of datasets" fails: your query touches a dataset you did not list, often through a view.

### 5. Limits and model

In your config:

- `model:` the one gateway model every team's agent uses (an id from `config/models.yaml`). Use a capable one. A weak model mostly teaches that the model is weak.
- `limits.allow_sample_rows:` leave `false` if raw rows must not reach the model gateway. Query results still do, capped at `max_query_rows`.
- `session:` 25 requests and 60,000 input tokens per session. Hitting either is a failure.

### 6. Rehearse

Write a reference design for your own data, as `discovery/reference/` does for the synthetic one, and run both it and the baseline with your real model:

```bash
python -m promptlab.cli discovery baseline --config discovery/course.yaml
python -m promptlab.cli discovery run --team reference --questions heldback --config discovery/course.yaml
```

Note how long the held-back run takes; that is your "scored run" slot. If the baseline does not fail, or the reference does not mostly succeed, change the questions before the course, not during it.

## Running the session (about two hours)

| Time | What happens | Command |
|---|---|---|
| 10 min | **Baseline.** Run the naive design on screen. It runs out of budget | `discovery baseline` |
| 50 min | **Design.** Teams write notes and settings, testing on the practice questions | `discovery new`, `check`, `run`, `log` |
| 20 min | **Scored run.** Hand out the held-back file. No changes once it starts | `discovery run --questions heldback`, then `submit` |
| 20 min | **Swap.** Each team reads another team's folder and its session logs | `discovery log --results` |
| 20 min | **Debrief** around the leaderboard | |

Teams add `--config discovery/course.yaml` to each command, or you replace `discovery/config.yaml` with your file before the session.

**During the design phase,** point teams at `discovery log`. It shows what each tool returned in size, where the agent went, and why the answer was marked wrong, without printing the expected value.

**For the scored run,** the score flags a team whose design changed between sessions, so a run that was edited midway is visible on the leaderboard.

**A shorter version (75 minutes)** drops the swap and uses three held-back questions.

## Debrief

- Which design choice separated the top teams from the rest: notes or settings?
- Who fell into which trap? What in the catalogue would have prevented it?
- Which team was cheapest per correct answer, and what did their search return that others' did not?
- Did any design do well in practice and badly on the held-back questions? Why?
- Who answered the question that cannot be answered, and with what?

The spec's section 12 lists what we expect to see. Compare your room against it; the surprises are the most useful part.

## Things that go wrong

| What you see | What to do |
|---|---|
| "design problem: ..." | The message names the setting or file. `discovery check --team T` repeats it |
| "the heldback questions are not on this machine yet" | Hand out the held-back file |
| Every team's sessions hit the limit | The model is exploring too much for the budget. Check the reference design first; raise `session.max_input_tokens` only if it also fails |
| A correct-looking answer is marked wrong | Read the log's last lines. The agent must end with `DATASETS:` and `ANSWER:` lines, and must have queried the datasets it names |
| "set DISCOVERY_DATABASE_URL" | The variable is not set in that terminal |
| Scores from a team look mixed | The score says "the design changed between sessions". Run the set again |

## What teams' machines send where

- **To the model gateway:** the question, catalogue entries their tools return, and query results inside the limits.
- **To the leaderboard:** counts and dataset names only.
- **Kept locally:** session logs, which contain query results. They follow the Prompt Lab's retention setting.

A team's optional `tools.py` is ordinary Python running on whichever machine runs the session. Run sessions on the team's own machine, not a shared one.
