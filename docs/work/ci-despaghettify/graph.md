# CI semantic verification Work Graph

<!-- work-graph -->

**Goal:** Deliver four reusable CI skills and an advisory pilot, test a local branch deployment with the operator, and propose a cheap, frequent release path.
**Authority:** design.md
**Run:** parallel=2 · worktrees=.worktrees/ci-despaghettify/ · disk-per-node=—

## Global constraints

- Shadow only; no receipt-based gate waiver; no change to existing required jobs — D3, D5.
- No native zygo changes — D2.
- Scoped behavior checks and existing test limits — CLAUDE.md and design.md §7.
- After graph execution and review, pause before pull request creation for operator local testing and feedback; no public release without separate authorization — D6.
- Preserve release checks and triggers pending evidence and explicit approval — D5.
- Treat cross-target test equivalence as evidence-based; check affected targets for target-specific behavior or unknowns, and distinguish tests from shipped artifact builds and smoke checks — D7; preserve safeguards under D5.

## Verification floor

- New CI skill fixture checks: `python3 -m unittest discover -s tests/skills -p 'test_ci_*.py' -v`
- Skill reference integrity: `python3 -m unittest discover -s tests/skills -p test_skill_text.py -k test_citations_resolve -v`
- Existing workflow behavior: `python3 -m unittest discover -s tests/scripts -p test_workflow_gates.py -v`

## Nodes

| ID | Node | Depends | State | Capability | Refs |
|---|---|---|---|---|---|
| N1 | Load trusted topology and validate ADR | — | TODO | judgment | — |
| N2 | Plan conservative semantic and fallback scope | N1 | TODO | judgment | — |
| N3 | Run explicit local checks and inspect receipts | N2 | TODO | judgment | — |
| N4 | Advisory reconciliation of concurrent changes | N3 | TODO | implementation | — |
| N5 | Audit inventory and parity classification | — | TODO | implementation | — |
| N6 | Topology architecture and workflow proposals | N4, N5 | TODO | judgment | — |
| N7 | Plan brownfield migration and rollback | N5, N6 | TODO | judgment | — |
| N8 | Deploy act-lite shadow pilot proposal and test parity | N7 | TODO | judgment | — |
| N9 | Verify local branch deployment and rollback | N8 | TODO | implementation | — |
| N10 | Propose frequent low-cost release path | N5, N6, N7, N9 | TODO | judgment | — |

## Log

| Date | Event |
|---|---|
| 2026-12-21 | Draft graph created from design.md; awaiting Gate 1. |
