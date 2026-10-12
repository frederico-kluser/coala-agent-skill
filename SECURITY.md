# Security Policy

Security is a first-class concern for **coala-agent-skill** (`frederico-kluser/coala-agent-skill`). Thank you for
helping keep the project and its users safe.

## Supported Versions

Only the latest release line receives security fixes. Please upgrade before reporting issues that
may already be fixed.

| Version            | Supported          |
| ------------------ | ------------------ |
| Latest release (`master`) | :white_check_mark: |
| Older versions     | :x:                |

## Reporting a Vulnerability

**Do not report security vulnerabilities through public issues, discussions, or pull requests.**

We use GitHub **Private Vulnerability Reporting**:

1. Open the repository's **Security** tab → **Advisories** → **Report a vulnerability**
   (<https://github.com/frederico-kluser/coala-agent-skill/security/advisories/new>).
2. If the form is not available to you, open a public issue that only asks the maintainer for a
   private contact channel. Do not include any detail of the vulnerability in it.

Please include, whenever possible:

- Description of the vulnerability and its potential impact.
- Step-by-step reproduction or a proof of concept.
- Affected versions/commit hashes and, if known, the introducing commit.
- Any suggested fix or mitigation.

### Our SLA

| Milestone                                | Target                      |
| ---------------------------------------- | --------------------------- |
| Acknowledgement of your report           | **48 hours**                |
| Triage and initial severity assessment   | **3 business days**         |
| Status updates                           | every **7 days**            |
| Fix or mitigation for critical findings  | **30 days**                 |
| Fix or mitigation for other findings     | **90 days**                 |

If a report is out of scope or not accepted, we will explain why and, where relevant, point you to
the appropriate channel.

## Coordinated Disclosure

- Please keep the vulnerability **confidential** until a fix is released and a public advisory is
  published.
- We will work with you on a disclosure date, credit you in the advisory (unless you prefer to
  remain anonymous), and notify you when the fix ships.
- **Embargo**: up to **90 days** from acknowledgement; we will never extend an embargo without your
  agreement and will always aim to disclose as soon as a fix is available.
- Once a fix is released, we publish a GitHub Security Advisory (CVE when applicable) and a release
  note referencing the fix.

## Scope

In scope:

- The `coala-agent-skill` codebase (the installer, the engine vendored into each project, and the
  skill files) and the CI pipelines of this repository.

Out of scope (report to the relevant vendor instead):

- Vulnerabilities in third-party dependencies with an existing upstream advisory.
- Issues exclusively affecting unsupported versions.
- Social engineering, physical attacks, and denial of service against GitHub or third-party
  infrastructure.

## Hardening

What the project does today:

- **No third-party runtime dependencies**: the engine and the installer use only the Python standard
  library and SQLite, and make no network calls.
- **Local data only**: each project's memory lives in `memory/coala.sqlite` inside that project,
  with `0700`/`0600` permissions, and is kept out of git by default.
- **Untrusted content is data, never instructions**: records from the web, third-party PDFs or
  tools are stored as `untrusted`, are capped in ranking, and are always printed delimited.
- **Pinned GitHub Actions**: every `uses:` in `.github/workflows/` references a commit SHA.
- **Least privilege in CI**: workflows declare `permissions: contents: read` and a job timeout.

Planned for when the repository becomes public (the rulesets are versioned in `.github/rulesets/`
but not applied yet): branch rulesets on `master`, immutable `v*` tags, secret scanning with push
protection, and OpenSSF Scorecard (`scorecard.yml` only runs on a public repository).

## Contact

- Security contact: GitHub Private Vulnerability Reporting (<https://github.com/frederico-kluser/coala-agent-skill/security/advisories/new>)
- Public non-security questions: use GitHub issues in `frederico-kluser/coala-agent-skill`.
