# coala-agent-skill

<!-- While the repository is private, the CI and OpenSSF Scorecard badges cannot be fetched by readers.
     Add them here when the repository becomes public. -->
<p align="center">
  <a href="LICENSE"><img src="https://img.shields.io/badge/license-MIT-blue.svg" alt="License: MIT"></a>
  <img src="https://img.shields.io/badge/python-3.8%2B-blue.svg" alt="Python 3.8+">
  <img src="https://img.shields.io/badge/dependencies-stdlib%20only-brightgreen.svg" alt="Dependencies: stdlib only">
</p>

A local, per-project **memory and code catalog for coding agents**. It installs one Agent Skill in
each project, backed by a SQLite index, and the agent pulls from it in levels
(`map` → `recall` → `search` / `symbols` → `get` → open the file) instead of having the project's
knowledge split across many skills or dumped into the context.

Python standard library and SQLite FTS5 only: no pip, no network, no LLM calls.

> The skill files, the CLI help and the command output are written in Portuguese.

## Features

- **One skill per project, pulled in levels** — the agent starts with a map or a small package of
  notes and pointers, and only reads full text or source files when it needs them. The token budget
  is a ceiling, not a target.
- **Lexical search that holds up** — a single BM25F channel with field weights (title, metadata,
  identifiers, text), identifiers split on camelCase, and PT/EN stopwords dropped from the query.
- **Code catalog** — symbols with `file:line` (exact for Python via `ast`, approximate by regex for
  other languages), one-hop references, and files ordered by how much they are referenced.
- **CoALA memory** — episodic, semantic and procedural notes with provenance
  (`owner` > `agent` > `system` > `untrusted`; `system` = automation). Facts are superseded, never
  rewritten; nothing is deleted except `forget --tag`, which erases for privacy.
- **Freshness** — a note is anchored to the files it cites and warns when they change; `recall` and
  `map` re-sync on their own and only re-read what changed.
- **Safe installer** — idempotent `install`, `doctor`, backup and restore, and an `upgrade` command
  that moves older installations to the current layout without losing a record.

## Requirements

- `python3` 3.8 or newer, built with SQLite FTS5 (standard in most Python builds).
- Optional: `git` (to check that the database is ignored) and `pdftotext` (to ingest PDFs).

## Installation

The skill files refer to the repository at `~/Agent-Skills/coala-agent-skill`, so clone it there:

```bash
git clone https://github.com/frederico-kluser/coala-agent-skill.git ~/Agent-Skills/coala-agent-skill
bash ~/Agent-Skills/coala-agent-skill/scripts/link-skill-global.sh --dry-run   # preview
bash ~/Agent-Skills/coala-agent-skill/scripts/link-skill-global.sh             # register
```

`link-skill-global.sh` registers the two skills of this repository, by symlink, in the agent skill
roots it finds on the machine (`~/.agents/skills`, `~/.claude/skills`, and others). `--check`
verifies the links.

To unregister a skill again, `scripts/unlink-skill-global.sh <skill-name> [--check|--dry-run]` removes
its symlinks (they are moved aside, so the operation is reversible); real directories are never
touched.

## Quick start

Install the memory and catalog into a project:

```bash
INST="python3 ~/Agent-Skills/coala-agent-skill/scripts/coala-install.py"
$INST install --project /path/to/project --dry-run   # plan, writes nothing
$INST install --project /path/to/project             # install and run the first sync
$INST doctor  --project /path/to/project             # expect 0 failures
```

This creates `.agents/<project>-coala-agent-skill/` (the local skill, a copy of the engine and
`memory/coala.sqlite`) and registers the skill for the agents that work in that project. From the
project root, an agent then uses:

```bash
COALA="python3 .agents/<project>-coala-agent-skill/scripts/coala.py"
$COALA map                                  # level 0: what exists (code, documents, notes)
$COALA recall "<task>" --budget 1500        # level 1: relevant notes in full + pointers
$COALA search "<terms>"                     # level 2: pointers (id, title, excerpt, file)
$COALA symbols <name>                       #          where a symbol is defined (file:line)
$COALA refs <file>                          #          who uses it and what it uses (one hop)
$COALA get <id>                             # level 3: the full text of one record
$COALA add --type semantic --key <topic> --content "…"   # record what is durable and verified
```

The memory is the entry point; the code is the truth. The local skill tells the agent to confirm
with grep and by reading the files.

Inside an agent that loads skills, the same two operations are available as commands:
`/coala-agent-skill` (install into a project) and `/coala-upgrade-agent-skill` (upgrade an older
installation).

