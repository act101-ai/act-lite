---
name: execute-work
description: Runs a work graph to completion, schedules the ready nodes in parallel, implements each node test-first in its own checkout through its fixed acceptance check, reviews the nodes on a risk path, keeps each passing node, archives, runs one whole-branch review, and hands the finished branch to delivery. Use when the operator asks to run, resume, continue or execute a plan, work loop, work graph or tracker ("run the graph", "resume the work loop", "continue the remediation loop", "execute the plan", "resume the work in docs/work/<program>/graph.md").
---

# Execute Work

This skill runs an existing work graph to completion. It does not plan a
graph and it does not deliver (§5.6).

Read `../work-graph/references/process-common.md` one time in the session.
It is cited below as "common §n" and holds the rules that this skill does
not repeat: the rules notice, precedence, who owns what, open choices, the
repo profile, capabilities, the review loop, the wait rule and the tool.
The graph format is in
`../work-graph/references/graph-format.md`, cited as "format §n".

Execution asks the operator nothing. An open choice is the controller's
call, and what needs the operator's word goes to `need` (common §4). The
graph's files are its whole state, so any session continues it with one
instruction: *"resume the work in `<graph path>`"*.

## 1. Entry

| Request | Action |
|---|---|
| Run, resume, continue or execute a plan, loop or graph | Resume (§5.1). |

To find the graph: an explicit path wins. Else a named program maps to
`docs/work/<program>/graph.md`. Else look for `graph.md` under `docs/work/`
and for `*-work-loop.md` anywhere in the repo. One match is the graph.
Several matches: run the one that has open nodes and the newest Log entry,
and name the others in the report (§6). No match: there is nothing to run;
say so, and planning follows the project's planning workflow.

A tracker in the older format (`*-work-loop.md`) is resumed by its own resume
protocol, unchanged. Do not convert it.

## 2. Adapt to the operator's workflow

Precedence is in common §2. For a graph, layer 3 is its "Operator decisions"
block and its **Workflows:** line (format §2). The repo profile (common §6)
gives the risk list, the keep-check and the floor.

## 3. What the implementer works from

### 3.1 Check the premise

The implementer reads the node's spec section and verifies its premises
against the live code: the node's dependencies have landed since the graph
was created. Never trust earlier summaries or commit messages. When the
contract's **Premises:** line (format §4) fixes the action for the outcome
found, take that action and record the outcome with `log`. An outcome the
contract does not cover is an open choice (common §4). When the premise is
gone, `block` the node with the evidence; the controller re-plans or drops
it (§5.1 step 7). A premise that fails is never a question for the operator.

### 3.2 A standard node has no plan document

The contract, its seams and its Acceptance are the whole handoff
(`brief <id> --kind implement`). The implementer plans its own work. No
plan is written to the node file, no planner is dispatched, and the node
does not pass through `PLANNED`.

The implementer works test-first: write the failing test at the seam, run
it and see it fail, implement, run it and see it pass, commit. It keeps the
failing output and the passing output as evidence. A stub, a "TBD" and a
fake implementation are defects.

### 3.3 A risk-path node has a written plan

The implementer's first commit in the checkout adds a checkbox plan under
`## Plan` in the node file, before any code. The rules for the plan and its
author's checks are in `../work-graph/references/node-template.md`. The
checkboxes are the resume state inside the node. No separate review of the
plan runs.

## 4. Node review

A node gets a review agent only when it is on a risk path. The tool sets
the risk class at `start` from the node's Files and again at `keep` from the
real diff; the strictest match wins. A node off the risk list has no node
review: its Acceptance, the keep-check and the completion review (§5.6)
cover it.

A risk-path node's review follows the review loop (common §8) on the node's
diff, against its contract and its plan: one review by a `judgment`
reviewer, triage by the controller, one fix pass, one fix check. Pass the
result to `keep <id> --review "<result>"`. A node that `keep` finds on a
risk path only at the diff gets its review then, before the next `keep`.

