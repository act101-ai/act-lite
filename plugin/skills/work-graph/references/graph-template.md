# Graph template

Copy the block below to `docs/work/<program>/graph.md` and fill every `<slot>`.
Delete an optional header line you do not use. The result must be a valid
graph (§7 of `graph-format.md`). A `<citation>` is the path of the project
instruction file or operator-approved spec the rule comes from, or the
operator's words in double quotes with their date (`process-common.md`
§1). The validator refuses a header rule line that has neither.

```markdown
# <Program> Work Graph

<!-- work-graph -->

**Goal:** <one sentence>
**Authority:** <spec paths>
**Run:** parallel=3 · worktrees=.worktrees/<program>/ · disk-per-node=—
**Ledger:** <name> — see ledger.md (<citation>)
**Workflows:** <what it governs> — <citation>

To continue in any session: "resume the work in `docs/work/<program>/graph.md`".

## Operator decisions

- <YYYY-MM-DD> "<the operator's words>" — <what it decides; its scope and end condition>

## Global constraints

- <requirement, with the exact value from the spec> — <spec path> §<section>
- <project hard rule, copied verbatim> — <instruction file>
- <rule the operator stated> — operator, <YYYY-MM-DD>: "<the operator's words>"

## Verification floor

- <surface>: <check> — <citation>

## Review focus

1. <input class or failure mode> — <expected behavior> — test in <node id> — <spec path> §<section>

## Nodes

| ID | Node | Depends | State | Capability | Refs |
|----|------|---------|-------|------------|------|
| N1 | <what the node delivers> | — | TODO | implementation | — |

## Needs operator

## Log

| Date | Event |
|------|-------|
| <YYYY-MM-DD> | Graph created from <spec>. |
```

A **Run:** `parallel` other than `3` or `disk-per-node` other than `—` is
followed by `(<citation>)` at the end of the line; `worktrees` needs none.

With another ledger (§6 of `graph-format.md`), replace the node table with one
line: `Nodes live in <ledger>. Mapping: ledger.md.`

Delete the `## Operator decisions` line you do not use; keep the heading.
`## Needs operator` starts empty: `need "<text>"` adds each entry
(`graph-format.md` §2).

Archiving creates `history.md` when it first needs it. The controller
creates `backlog.md` with its first row (`graph-format.md` §1).
