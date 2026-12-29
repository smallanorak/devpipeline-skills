# devpipeline-skills

<p>
  <a href="https://github.com/smallanorak/devpipeline-skills/actions/workflows/ci.yml"><img src="https://github.com/smallanorak/devpipeline-skills/actions/workflows/ci.yml/badge.svg" alt="CI"></a>
  <img src="assets/badges/license-mit.svg" alt="License: MIT">
  <img src="assets/badges/skills-21.svg" alt="21 Skills">
  <img src="assets/badges/stages-5.svg" alt="5 Stages">
  <img src="assets/badges/lang-zh.svg" alt="Content: Chinese">
  <a href="https://www.agensi.io/skills/devpipeline-skills"><img src="assets/badges/market-agensi.svg" alt="Agensi"></a>
  <img src="assets/badges/prs-welcome.svg" alt="PRs Welcome">
</p>

[中文](README.md) ｜ **English**

A set of agent skills that enforce a full software delivery pipeline: **requirements → coding → testing → deployment → troubleshooting**, plus one orchestration skill that chains the stages behind explicit gates.

Each skill is a folder with one `SKILL.md` following the [Agent Skills spec](https://code.claude.com/docs/en/skills). Drop them into `~/.claude/skills/`, install as a plugin, or generate a single `AGENTS.md` for tools that don't read skill directories.

All skills have a single source: **`.agents/skills/`**. `tools/sync-skills.ps1` links `.claude/skills` and `.cursor/skills` to it, so several agents share one copy instead of drifting apart.

> The skill bodies are written in Chinese (the audience is Chinese-speaking developers). The rules themselves are language- and stack-agnostic; examples lean Java / Spring Boot / Kubernetes.

![pipeline](assets/pipeline.svg)

## Contents

- [The problem](#the-problem)
- [The 21 Skills](#the-21-skills)
- [Standards and quality gates](#standards-and-quality-gates)
- [Use it as a GitHub Action](#use-it-as-a-github-action)
- [Runnable example](#runnable-example)
- [Install](#install)
- [How this differs from other skill repos](#how-this-differs-from-other-skill-repos)
- [Contributing](#contributing)
- [License](#license)

---

## The problem

Agents are good at writing code and bad at *finishing* work: they start before requirements are clear, change twelve files at once, claim "done" without running anything, and debug by guessing.

Same request — "add CSV export for orders" — with and without these skills:

| Step | Without skills | With skills |
| --- | --- | --- |
| Requirements | Starts coding immediately, never asks who exports what | `interview-clarify` asks one question at a time; `spec-write` produces testable acceptance criteria |
| Editing | 8–12 files in one shot, impossible to isolate a failure | `task-breakdown` slices to 10–30 min units; `incremental-build` one slice at a time |
| Implementation | Writes from memory, hits runtime errors, then reads docs | `doc-first` checks official docs and version differences first |
| Testing | Manual clicking, "looks fine", no assertions | `tdd` red-green-refactor; `functional-verify` walks every acceptance criterion |
| Delivery | Says "done" without proof | No run evidence = not done; `code-review` gates on P0 findings |
| Release | Edits prod, reads logs later | `ci-cd` quality gates, `container-deploy` probes and limits, `observability` alerts before traffic |
| Debugging | Guesses, patches 5 times without knowing what worked | `systematic-debug`: one variable per change, forced review after 3 failed attempts |

## The 21 Skills

| Stage | Skills |
| --- | --- |
| Orchestration | `ai-coding-onboarding` — seven-stage gated pipeline (S1 planning → S2 PRD → S3.1 product design → S3.2 detailed design → S4 build & self-test → S5 test sign-off → S6 release → S7 maintenance), gates G1–G7 |
| Requirement | `interview-clarify`, `spec-write`, `task-breakdown` |
| Coding | `incremental-build`, `doc-first`, `api-contract`, `code-review` |
| Testing | `tdd`, `functional-verify`, `security-check`, `test-case-excel`, `case-ledger-sync`, `api-case-runner` |
| Deploy | `ci-cd`, `container-deploy`, `observability`, `git-workflow` |
| Troubleshooting | `systematic-debug`, `devops-troubleshoot`, `error-recovery` |

Three skills ship with reference material (`references/`): a P0/P1/P2 review checklist, an OWASP Top 10 mapping for Spring, and an SLI/SLO + alerting guide.

Three skills ship with runnable scripts (`scripts/`, `tests/`): `test-case-excel` generates the 14-column standard case workbook from a confirmed requirement; `case-ledger-sync` reads a multi-sheet Excel test-case ledger and writes results back with five-state colouring; `api-case-runner` builds a route index from Spring annotations, matches each case to an endpoint automatically, executes the batch and emits machine-checkable results. Scripts need Python ≥ 3.9 (stdlib only) and Node ≥ 18; the rules work without them, the scripts just make the evidence reproducible.

## Standards and quality gates

Every rule here is machine-checkable, not just prose. Four layers, and dropping any one of them turns this into a document dump:

| Layer | What it does |
| --- | --- |
| External alignment | Agent Skills `SKILL.md` (six frontmatter fields), SemVer 2.0.0, Keep a Changelog 1.1.0, Conventional Commits 1.0.0, ISO/IEC/IEEE 12207 stage flow, ISTQB exit criteria, NIST SSDF, OWASP Top 10 |
| Repo-level constraints | One-level skill directories, `name` equals folder name, field whitelist, `description` must state what it is **not** for, `metadata.stage` enum, body under 500 lines, fixed four-section structure |
| Automated checks | `validate-skills.py`, `check-manifests.py`, generated `AGENTS.md` compared in CI, `mvn test` on the example project |
| Process gates | `ai-coding-onboarding`: stages S1–S7 behind gates G1–G7, with artefacts and a requirement → design → test traceability chain |

CI runs four gates on every push: structure, plugin manifests, single-file `AGENTS.md` parity, and 12 tests in the runnable example. If a rule cannot be falsified by CI, it does not belong in the repo.

Alignment is not certification — the wording is deliberately "references" / "aligned with". Full criteria and the roadmap: [docs/standards.md](docs/standards.md).

## Use it as a GitHub Action

The root [`action.yml`](action.yml) packages the three static gates as a composite action. Any repo that keeps skills under `.agents/skills/<name>/SKILL.md` can reference it directly — standard library Python only, nothing to install:

```yaml
- uses: actions/checkout@v4
- uses: smallanorak/devpipeline-skills@main
  id: skills
  with:
    path: .                       # default: repo root
    skills-dir: .agents/skills    # default: as shown
- run: echo "checked ${{ steps.skills.outputs.skills }} skills"
```

Each gate can be turned off individually (`manifests: "false"`, `agents-md: "false"`). Copy-ready template: [`examples/github-action/skills-check.yml`](examples/github-action/skills-check.yml). This repo's own CI has an `action-self-test` job that runs the action via `uses: ./`.

## Runnable example

[`examples/spring-boot-k8s/`](examples/spring-boot-k8s/) walks the whole pipeline on one feature: Java 17 + Spring Boot 3.2.5, CSV export for orders, 12 passing tests, spec with 8 acceptance criteria, 11 tasks, Dockerfile, four K8s manifests, CI config.

```bash
cd examples/spring-boot-k8s
mvn test
mvn spring-boot:run
curl -OJ "http://localhost:8080/api/orders/export.csv?status=PAID"
```

## Install

**Claude Code plugin:**

```
/plugin marketplace add smallanorak/devpipeline-skills
/plugin install devpipeline-skills@devpipeline-skills
```

**Link into each client (one source, several agents):**

```powershell
git clone https://github.com/smallanorak/devpipeline-skills.git
cd devpipeline-skills
pwsh tools/sync-skills.ps1          # creates .claude/skills and .cursor/skills → .agents/skills
pwsh tools/sync-skills.ps1 -Status  # show current state
pwsh tools/sync-skills.ps1 -Remove  # drop the links, keep the source
```

The skill source lives only in **`.agents/skills/`**; the link directories are gitignored, so run the script again on a fresh clone.

**Script (macOS / Linux):**

```bash
git clone https://github.com/smallanorak/devpipeline-skills.git
cd devpipeline-skills
bash scripts/install.sh                     # all → ~/.claude/skills
bash scripts/install.sh ~/my-skills testing # one stage only
```

**Script (Windows):**

```powershell
pwsh scripts/install.ps1
pwsh scripts/install.ps1 -Target D:\my-skills -Stage deploy
```

**Agensi marketplace:** the pack is listed on [Agensi](https://www.agensi.io/skills/devpipeline-skills) (free tier). The listing's `Use this skill` gives the connect steps for your agent. That package is generated from this repo by `scripts/build-agensi.py` (21 skills plus one root router, flattened to a single level), so it is the same content — rebuild and republish after changing a skill.

**Other clients** (Codex, Cursor, Gemini CLI, Copilot): copy [`AGENTS.md`](AGENTS.md) into your repo root. It is generated from `.agents/skills/` by `scripts/build-agents-md.py`; regenerate after editing a skill.

**Manual:** copy any `.agents/skills/<name>/` folder into `~/.claude/skills/`. The folder name must match the frontmatter `name`, and `SKILL.md` must sit directly under `.agents/skills/<name>/` — nested directories are not discovered.

## How this differs from other skill repos

| Kind | What it solves | Relation to this repo |
| --- | --- | --- |
| Official document skills (PDF, spreadsheets, slides) | Teaching the agent a file format | Complementary. This repo is about *how a task gets done*, not *how a PDF is parsed* |
| Awesome lists | Indexing other people's skills | Complementary. This repo is installable content, not an index |
| Prompt-template repos | One-shot instructions that improve a single response | Different. Prompts are never loaded automatically, are not versioned, and are not checked by CI |
| Single-purpose skills (TDD only, review only) | One step done better | This repo is the composition, with explicit hand-offs between stages |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Contribution quality bar: the rule must come from a real incident, not a preference. Run `python scripts/validate-skills.py` and `python scripts/check-manifests.py` before opening a PR; CI runs both plus the example's `mvn test`.

## License

[MIT](LICENSE)

## Contact

- Email: [cxb_work@aliyun.com](mailto:cxb_work@aliyun.com)
- Services: custom software development, operations, and production incident troubleshooting
- More: [smallanorak.github.io](https://smallanorak.github.io/)
