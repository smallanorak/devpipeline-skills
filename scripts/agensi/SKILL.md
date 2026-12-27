---
name: DevPipeline Skills
description: End-to-end software delivery pipeline for AI coding agents, from a vague request to a merged, deployed, verified release. Use when the user wants requirements clarified and broken into tasks, a spec or API contract written first, TDD implementation, code review, incremental builds, CI/CD or containerized deploy, observability, incident triage, security checks, release gating with test-case Excel ledgers, or API regression runs recorded back to the ledger. Ships 21 stage skills — including a seven-gate orchestration skill that chains plan → PRD → product design → detailed design → build → test sign-off → release → maintenance — plus three runnable toolchains (test-case Excel generation, API case execution, ledger sync) under scripts/ and references/. Enforces a hard delivery gate: smoke test, full case pass with zero blocked, green test suite, then merge. Works with Claude, ChatGPT, Cursor and Codex agents; no vendor lock-in and no external services required.
---

# DevPipeline Skills — delivery pipeline for AI coding agents

A staged pipeline that turns "build me this" into a shipped, verified change. Each stage is a
self-contained skill under `references/skills/<name>/SKILL.md`; the agent reads only the stage it
needs. Three stages ship runnable toolchains under `scripts/` (Python 3 + openpyxl, no network
calls unless the user's own scripts make them).

## When to use this skill

- A request is fuzzy and the agent would otherwise start writing code immediately → start at
  `interview-clarify` → `spec-write` → `task-breakdown`.
- Code is being written in a repo where regressions matter → `tdd`, `incremental-build`,
  `code-review`.
- Work is ready to leave the laptop → `git-workflow`, `ci-cd`, `container-deploy`,
  `observability`, `security-check`.
- Something is broken in a deployed service → `systematic-debug`, `devops-troubleshoot`,
  `error-recovery`.
- A release needs evidence, not opinions → `functional-verify` plus the three toolchains
  below (test-case Excel, API execution, ledger write-back).

## Pipeline order

```
interview-clarify → spec-write → api-contract → task-breakdown
      → tdd → incremental-build → code-review → security-check
      → git-workflow → ci-cd → container-deploy → observability
      → functional-verify (delivery gates) → release
devops-troubleshoot / systematic-debug / error-recovery: on demand
```

Stages are gates, not suggestions. The default rule: do not merge while a stage is red, and do
not relabel a failing case as "skipped" or "environment-limited" to turn the run green.

`ai-coding-onboarding` is the orchestration layer: when a request is bigger than one stage, read it
first and let it decide which stage file to open, what artefact each gate needs, and whether an
existing artefact is good enough to enter mid-pipeline (its "stage entry rules" section covers that).

## Stage index

Read the file only when the stage is active.

| Stage | Read when | File |
|---|---|---|
| ai-coding-onboarding | the whole request must move through gated stages, not ad-hoc steps (S1 plan → S2 PRD → S3.1 product design → S3.2 detailed design → S4 build & self-test → S5 test sign-off → S6 release → S7 maintenance, gates G1–G7) | `references/skills/ai-coding-onboarding/SKILL.md` |
| interview-clarify | request is ambiguous, acceptance criteria missing | `references/skills/interview-clarify/SKILL.md` |
| spec-write | need a PRD/spec before code | `references/skills/spec-write/SKILL.md` |
| doc-first | decisions must land in docs before implementation | `references/skills/doc-first/SKILL.md` |
| api-contract | endpoints, fields, error codes must be frozen | `references/skills/api-contract/SKILL.md` |
| task-breakdown | spec exists, work must be split and ordered | `references/skills/task-breakdown/SKILL.md` |
| tdd | writing new logic or fixing a defect | `references/skills/tdd/SKILL.md` |
| incremental-build | build times, partial compiles, monorepos | `references/skills/incremental-build/SKILL.md` |
| code-review | before handing work over or merging | `references/skills/code-review/SKILL.md` |
| security-check | auth, secrets, injection surface, dependencies | `references/skills/security-check/SKILL.md` |
| git-workflow | branch, commit, merge, dual-remote push | `references/skills/git-workflow/SKILL.md` |
| ci-cd | pipeline definition, caching, artifacts | `references/skills/ci-cd/SKILL.md` |
| container-deploy | Dockerfile, compose, reverse proxy, deploy unit | `references/skills/container-deploy/SKILL.md` |
| observability | logs, metrics, health endpoints, alert rules | `references/skills/observability/SKILL.md` |
| functional-verify | release needs evidence and coverage mapping | `references/skills/functional-verify/SKILL.md` |
| systematic-debug | defect with unknown root cause | `references/skills/systematic-debug/SKILL.md` |
| devops-troubleshoot | service down, deploy failed, port/proxy issues | `references/skills/devops-troubleshoot/SKILL.md` |
| error-recovery | partial failure, rollback, data repair | `references/skills/error-recovery/SKILL.md` |
| test-case-excel | generate the 14-column test-case Excel | `references/skills/test-case-excel/SKILL.md` |
| api-case-runner | execute cases against a running environment | `references/skills/api-case-runner/SKILL.md` |
| case-ledger-sync | write results back to the ledger, publish it | `references/skills/case-ledger-sync/SKILL.md` |

## Delivery gate (apply to every feature)

1. Smoke test the touched path first.
2. Generate the case Excel (acceptance points fully covered, one row per check).
3. Execute each case against the real environment by interface; write the result back.
4. Require 100% pass and zero blocked. A case is only "manual review" when the layer genuinely
   cannot reproduce it (print layout, mobile viewport, destructive ops rehearsal) — and the
   reason is recorded per row.
5. Full test suite green, then branch, `merge --no-ff`, push, deploy, verify health.
6. Never commit before step 4, never turn a red run green by weakening assertions.

## Runnable toolchains

All three read/write Excel through `openpyxl` and take the environment's base URL and credentials
from arguments or environment variables — nothing is hardcoded.

- `scripts/test-case-excel/` — build the standard case workbook: single sheet
  `研发自测用例`, 14 fixed headers, empty `执行结果` column, optional coverage-matrix sheet that
  proves every acceptance point has at least one case.
- `scripts/api-case-runner/` — read the workbook, map each case's action to a real endpoint,
  auto-login with a token, run one case at a time, classify HTTP/`code` failures, support multiple
  sheets in one file.
- `scripts/case-ledger-sync/` — merge run output back into the ledger (pass/fail/blocked plus a
  one-line actual result), keep vocabulary consistent, and publish the ledger when asked.

Each toolchain keeps its own `references/` (schema, error-code tables, examples) and `tests/`
fixtures. Read the toolchain's `SKILL.md` before running anything; do not guess flags.

## What this skill is not

- Not a project generator: it does not scaffold an app or pick a framework for you.
- Not a cloud platform: deploy stages emit configs and commands; running them needs the user's own
  host, registry and secrets.
- Not a test-data service: cases describe data conditions, not a shared demo dataset; fixture
  creation is the runner's job against a designated test tenant.
- No external AI calls at runtime. The toolchains are deterministic Python; anything that talks to
  a network talks to the environment the user names.

## Who it is for

Solo developers and small teams who already drive an AI coding agent (Claude Code, Cursor, Codex,
ChatGPT) inside a real repository and keep getting the same failures: code written before the
requirement is understood, tests skipped, "done" claimed without evidence, releases with no
traceable record. This pack is for a Java/Spring, Python or Node service in a git repo where the
user wants a repeatable gate rather than a longer prompt.

## Sample input and output

Input: `给采购单加一条校验：已关闭的单不能作废`

What the agent does with this skill:
1. `interview-clarify` — asks whether "closed" means fully received or manually closed, and what
   error code the front end expects.
2. `spec-write` + `api-contract` — records the rule and the 3001 error contract.
3. `tdd` — writes the failing test first, then the guard in `PurchaseOrderService.cancel`.
4. `git-workflow` — branch, `merge --no-ff`, push, deploy, health check.
5. `test-case-excel` → `api-case-runner` → `case-ledger-sync` — one case row for the rejection,
   executed against the running environment, result written back to the ledger.

Output: a merged, deployed change plus a case ledger row reading `通过 / 3001 订单已关闭，不能作废`,
and a release note naming the commit and the verification environment.

## Licence and source

MIT. Source, issues and the English/Chinese README:
`https://github.com/smallanorak/devpipeline-skills`.
