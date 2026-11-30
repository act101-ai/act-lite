# Work graph format

The format of a work graph: its files, header, node table, node contracts,
ready set, ledgers and validity. Normative for the skills that create and
run a graph. Beside this file: the templates `graph-template.md` and
`node-template.md`, the ledger contract `ledgers.md`, and the shared
process rules `process-common.md` (cited as "common §n").

A work loop is a **work graph**. Nodes are units of work. Edges are
dependencies. Every node whose dependencies are all done can run, in
parallel. Each node runs as a bounded loop: a fixed acceptance check that
is red at the start, at most three attempts, then keep or `BLOCKED`. Nothing
is discarded. The graph's files are its whole state, so any session
continues it with one instruction: *"resume the work in `<graph path>`"*.

The separation of powers:

- **Specs own acceptance.** What "done" means lives in the spec. The graph
  points to spec sections and never restates them.
- **`graph.md` owns order and state.** Which nodes exist, how they depend on
  each other, what state each is in, which commits closed it. The tool
  (common §10) writes the state; nobody edits it by hand.
- **`nodes/<id>.md` owns the node.** Its contract and, for a node on a risk
  path, its plan, whose checkboxes are the resume state inside the node.

## 1. Files

A graph lives in `docs/work/<program>/` unless the project has a convention.

| File | Holds |
|---|---|
| `graph.md` | The header, the node table, the "Needs operator" list and the Log. The only file a resume reads in full. |
| `nodes/<id>.md` | One node's contract; its plan only on a risk path. |
| `history.md` | Closed rows and old Log entries, moved verbatim. Append-only. |
| `backlog.md` | Findings that do not block, one row each. |

Templates: `graph-template.md` and `node-template.md`.

A node branch never changes `graph.md`, `history.md` or `backlog.md`; `keep`
refuses one that does. A backlog row sits under `## Nodes` in `backlog.md`,
with the node-table header (§3): a free id, the finding in one line, state
`TODO`, Capability `—`, and its source in Refs. It has no contract until
the controller decides to fix it.

## 2. The header

The header fixes the boundaries before any work starts.

- **Goal:** one sentence.
- **Authority:** the spec files.
- **Run:** `key=value` settings separated by ` · `: `parallel=<n>` or
  `parallel=off`, `worktrees=<git-ignored dir>`, and `disk-per-node=<n>G` or
  `—`. Defaults are `parallel=3` and `disk-per-node=—`; any other value of
  either is followed by its citation in parentheses; `worktrees` needs none.
  `parallel` is a whole number or `off`.
- **Ledger:** optional (§6), with its citation.
- **Workflows:** optional. The workflows adopted at creation: what each
  governs, and its citation.
- **Operator decisions:** a block (`## Operator decisions`). Each line is
  one decision the operator made for this work: the design approval, a
  grant with its scope and its end condition, a named milestone, a changed
  default. Each line holds the operator's words in double quotes and
  their date (YYYY-MM-DD); `check` refuses a line without both. In precedence it is below the repo rule file and above the
  skills (common §2). Only the operator's words go here; an agent's reading
  of them does not.
- **Global constraints:** project-wide requirements every node inherits, with
  exact values from the spec, and the project's hard rules copied verbatim.
  Each cites its spec section, its instruction file, or the operator's words
  with their date.
- **Verification floor:** the project's exact checks per surface, each with
  its citation.
- **Review focus:** test obligations derived from the spec, not rules: input
  classes and failure modes no node's tests exercise, most likely first. Each
  line names the node that owns the test and its spec section.

A header rule line (**Workflows:**, **Ledger:**, and each line of Global
constraints) is valid only with a citation: the path of an instruction
file or of a file that **Authority:** names, or a quotation in double
quotes with its date (YYYY-MM-DD).
"Session memory" is never a citation (§7; common §1).

- An instruction file is `CLAUDE.md`, `AGENTS.md`, `REVIEW.md` or
  `CONTRIBUTING*`, or a file under `.github/`, `.claude/` or `docs/agents/`.
  It exists, and it is outside the graph's directory.
- Any other existing file is not a citation. A file inside the graph's own
  directory is never a citation unless **Authority:** names it.
- A graph written before this format fails `check` with "rule without a
  citation". At resume the controller does not stop and does not ask. For
  each line: when the operator's words are in the Log, the spec, a project
  instruction file or the conversation, it adds the quotation and its date;
  when the line cites a spec the operator approved, it names that spec in
  **Authority:**; otherwise the line is void, and it moves the line into the
  Log as `voided rule: <text>` and deletes it from the header. Then it runs
  `check` again and continues (common §1).

**Needs operator** (`## Needs operator`) is not part of the header. It is
the list of what waits for the operator's word, one entry for each item.
`need "<text>"` adds an entry with its date, and creates the section before
the Log when it is absent. Execution never stops for an entry: it
continues every step that does not depend on it (common §4). Each resume
reads the list, and each report shows it.

## 3. The node table

```
| ID | Node | Depends | State | Capability | Refs |
|----|------|---------|-------|------------|------|
| N1 | Parse config file | — | DONE | implementation | a1b2c3d; acceptance pass 12 tests |
| N2 | Validate config | N1 | IN-PROGRESS | implementation | wt .worktrees/cfg/N2; risk=no; attempts=0 |
| N3 | Config defaults | N1 | TODO | mechanical | — |
```

- An id is one or more capital letters, an optional `-`, then one or more
  digits (`N3`, `HUD-12`).