## 5. Run the graph

### 5.1 Resume

1. Find the graph (§1). Nothing is built before the design approval
   (define-work step 8). A request from the operator to run or resume this
   graph, made after the graph was pushed, is that approval.
2. Run `status` and `check`. Both must pass before any work.
   When `check` reports "rule without a citation" on a graph written before
   this format, do not stop and do not ask: cite or void each line as
   common §1 states, run `check` again and continue.
3. Push the work branch. Open no pull request: deliver-work opens it at
   delivery (§5.6).
4. If the session offers `work_begin`, call it with `unit` set to the
   program (the graph's directory name, with no node id), `round` 1, an
   empty `check` and no `files`. If the tool is absent, skip this step.
5. Read `## Needs operator`. Act on each entry the operator has answered,
   and record the answer with `log`.
6. Remove a checkout that a stopped session left for a node that is `DONE`
   or `DROPPED`.
7. Decide each stuck node: split or re-plan a `BLOCKED` node (§5.2 step 5);
   re-edge or drop a node that depends on a `DROPPED` node. Without these
   decisions the graph never completes.
8. Start each node that `ready` lists (§5.2). An `IN-PROGRESS` node
   continues in its checkout, from its commits and, on a risk path, from
   the first unchecked step of its plan.

Run a node's check alone as one command, with at most trailing `2>&1`. Do
not pipe it (including through `tee` or `cat`) or chain it with a write.

### 5.2 One node

The tool writes the node's state with `start`, `keep`, `block` and
`reopen`, and pushes each commit it makes (common §10). Nodes never edit
`graph.md`, `history.md` or `backlog.md`; `keep` refuses a node branch that
does.

If the session offers a tool named `compact`, call `compact` without parameters
once before starting each row. Use its reply text as the P7 record (`done`).
If the tool is absent, skip this step.

1. **Start.** Check free disk against `disk-per-node` when the header sets
   it, then run `start <id>`. `start` requires the Acceptance to be red at
   the starting commit. When it is green: the behaviour exists already
   (block the node with the evidence), or the check cannot fail (a plan
   defect: correct the contract, common §10), or the contract states why
   the node preserves behaviour (pass that reason as `--green-at-base`).
   Never pass the flag only to get past the refusal.
2. **Attempt.** One implementer works in the checkout from
   `brief <id> --kind implement` (§3), test first. During the node it runs
   the scoped checks (common §6), not the full floor. It changes no
   dependency and no lockfile unless the contract names it. From here until
   the keep, `nodes/<id>.md` is edited only in the node's checkout.
3. **Measure.** Run the node's Acceptance alone and read the output. The
   executor runs every check itself, live checks included; a check it
   cannot run takes the contract's fallback (common §4). The implementer
   reports its status, its commits, the Acceptance output, the red and
   green evidence, and each defect it found.
4. **Review** only on a risk path (§4).
5. **Keep** (§5.5). A failed keep counts one attempt. The next attempt runs
   on the same branch, from the failure output and the findings decided as
   fix now, with the `judgment` capability. One failure gets at most 3
   attempts: on the third, the tool sets `BLOCKED` and keeps the commits and
   the branch. Nothing is discarded. The controller records what was tried
   with `log`, then re-plans the node (its scope or its approach) or splits
   it, on the kept commits (common §10):
   - **Re-plan:** run `reopen <id> --reason "<text>"`. The node is
     `IN-PROGRESS` again on its kept branch and checkout, with the attempt
     count at 0; a node that was blocked before `start` has no branch and
     is `TODO` again, with empty Refs, for `start` to run.
   - **Split:** make the new nodes and run `check`. Set the old node
     `DROPPED(split into <ids>)` by hand edit, with a `log` entry. Its
     branch stays.

   After each run of `keep`: if the session offers a tool named
   `work_verdict`, call it with `unit` and `round` from the node's header
   (§5.3), `verdict` (`keep`, `discard` or `blocked`) and `findings` (the
   number of confirmed findings of the node's review; 0 for a node that has
   no review). The verdict is `keep` for a kept node, `discard` for a failed
   attempt (its commits stay on the branch) and `blocked` for a node set
   `BLOCKED`. If the tool is absent, skip this step.

### 5.3 Implementers, reviewers and capabilities

When the session can delegate, each running node gets one fresh implementer
in its checkout for each attempt. A standard node gets no planner, no
reviewer and no bookkeeping agent. A risk-path node also gets one reviewer
and, when there was a fix pass, one fix check. Each handoff is the tool's
brief. Each background agent has a progress deadline (common §9). When the
session cannot delegate, the controller runs the nodes itself, one at a
time.

Every node handoff to an implementer or a reviewer begins with these four
lines, in this order and spelling, before the tool's brief. Write them even
when no tool reads them.

```
Unit: <program>:<node id>[:<part>]
Round: <n>
Check: <one literal shell command that runs the node's Acceptance check, or empty>
Files: <comma-separated repository-relative paths the node may change; a path ending in / is a directory>
```

- `program` is the graph's directory name (`docs/work/<program>/`); `node
  id` is the ledger's id; `part` is optional: `review` for a reviewer's
  handoff (the review and its follow-up). Each segment matches
  `[A-Za-z0-9][A-Za-z0-9._-]*`, at most 48 characters. A handoff for the
  whole graph (the completion review, §5.6) writes `graph` in place of the
  node id.
- `Round` is the number of the node's attempt: 1 on the first attempt; each
  failed keep (§5.2 step 5) increments it.
- `Check` is one command as the implementer types it, with no `&&`, `||`,
  `;` or pipe in it. The node's Acceptance line stays as it is; the header
  gives its command form. Run a node's check alone as one command, with at
  most trailing `2>&1`. Do not pipe it through `tee` or `cat`, and do not
  chain it with a write. Bionic accepts optional leading `VAR=value` words
  only for `BIONIC_*`, `RUST_*`, `CARGO_*`, `CI`, `NO_COLOR`, `CLICOLOR*`, and
  `TERM`; optional leading `cd <dir> &&`; the check; optional trailing
  `2>&1`; and optional trailing `; echo "exit=$?"`. A pipe anywhere is no match.
- `Files` is the contract's Files plus
  `docs/work/<program>/nodes/<id>.md`, never `graph.md`.
- A reviewer's handoff has part `review`, an empty `Check:` and an empty
  `Files:`.
- Graph edits and archive operations are controller chores. They never use a node `Unit:`.
  If a controller chore needs a unit header, use `Unit: <program>` as in §5.1
  step 4; otherwise omit the header.

After the header, each handoff instructs:
"If the session offers a tool named `work_begin`, call it first, once, with
`unit`, `round`, `check` and `files` from the header above. If the tool is
absent, skip this step."

A node's Capability was chosen at creation (common §7). A node the
controller adds or re-plans gets its Capability by the same criteria.

### 5.4 Found issues

Implementers and reviewers report defects in their output; the controller
decides each one (common §8, triage).

- A defect that stops the node's Acceptance is fixed in the node.
- A blocking defect outside the node becomes a new node, with its contract
  and its edges. A node the controller adds records its reason and its
  source in the Log (`log "<id> added: <reason>; source: <finding>"`).
- A finding that does not block is one line in `backlog.md`. It gets no
  spec rewrite and no node until graph completion (§5.6 step 1).
- A node under review gets no new scope. Nothing goes to a follow-ups list.

A spec changes only by common §11.

### 5.5 Keep

Run `keep <id>`, with `--review "<result>"` on a risk path. Its steps are
in common §10; by hand, do them in that order. It runs the Acceptance and
the keep-check on the node branch after the work tip is merged in: nodes
that pass alone can fail together, and this run shows it. The work branch
moves only by fast-forward, and each keep is one commit.

No step changes version-control configuration from a node's checkout:
linked checkouts share the main checkout's configuration, and a change made
from one breaks the main checkout.

### 5.6 Graph completion

When every node is `DONE` or `DROPPED`:

1. **Backlog.** Read `backlog.md`. Make nodes only for the lines the
   controller decides to fix now, and run them (§5.2). The other lines stay
   and go in the report.
2. **Base and floor.** Merge the remote default branch into the work branch
   only when the two conflict. Run the full floor on the head.
3. **Completion review:** the review loop (common §8) over the whole
   branch, from where it left the default branch to its head, with two
   `judgment` reviewers on two axes: correctness, and conformance to the
   spec. The fix pass runs as nodes (§5.2). Then run the floor again and
   the one follow-up.
4. **Record the head** after the fix pass and its follow-up have passed:
   `log "completion review: <sha>"`, where `<sha>` is the head of the work
   branch that includes the fixes. deliver-work skips its own review when
   only graph files changed after that sha (`report`: "last reviewed
   head").
5. **Deliver** in common §2 precedence: the operator's instruction; else
   the project's delivery workflow; else deliver-work, which opens the pull
   request. A defect found in delivery becomes a node, a backlog line or a
   rejected finding (§5.4). Merge only when the operator asks.
6. **Retro** (§8), when its trigger is met.

At a milestone the operator names, do steps 2 to 5 on the nodes done so far.

### 5.7 Branches

An operator instruction about branches, merges or PRs wins. Without one: on
the default branch, create a work branch before the first commit; on any
other branch, keep working in it. Push every commit. Never open a PR per
node or per row, and none at resume: the one pull request opens at
delivery, and work reaches the default branch only when the operator says
so. Merge, the discard of the work branch, the deletion of a branch other
than the work's own node branches, and a force push need the operator's
authorization (deliver-work step 8).

## 6. Report

At every stop (a session ending, a milestone, the graph complete), the
report comes from `report`:

- the graph path, the work branch and its link, and the pull request link
  and state once delivery has opened it;
- counts per state, and the nodes closed this session with their commits;
- each stuck node and the decision the controller made for it;
- each choice made as the author's call, with its Log entry;
- the "Needs operator" list;
- the backlog lines that stay open;
- every check that did not run, marked not run with its reason and the
  fallback that was applied.

Every claim cites a result from this session (common §9).

## 7. Archive and sync

- **Caps and archive.** `graph.md` holds at most 25 closed rows and 14 days
  of Log, counted back from the newest entry. `keep` moves the closed rows
  beyond the cap and the Log entries beyond the window to `history.md`,
  verbatim. A second archive pass moves nothing. Ids are never reused. With
  another ledger (format §6) the ledger keeps the node history: the
  row-length and closed-row caps do not apply, and archiving moves only old
  Log entries.
- **Open rows** have no cap: every open node stays in `graph.md`.
- **Sync.** Do not merge the default branch at node start. Merge it only
  for a conflict, at graph completion (§5.6 step 2) or in delivery. Never
  merge another loop's branch.

## 8. Retro

The last step of a graph. Run it only when a metric that the operator set
a target for missed that target, or the operator corrected the run.
Otherwise skip it and say so in the report.

- It makes proposals only. It changes no rule, no skill and no memory.
- An operator correction counts at once. A pattern that an agent observed
  counts only after two occurrences.
- Route each proposal by its type:

  | Lesson | Goes to |
  |---|---|
  | A mechanical mistake | A check (a script, a hook, a validator rule) |
  | A review judgment | `REVIEW.md` |
  | A verification step | The repo's verify skill |
  | Care of a pull request | The repo's steward skill |
  | The rest | The repo rule file |

- It also proposes rules to delete: a rule that prevented nothing in this
  run, or that a check now enforces.
- Each proposal names the rule, the failure it prevents with its evidence,
  its cost and its gain (common §1), and is one line in the report. An
  agent commits a rule file only in a pull request whose purpose is that
  rule and that the operator asked for.
