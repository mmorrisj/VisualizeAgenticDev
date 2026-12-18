# VisualizeAgenticDev

Visual, interactive training material for agentic development concepts.

- [`harness-site/`](harness-site/): "Inside the Harness", an offline explorable-explanation site. See its README to run it.
- [`course/`](course/): the written course, "What Is a Harness?", which is the content source.
- [`docs/BUILD_SPEC.md`](docs/BUILD_SPEC.md): the build spec (v2).
- [`docs/PROMPT_LAB_SPEC.md`](docs/PROMPT_LAB_SPEC.md): spec for the Prompt Lab, which measures prompt quality and model generation against results and token cost.
- [`prompt-lab/`](prompt-lab/): the Prompt Lab itself (phase L1: engine, tasks, checks; see its README).
- [`docs/AGENT_PLAYBOOK.md`](docs/AGENT_PLAYBOOK.md): how to add lessons in the same style; written for coding agents.
- [`docs/ENTERPRISE_REBUILD.md`](docs/ENTERPRISE_REBUILD.md): start here when rebuilding or extending the repository on the enterprise network after the `.txt` transfer; it maps every part and says what the transfer leaves out.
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

- Every name in the copy has one dot, the one before `txt`, because some transfer filters reject a name that merely contains `.js` or `.py`. Other dots become underscores, in folder names too: `site.css` becomes `site_css.txt`, `README.md` becomes `README_md.txt`.
- Text files are copied unchanged. Files that are not text are left out and listed, because transfer filters reject encoded content. In this repository those are the site's three font files; without them the site uses the fonts already on the machine.
- An empty file, such as an empty `__init__.py`, holds one placeholder line in the copy, because transfer filters reject empty files. `revert` writes it back empty.
- Hidden names lose their leading dot: `.github/` becomes `dot-github/` and `.gitignore` becomes `dot-gitignore.txt`. `revert` restores the real names.
- `TXT_MANIFEST.txt` lists every file with its real name, its name in the copy and its checksum (in dash-separated groups, so it does not look like encoded content). `revert` restores the real names, checks every file, and writes nothing if any file is missing or changed. If two files would get the same name in the copy, the second gets `_2` added; the manifest keeps them apart. Copies made by the earlier version (names like `site.css.txt`) still revert.
- The source folder is never changed, and the destination must be a new or empty folder.
- `convert` carries the files git tracks plus new files git does not ignore. It does not carry git history.

Take `tools/txt_transfer.py` across too (it is in the copy as `tools/txt_transfer_py.txt`; rename that one file to `txt_transfer.py` by hand to run it).
