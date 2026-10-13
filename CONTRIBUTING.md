# Contributing to coala-agent-skill

Thanks for your interest in contributing! This document explains the workflow, conventions, and
quality bar for every change to `frederico-kluser/coala-agent-skill`.

Please note that this project is released with a [Code of Conduct](CODE_OF_CONDUCT.md). By
participating, you are expected to uphold it.

## Getting started

1. **Fork** the repository on GitHub and clone your fork:

   ```bash
   git clone https://github.com/<your-user>/coala-agent-skill.git
   cd coala-agent-skill
   git remote add upstream https://github.com/frederico-kluser/coala-agent-skill.git
   ```

2. **Nothing to install.** The engine and the installer are single-file Python scripts that use only
   the standard library and SQLite (with FTS5). You need `python3` 3.8 or newer and `git`:

   ```bash
   python3 --version
   python3 scripts/coala-install.py --help
   ```

   Do not add third-party dependencies: "stdlib only, no network, no LLM calls" is a design rule of
   this project (see `references/pesquisa-2026-10.md`).

3. **Verify the baseline** before changing anything:

   ```bash
   python3 scripts/coala.py --selftest && python3 scripts/coala-install.py --selftest
   ```

## How to submit a change

- **Never push directly to `master`.** All changes land through pull requests.
- Work either on a **fork** (external contributors) or on a short-lived **ephemeral branch** in the
  main repository (maintainers), then open a pull request against `master`.
- Keep each branch focused on a single change: small, reviewable pull requests get merged faster.
- Keep your branch up to date by rebasing on `upstream/master` (do not merge
  `master` into your branch).

## Branch naming

Use a short, descriptive prefix:

| Pattern    | Use for                             | Example                    |
| ---------- | ----------------------------------- | -------------------------- |
| `feat/*`   | New functionality                   | `feat/rate-limiter`        |
| `fix/*`    | Bug fixes                           | `fix/null-pointer-parser`  |
| `chore/*`  | Maintenance, tooling, dependencies  | `chore/upgrade-ci`         |

Other conventional prefixes (`docs/*`, `refactor/*`, `test/*`, `perf/*`, `ci/*`) are welcome where
they fit, but `feat/*`, `fix/*` and `chore/*` cover the vast majority of work.

## Commit convention

We use [Conventional Commits](https://www.conventionalcommits.org/). The commit message becomes the
changelog entry and drives the semantic version bump, so the format is enforced.

Accepted:

```text
feat: add exponential backoff to the HTTP client
fix(parser): handle empty input without throwing
docs: document the plugin lifecycle
feat!: rename the local skill folder

feat: add retry support to the HTTP client

BREAKING CHANGE: the client constructor now requires an options object.
```

Rejected:

```text
Fixed bug                          # missing type
FEAT: add stuff                    # type must be lowercase and one of the allowed types
feat: Added stuff                  # subject must be sentence-case or lower-case
feat: add a very long subject that goes way beyond the seventy-two character limit   # header > 72 chars
feat:no space after colon          # missing space after the type separator
```

Allowed types: `feat`, `fix`, `docs`, `style`, `refactor`, `perf`, `test`, `build`, `ci`, `chore`,
`revert`. The header must be at most **72 characters**, and the subject must be `sentence-case` or
`lower-case`.

> Maintainers use a `commit-msg` git hook that **rejects invalid messages at commit time**, and the
> pull request title is checked again at merge. If your commit was refused, fix the message with
> `git commit --amend` instead of bypassing the hook.

## Local quality gates

Run these before opening a pull request — all of them must pass:

```bash
python3 scripts/coala.py --selftest          # engine: offline, deterministic, temporary database
python3 scripts/coala-install.py --selftest  # installer: offline, temporary projects
python3 -m py_compile scripts/*.py scripts/dev/*.py
bash -n scripts/*.sh
cmp scripts/coala.py .agents/coala-coala-agent-skill/scripts/coala.py   # vendored copy is exact
cmp references/schema.md .agents/coala-coala-agent-skill/references/schema.md   # vendored schema is exact
python3 scripts/coala.py --db .agents/coala-coala-agent-skill/memory/coala.sqlite sync   # build the self-hosted memory (offline)
python3 scripts/coala-install.py doctor --project .   # self-hosted install: 0 failures
```

Add or update a selftest case for every behavioural change; a bug fix should include a regression
case that fails without the fix. If you touch search or ranking, also run
`scripts/dev/retrieval-bench.py` against a copy of a real database and report the numbers in the
pull request.

The engine is vendored: every project gets an exact copy of `scripts/coala.py`. After changing it,
refresh this repository's own copy with `python3 scripts/coala-install.py install --project .`.

## Pull request process

1. **Title = Conventional Commit message.** The title is used as the squash-merge commit message, so
   it must follow the same convention (e.g. `feat: add exponential backoff to the HTTP client`).
2. **Describe what and why** in the body: motivation, approach, alternatives considered. Use the
   [pull request template](.github/PULL_REQUEST_TEMPLATE.md) checklist.
3. **Link related issues** with closing keywords (`Closes #123`) so issues close automatically on
   merge.
4. **Keep it green locally**: tests must pass (the two selftests; the same checks run in CI as
   required status checks). This project defines no lint/format tooling — match the style of the
   surrounding code instead.
5. **Review**: this is a single-maintainer project ([CODEOWNERS](CODEOWNERS)). The maintainer
   reviews every pull request, and the `build` status check must pass.
6. **Squash and merge only.** Maintainers merge with the squash strategy and delete the source
   branch afterwards; the pull request title becomes the permanent commit message. Do not merge with
   merge commits or rebase-merge.

## Reporting bugs

- Use the [bug report template](.github/ISSUE_TEMPLATE/bug_report.md) and include a minimal
  reproduction, expected vs. actual behaviour, versions, and environment details.
- Feature ideas go through the
  [feature request template](.github/ISSUE_TEMPLATE/feature_request.md).
- **Security vulnerabilities must not be reported as public issues.** Follow the private process in
  [SECURITY.md](SECURITY.md) instead.

## Recognition

Every contribution counts and every contributor is credited:

- The changelog and release notes attribute merged changes to their authors.
- First-time contributors are thanked in the release announcement that includes their change.
- Significant, sustained contributions are recognised with maintainer/commit bit invitations.

Thank you for helping make coala-agent-skill better!