## Upgrading older installations

Projects installed with engine 1.x or 2.x (folders named `<project>-agent-skill`,
`<project>-memory-agent-skill` or `<project>-coala-memory-agent-skill`) are upgraded in place:

```bash
$INST list                                   # which installations are old
$INST upgrade --project <root> --dry-run     # plan
$INST upgrade --project <root>               # backup, rename, migrate, sync, doctor
$INST upgrade --all --dry-run                # every project under ~/Projects and ~/Agent-Skills
```

The upgrade backs up the database first, leaves a symlink from the old folder name to the new one,
and never deletes or rewrites a memory record.

## Does it work?

Measured on read-only copies of real project memories (the largest has 8,345 active records):

| Query | v2.1 default | v3 |
| --- | --- | --- |
| Natural question in Portuguese, hit@5 (n=105) | 0.12 | 0.95 |
| 22 hand-written paraphrases about real notes, hit@5 | 0.18 | 0.91 |
| Latency per query (p50) | 283–299 ms | 1–2 ms |

These are small samples, and the paraphrases were written by the person who designed the changes.
There is no end-to-end evaluation yet of an agent with the skill against one without it, and the
search is lexical only. The research, the measurements and the known gaps are in
[`references/pesquisa-2026-10.md`](references/pesquisa-2026-10.md); a visual before/after of v3 is in
[`coala-v3-antes-e-depois.html`](coala-v3-antes-e-depois.html).

## Documentation

- [`SKILL.md`](SKILL.md) — the global skill: install, diagnose and list.
- [`skills/coala-upgrade-agent-skill/SKILL.md`](skills/coala-upgrade-agent-skill/SKILL.md) — the
  upgrade variant.
- [`references/instalar.md`](references/instalar.md) — full guide: installation, `ingest.json`,
  verification, upgrade, removal.
- [`references/schema.md`](references/schema.md) — schema v4, the BM25F index, the code catalog,
  anchors, ingestion and import.
- [`references/coala.md`](references/coala.md) — the CoALA model and how each part is implemented
  here.
- [`references/template.md`](references/template.md) — anatomy of the per-project skill template and
  how it derives from the reference implementation.
- [`references/base-tecnica.md`](references/base-tecnica.md) +
  [`references/fundamentacao-coala-sqlite.md`](references/fundamentacao-coala-sqlite.md) — the
  original technical base (declared source material).
- [`references/migrar.md`](references/migrar.md),
  [`references/consolidacao-memoria-20260927.md`](references/consolidacao-memoria-20260927.md) and
  [`references/consolidacao-conhecimento-20260927.md`](references/consolidacao-conhecimento-20260927.md)
  — the history of the 2026-09 migrations.
- [`references/consolidacao-sessao-2026-09-27.md`](references/consolidacao-sessao-2026-09-27.md) — a
  session log from another project, ingested as memory material (not a migration).
- [`references/pesquisa-2026-10.md`](references/pesquisa-2026-10.md) — the research and
  measurements behind v3.

## Tests

Both suites are offline and deterministic, and run against temporary databases and projects:

```bash
python3 scripts/coala.py --selftest          # engine
python3 scripts/coala-install.py --selftest  # installer
```

## Contributing

Contributions are welcome — please read [CONTRIBUTING.md](CONTRIBUTING.md) for the workflow, the
commit convention and the pull request process, and the [Code of Conduct](CODE_OF_CONDUCT.md).

## Security

Please **do not** report security vulnerabilities through public issues. See
[SECURITY.md](SECURITY.md) for private reporting.

## Versioning

This project follows [Semantic Versioning](https://semver.org/). The engine version is in
`scripts/coala.py` (`ENGINE_VERSION`) and in the manifest of each installation. The changelog in
[CHANGELOG.md](CHANGELOG.md) is generated from [Conventional Commits](https://www.conventionalcommits.org/)
when a release is cut.

## License

Distributed under the MIT license. See [LICENSE](LICENSE) for details.

## Acknowledgements

- Sumers, Yao, Narasimhan and Griffiths, *Cognitive Architectures for Language Agents* (CoALA),
  arXiv:2309.02427 — the memory model this skill implements.
- The papers and engineering posts listed in
  [`references/pesquisa-2026-10.md`](references/pesquisa-2026-10.md).
- [Keep a Changelog](https://keepachangelog.com/) and
  [Conventional Commits](https://www.conventionalcommits.org/) for the conventions this project
  builds on.
