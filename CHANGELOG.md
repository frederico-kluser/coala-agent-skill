# Changelog

All notable changes to **coala-agent-skill** will be documented in this file.

The format is based on [Keep a Changelog](https://keepachangelog.com/en/1.1.0/),
and this project adheres to [Semantic Versioning](https://semver.org/spec/v2.0.0.html).

- Versions are tagged as `v<MAJOR>.<MINOR>.<PATCH>` from `master`.
- Entries are generated from [Conventional Commits](https://www.conventionalcommits.org/)
  at release time (`oss-changelog.py --write` from the opensource-project skill).
- Compare views: <https://github.com/frederico-kluser/coala-agent-skill/compare/>

## [Unreleased]

Nothing is written here by hand: the section for each version is generated from the commit
history when the release is cut (`oss-changelog.py --write`).

While v3 is unreleased, what changes in it — research, measurements and known gaps — is recorded in
[`references/pesquisa-2026-10.md`](references/pesquisa-2026-10.md).

## [4.0.0] - 2026-12-17

### ⚠ Breaking Changes
- **memória:** valide evidências antes de usar ou substituir notas (80d5013)

### Features
- **instalador:** migre bases antigas e confira o histórico no backup (c601c0c)

### Bug Fixes
- **instalador:** recusa symlink fora e deteta motor novo (825b201)
- **motor:** corrige retrieve e orçamento do recall (f3cdfde)
- **motor:** cataloga Dart interface e diversifica a busca (#5) (b48bc23)

### Performance
- **skills:** encurta descrições e deixa o upgrade só manual (#3) (cc73e89)

### Chores
- **governance:** versiona os rulesets de nomes de branch e de commits (#4) (e1c08b8)
