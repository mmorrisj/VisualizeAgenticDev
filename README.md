# VisualizeAgenticDev

Visual, interactive training material for agentic development concepts.

- [`harness-site/`](harness-site/): "Inside the Harness", an offline explorable-explanation site. See its README to run it.
- [`course/`](course/): the written course, "What Is a Harness?", which is the content source.
- [`docs/BUILD_SPEC.md`](docs/BUILD_SPEC.md): the build spec (v2).
- [`docs/PROMPT_LAB_SPEC.md`](docs/PROMPT_LAB_SPEC.md): spec for the Prompt Lab, which measures prompt quality and model generation against results and token cost.
- [`prompt-lab/`](prompt-lab/): the Prompt Lab itself (phase L1: engine, tasks, checks; see its README).
- [`docs/AGENT_PLAYBOOK.md`](docs/AGENT_PLAYBOOK.md): how to add lessons in the same style; written for coding agents.
- [`docs/SITE_REBUILD_BRIEF.md`](docs/SITE_REBUILD_BRIEF.md): how the site was built, in one self-contained file, for an agent that has to rebuild it from scratch.

**Preview:** https://mmorrisj.github.io/VisualizeAgenticDev/ (published from `main` by `.github/workflows/pages.yml`).

## Moving the repository as .txt files

Some transfer routes only accept `.txt` files. [`tools/txt_transfer.py`](tools/txt_transfer.py) makes a copy of the repository in which every file is a `.txt` file, and rebuilds the original from that copy, byte for byte. It uses only the Python standard library.

```bash
python3 tools/txt_transfer.py convert                            # this repository -> ../<its folder name>-txt
python3 tools/txt_transfer.py convert ../harness-txt             # or name the folder yourself
python3 tools/txt_transfer.py revert ../harness-txt              # on the other side: back to real files, in ../harness
python3 tools/txt_transfer.py revert ../harness-txt ../somewhere # or name the folder yourself
```

- Text files are copied unchanged with `.txt` added to the name (`site.css` becomes `site.css.txt`).
- Other files, such as fonts, are written as base64 text (`font.woff2` becomes `font.woff2.b64.txt`).
- If the transfer route rejects base64 files, add `--text-only` to `convert`. Files that are not text are then left out and listed. In this repository those are the site's three font files; without them the site uses the fonts already on the machine.
- Hidden names lose their leading dot: `.github/` becomes `dot-github/` and `.gitignore` becomes `dot-gitignore.txt`. `revert` restores the real names.
- `TXT_MANIFEST.json.txt` lists every file with its checksum. `revert` checks them all and writes nothing if any file is missing or changed.
- The source folder is never changed, and the destination must be a new or empty folder.
- `convert` carries the files git tracks plus new files git does not ignore. It does not carry git history.

Take `tools/txt_transfer.py` across too (it is in the copy as `tools/txt_transfer.py.txt`; rename that one file by hand to run it).
