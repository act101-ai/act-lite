# CI semantic verification Work Graph

<!-- work-graph -->

**Goal:** Deliver all skills from one independent source through the marketplace, both plugins and an independent route, with four new CI skills, an advisory pilot and an operator local trial before delivery.
**Authority:** design.md
**Run:** parallel=2 · worktrees=.worktrees/ci-despaghettify/ · disk-per-node=—

## Global constraints

- Shadow only; no receipt-based gate waiver; no change to existing required jobs — D3, D5.
- No native zygo changes; act-lite remains the pilot — D2 as amended by D9.
- D9 overrides prior skill ownership and skill path assumptions: the independent repository is the sole source; all external work requires authorized access, explicit handoff and in-repo acceptance evidence. The graph runner operates only in the act-lite checkout and cannot commit external repositories.
- Keep current distribution intact until the replacement is proven; independently version skills and preserve compatibility and rollback. Skill-only updates do not release an app binary — D9.
- Both plugins ship the skills; standalone skills must not assume either act-lite or act101 is installed. Check optional tool availability and support fallback or explicit tool-specific instructions — design.md §D9.
- Scoped behavior checks and existing test limits — CLAUDE.md and design.md §7.
- After graph execution and review, pause before pull request creation for operator local testing and feedback; no public release without separate authorization — D6.
- Preserve release checks and triggers pending evidence and explicit approval — D5.
- Treat cross-target test equivalence as evidence-based; check affected targets for target-specific behavior or unknowns, and distinguish tests from shipped artifact builds and smoke checks — D7; preserve safeguards under D5.

## Verification floor

- CI skill fixture checks in the independent source checkout, invoked and evidenced by in-repo handoff tests under D9: `python3 -m unittest discover -s tests/skills -p 'test_ci_*.py' -v`
- Skill reference integrity: run `python3 -m unittest discover -s tests/skills -p test_skill_text.py -k test_citations_resolve -v` in the independent skills checkout and record its revision and result in the in-repo handoff — D9.
- Existing workflow behavior: `python3 -m unittest discover -s tests/scripts -p test_workflow_gates.py -v`

## Nodes

| ID | Node | Depends | State | Capability | Refs |
|---|---|---|---|---|---|
| N11 | Establish independent skills repository handoff | — | DONE | implementation | 81cedcc; acceptance pass |
| N12 | Migrate skills to one source | N11 | DONE | implementation | 9895d53; acceptance pass |
| N13 | Prove independent skills delivery | N12 | DONE | implementation | 49e27e4; acceptance pass |
| N1 | Load trusted topology and validate ADR | N13 | DONE | judgment | 7811d54; acceptance pass |
| N2 | Plan conservative semantic and fallback scope | N1 | DONE | judgment | 5bc4f70; acceptance pass |
| N3 | Run explicit local checks and inspect receipts | N2 | DONE | judgment | 8711bfb; acceptance pass |
| N4 | Advisory reconciliation of concurrent changes | N3 | DONE | implementation | b57de4a; acceptance pass |
| N5 | Audit inventory and parity classification | N13 | DONE | implementation | 2474865; acceptance pass |
| N6 | Topology architecture and workflow proposals | N4, N5 | DONE | judgment | 969fe58; acceptance pass |
| N7 | Plan brownfield migration and rollback | N5, N6 | DONE | judgment | cc3f52f; acceptance pass |
| N14 | Prove marketplace and plugin composition | N7, N13 | DONE | implementation | 7d764ec; acceptance pass |
| N8 | Deploy act-lite shadow pilot proposal and test parity | N14 | DONE | judgment | faecd50; acceptance pass |
| N9 | Verify local branch deployment and rollback | N8 | DONE | implementation | 1620056; acceptance pass |
| N10 | Propose frequent low-cost release path | N5, N6, N7, N9 | DONE | judgment | 456912a; acceptance pass |

## Log

| Date | Event |
|---|---|
| 2026-12-21 | Draft graph created from design.md; awaiting Gate 1. |
| 2026-12-21 | D9 amends approved scope in this graph; external milestones require evidence and handoff. |
| 2026-12-21 | N13 attempt 1: keep failed: acceptance exit 5 |
| 2026-12-21 | N13 attempt 1: retry in explicit isolated cwd with pinned source and behavioral checks; missing acceptance files and installation in wrong checkout caused failure. |
| 2026-12-21 | N13 attempt 2: keep failed: acceptance exit 5 |
| 2026-12-21 | N13 attempt 2: separate authenticated Git prefetch from credential-free installer using pinned read-only mirror; isolated remote clone lacks authentication. |
| 2026-12-21 | N1 attempt 1: keep failed: acceptance exit 5 |
| 2026-12-21 | N5 attempt 1: keep failed: acceptance exit 5 |
| 2026-12-21 | N1 attempt 1: retry with code-writing agent; design agent did not implement the acceptance files. |
| 2026-12-21 | N5 attempt 1: constrain context to parity engine, then guidance and handoff; implementation stopped before code due context exhaustion. |
| 2026-12-21 | N5 attempt 2: extend comparison to omitted affected targets and retained semantics; current passing fixtures miss coverage gaps. |
| 2026-12-21 | N1 attempt 2: expose pinned ADR anchor lookup and require scoped consistent supporting findings for equivalence; evidence shape alone insufficient. |
| 2026-12-21 | N5 attempt 2: keep failed: acceptance exit 5 |
| 2026-12-21 | N5 attempt 3: keep failed: acceptance exit 5 |
| 2026-12-21 | N2 attempt 1: keep failed: acceptance exit 5 |
| 2026-12-21 | N2 attempt 1: complete planner on existing source branch; changed-path collector passed but selection, CLI and handoff absent. |
| 2026-12-21 | N2 attempt 2: keep failed: acceptance exit 5 |
| 2026-12-21 | N2 attempt 2: baseline binds revisions and recommends all runners; finish provider validation, mapping and evidence-based grouping before handoff. |
| 2026-12-21 | N2 attempt 3: keep failed: acceptance exit 5 |
| 2026-12-21 | N2 attempt 3: retain candidate validation; use bounded provider, mapping, grouping and handoff passes to avoid capacity exhaustion. |
| 2026-12-22 | completion review: b432e6f; final skills 21f922b: 75 fixtures and citations pass; composed 77 fixtures, citations and 7 workflow tests pass; shadow activation unverified. |