- States: `TODO` → `IN-PROGRESS` → `DONE`, or `BLOCKED(reason)`, or
  `DROPPED(evidence)`. The tool sets them: `start` sets `IN-PROGRESS`,
  `keep` sets `DONE`, `block` or a third failed attempt sets `BLOCKED`, and
  `reopen` sets a `BLOCKED` node `IN-PROGRESS` again after a re-plan. Each
  of these commits is pushed (common §10).
  `PLANNED` loads from a graph of an earlier version and is treated as
  `TODO`; no step sets it now.
- A row is at most 600 characters; a Log entry at most 300. Detail goes in
  the node file or the commit message.
- Capability is one of `lookup`, `mechanical`, `implementation` or
  `judgment`, chosen by the capability table (common §7).
- `Depends` and `Capability` live only here, never in the node file.
- Backward compatibility: a table whose header has `Tier` in place of
  `Capability` loads, with its values mapped: `simple` → `mechanical`,
  `normal` → `implementation`, `demanding` → `judgment`. A ledger export
  (§6) with the key `tier` in place of `capability` loads the same way.

## 4. The node contract

Every node gets a contract at creation, in `nodes/<id>.md`:

```markdown
# N2 — Validate config

**Spec:** design.md §3.2
**Files:** `src/config/validate.rs`, `tests/config_validate.rs`
**Consumes:** `parse_config` (N1)
**Produces:** `validate(cfg: &Config) -> Result<(), ConfigError>`
**Seams:** `validate` through the public `config` module
**Demonstrates:** a config with a negative port is refused with `ConfigError::Port`
**Acceptance:** `cargo test --test config_validate` → all pass; false when a negative port is accepted
```

A contract holds no plan. Only a node on a risk path gets a `## Plan`
section, which its implementer writes after `start` (`node-template.md`).

- **Files:** the files the node creates or changes. Two nodes that share a
  file must have a dependency path between them.
- **Consumes:** each name the node uses from another node, with that node's
  id. That node must be one this node depends on, directly or through
  others, and it must list the name under Produces.
- **Produces:** each name later nodes may use, with its exact signature.
- **Seams:** where a test drives the node's behaviour: the public interface
  or the entry point, not the internals.
- **Demonstrates:** optional. What can be shown on the work branch when the
  node is done. A node that can demonstrate nothing alone is joined with
  the node that needs it.
- **Acceptance:** a check, in backticks, then `→` and the result that means
  pass, then the observation that shows it false. The tool runs the first
  text in backticks on the line. It is red at the starting
  commit: `start` runs it and refuses a check that passes. A node that
  preserves behaviour adds `green at base: <reason>`, and `start` takes that
  reason as `--green-at-base`. It is fixed at creation and does not change
  between attempts. It is
  part of the contract, not a rule under the approval notice: it takes its
  authority from the spec and the skill's defaults; for a node created from a
  found defect, from the spec text and change-log line that record the
  defect, which approve no rule.
- **Risk class:** not a field. The tool sets it from Files at `start`
  (`risk=yes` or `risk=no` in Refs) and again from the real diff at `keep`,
  against the repo's risk list (common §6). The strictest match wins.
  Nobody writes it by hand.
- **Premises:** optional. Each premise the node depends on that can fail at
  execution (a dependency's result, an external service, a device, a live
  check), with each outcome and the action the executor takes for it:
  `<premise>: <outcome> → <action>; <outcome> → <action>`. When the
  executor may be unable to run a check (hardware or access it does not
  have), that is an outcome too, and its action is the fallback that
  applies by default. Write `—`, or leave the line out, when the node has
  none.
- No field leaves a decision to the operator during execution. A contract
  never says that the executor stops, asks or waits for the operator, that
  the operator runs the node or a check, or that an outcome is a question
  for the operator: the plan decides it, and what the plan leaves open the
  executor decides and records as the author's call.
- A name is the identifier before `(`, with its path: `config::load`,
  `Config.load`. A keyword in front of it (`fn`, `def`) is ignored; without
  `(`, the name is the leading identifier (`MAX: usize` declares `MAX`). A
  consumed name matches a produced name exactly, or names its last segment
  (`load` matches `config::load`).
- Write `—` for a field that has nothing to list. Acceptance is never `—`.

## 5. The ready set

A node is ready when its state is `TODO` or `PLANNED` and every dependency
is `DONE`. The schedule is: `IN-PROGRESS` nodes first, then ready nodes in
table order, up to `parallel`, skipping a node whose Files overlap a node
already scheduled. Scheduled nodes run at the same time, each in its own
isolated checkout, unless the operator restricts this.

## 6. Another ledger

When the operator asks for an issue tracker or any other ledger, use it in
place of the node table, and cite the request in the **Ledger:** line.
`graph.md` keeps the header and the Log, and its `## Nodes` section points
to the ledger. Contracts stay in `nodes/<id>.md`. `ledger.md` maps
each operation to how the ledger does it. Prove every operation once on a
scratch node before the graph is committed. A mapping that has not been
proven is not used. With another ledger, archiving moves only old Log
entries; the ledger keeps the node history. The contract: `ledgers.md`.

## 7. A valid graph

A graph is valid when it has no cycle, no edge to an unknown node, no
missing contract field, no Consumes that does not resolve to a Produces of a
node it depends on, no Files overlap between nodes with no path between
them, a `parallel` setting that is a whole number or `off`, no header rule
line without a citation (§2), no citation of "session memory", and no more
closed rows or Log entries than the archive caps allow (25 closed rows and
14 days of Log, counted back from the newest entry; with another ledger,
only the Log window applies). These caps count closed rows. Open rows have
no cap: every open node stays in `graph.md`. Confirm validity at creation
and at every resume, before any work.
