# ADR-0001 — Monorepo over multi-repo

| | |
|---|---|
| Status | Accepted |
| Date | 2026-05-06 |
| Decider | Both interns + mentor (W1) |

## Context

AXIOM-W has four runtimes — Python sim/backend, React frontend, Compose Android, ML notebooks — and the team is two CSE interns over 8 weeks. The choice is between:

- **A. Monorepo.** Single `EV/` directory, all four runtimes side-by-side.
- **B. Multi-repo.** Separate `axiom-w-sim`, `axiom-w-frontend`, `axiom-w-mobile`, `axiom-w-ml` repositories.

## Decision

**A — single monorepo.**

## Rationale

1. **Schema synchronisation.** The `TyreSnapshot`, `AeroSnapshot`, `RangeSnapshot` schemas live in three places (pydantic, zod, Kotlin data classes). A multi-repo split makes drift inevitable; a monorepo lets a single PR touch all three at once.
2. **Demo reproducibility.** `make demo` is a top-level deliverable. Multi-repo would force a meta-script to clone four repos at the right pinned commits — a gratuitous failure mode for a 2-month internship.
3. **CI simplicity.** One CI matrix (ruff + pytest + vitest + ktlint) over four projects. PR templates ask which project changed, not a separate CI pipeline per repo.
4. **Patent hygiene.** A single private repo with one CODEOWNERS file is easier to lock down before any optional future provisional filing than four repos with four protections.
5. **Mentor review.** A single Friday demo walks one tree.

## Consequences

- **Negative.** Windows path-length issues with deeply nested Android Studio projects under `mobile/` — mitigated by keeping `mobile/` as a self-contained Gradle project that does *not* share a Gradle root with the rest of the monorepo.
- **Negative.** `git clone` is heavier than any single sub-repo, but the project is small in absolute terms (estimated < 100 MB at v0.3.0-pitch).
- **Positive.** A single `pyproject.toml` + `package.json` + `gradle/libs.versions.toml` documents every dependency in one place — directly feeds [`THIRD-PARTY-NOTICES.md`](../THIRD-PARTY-NOTICES.md).

## Alternatives considered

- **Multi-repo with git submodules.** Rejected — submodules are notoriously confusing for an inexperienced team and add zero value here.
- **A "platform repo" + per-runtime repos.** Rejected — overkill for two interns over 8 weeks; this is a design pattern for production teams of 20+.

## Reversal cost

Splitting later (Q3 2026 if scaling beyond two interns) is straightforward via `git filter-branch` per subtree. Reversal cost: ~4 person-hours.
