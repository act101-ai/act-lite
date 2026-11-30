---
name: plan-work
description: Plans work as a resumable work graph of nodes with contracts, dependencies and fixed acceptance checks, cut from a design as vertical slices, validated, audited one time together with the design, and pushed for the operator's approval. Use when the operator asks to write a plan, plan a change, break work down or turn a spec into tasks before writing code ("write a plan", "plan this", "implementation plan", "break this down"), or to create or set up a work loop, work graph or tracker ("create a work loop for this spec", "set up a tracker", "make this resumable").
---

# Plan Work

This skill answers "how do we build this design". It ends with a validated
and audited work graph, committed and pushed. It does not run the graph and
it opens no pull request.

Read `../work-graph/references/process-common.md` one time in the session.
It is cited below as "common §n" and holds the rules that this skill does
not repeat: the rules notice, precedence, who owns what, the question test,
the size router, the repo profile, capabilities, the review loop and the
tool.

A work loop is a **work graph**: nodes with dependencies, whose files are
its whole state. The format is normative in
`../work-graph/references/graph-format.md`, cited below as "format §n". The
templates `graph-template.md` and `node-template.md` and the ledger contract
`ledgers.md` sit beside it.

A graph that the validator rejects, or that the executor cannot run, is not
a graph. Questions are asked during planning only, before the hand-over
(§6). When an answer has not come by the time the rest of the graph is done,
write the graph on your recommendation, record the choice as the author's
call, and list it in the report (§7). No question goes into the graph for
the executor to ask.

## 1. Entry

Size the work first (common §5). Small work gets no graph: say so, and
follow the Small flow. Standard and risk-path work: create the graph (§3),
audit it (§5), hand it over (§6).

A graph lives in `docs/work/<program>/` unless the project has a
convention. When a graph for the program already exists there, add the new
work to that graph. One request gets one graph on one branch: work from
several specs goes in the same graph, with an edge for each real dependency.
Do not order work between two graphs: the format has no edge between graphs,
and a node that waits on another graph cannot run.

## 2. Adapt to the operator's workflow

1. **Find out what exists.** At creation, read the project's instructions
   and the repo profile (common §6). Look for: a ticket or issue lifecycle,
   a planning or review workflow, branch and PR conventions, and a ledger
   the operator uses.
2. **Record it.** Add a `**Workflows:**` line to the graph header, one entry
   per adopted workflow: what it governs, then its citation. Write each
   decision the operator made for this work in the header's "Operator
   decisions" block, with the operator's words and their date (format §2).
   Map a ticket lifecycle in `ledger.md` (format §6): for each state
   change, what the lifecycle requires.
3. **Precedence** is in common §2.

## 3. Create a graph

1. **Gather inputs.** The authority specs, the verification floor, the
   project's hard rules, the run settings, and what §2 finds. A design
   document with no open question is an authority spec. When the request's
   intent, scope or constraints are not settled, write the design first:
   the operator's instruction; else the project's design workflow; else
   define-work. Take what the repo and the conversation give. Decide the
   rest by the question test (common §4). A spec claim about external tool
   behaviour must have committed evidence (a probe or a fixture) before the
   graph is written.
2. **Map the files.** List the files the work creates or changes and what
   each is responsible for, with exact paths: the tool sets a node's risk
   class from its Files. One clear responsibility per file; files that
   change together live together; follow the codebase's existing patterns.
3. **Cut the nodes as vertical slices.** Each node answers the question
   "what can be demonstrated when this node is done": a behaviour that a
   command or a test shows on the work branch. Then make a merge pass: join
   each node that cannot be demonstrated alone (setup, configuration, a
   type with no caller, documentation) with the node whose demonstration
   needs it. Do not cut a node only to make a diff smaller. Every spec item
   gets a node now, including later ones, so "first ready node" always
   answers what to do next.
4. **Draw the edges.** A node depends on another only when it consumes what
   that node produces or changes a file that node creates. An edge that is
   not a real dependency removes parallelism.
5. **Choose each node's capability** (§4). Do not choose a risk class.
6. **Write the contracts** (format §4) and the header (format §2). A
   contract holds the interface, the seams and the acceptance. It holds no
   plan: the implementer plans.
   - **Acceptance** is a command. It names the observation that shows it
     false: the test or the output that fails while the behaviour is absent.
     It is red at the starting commit; the tool checks this at `start`. A
     node that preserves behaviour (a move, a rename, a refactor) cannot be
     red: its contract states the reason, which `start` takes as
     `--green-at-base`.
   - **Premises.** For each premise a node depends on that can fail at
     execution (a dependency's result, an external service, a device, a
     live check), write each outcome and the action for it. A live check is
     the executor's to run. When the executor may be unable to run it, fix
     the fallback for that outcome too: it applies by default, the check is
     reported as not run, and execution continues.
   - **Dependencies.** A node changes a dependency or a lockfile only when
     its contract names the dependency and lists the manifest and the
     lockfile in Files.
   - Decide every choice the work needs now. No contract says that the
     executor stops, asks or waits for the operator, that the operator runs
     a node or a check, or that an outcome is a question for the operator.
7. **Author's checks** on the graph. The aim is a graph the implementer
   completes without returning to the planner. Fix what you find in place:
   1. **Spec coverage.** Every requirement in every authority spec maps to a
      node.
   2. **Demonstrable.** Every node states what it demonstrates, and no node
      is left that the merge pass must join.
   3. **Falsifiable.** Every Acceptance is a command, names the observation
      that shows it false, and can fail at the starting commit or states
      its reason.
   4. **Interface match.** Every Consumes resolves to a Produces of a node
      the consumer depends on, with the signature as it exists in the code
      now or as the producing node's contract states it.
   5. **Review focus.** Every review-focus line names the node that owns its
      test.
   6. **Proportion.** A contract that describes the code instead of its
      interface has written the code. Replace bodies with signatures and
      acceptance checks.
   7. **Live code.** Open every file, symbol and signature a contract cites
      and confirm each against the code as it is now.
   8. **Runnable.** Every id has the form the validator accepts. Every node
      can become ready through edges inside this graph.
   9. **No operator questions.** No contract or header line leaves a
      decision or a premise outcome to the operator during execution. Every
      premise and live check has an action for each of its outcomes,
      including the outcome where the executor cannot run it.
   10. **Sources.** Every header rule line has its citation (common §1).
8. **Validate** the graph (format §7): run
   `python3 <this skill's directory>/../work-graph/scripts/work_graph.py check <graph.md>`
   and read its output. Exit status 0 is the only proof that the graph is
   valid; a report that the graph is valid quotes this output. A session
   that gave the planning to a subagent runs the command again itself.
9. **Commit and push** the graph files together, on a work branch. Without
   an operator instruction about branches: on the default branch, create a
   work branch before the first commit; on any other branch, keep working
   in it. If the checkouts directory is not ignored by version control,
   ignore it in the same commit, so a merge never stages a checkout.
10. **One audit** (§5), then validate again (step 8), commit and push.

## 4. Capabilities

Choose each node's capability from the table in common §7.

## 5. One audit

Standard and risk-path work has one audit, of the design document and the
graph together. This skill runs it. define-work runs none when the work
comes here in the same session.

The audit follows the review loop (common §8): one review, triage, one fix
pass, one follow-up on the fix diff, then stop.

- **The artifact:** `graph.md`, the node files and the authority specs.
- **The brief also asks for:** requirements with no source; nodes that
  cannot be demonstrated alone; acceptance checks that cannot fail.
- **The handoff** to the reviewer begins with these four lines, written
  even when no tool reads them, where `<program>` is the graph's directory
  name:

  ```
  Unit: <program>:graph:plan
  Round: 1
  Check:
  Files:
  ```

  After the header, the handoff instructs: "If the session offers a tool
  named `work_begin`, call it first, once, with `unit`, `round`, `check` and
  `files` from the header above. If the tool is absent, skip this step."
- **The fix pass** changes the graph (a missing node, a wrong or missing
  edge, an unresolved Consumes, a contract that restates the spec or writes
  the code) or the spec (common §11).
- **After the follow-up,** what is still open is the author's decision: fix
  it in the contract of the node that owns it, write it to `backlog.md`, or
  reject it with a reason. No second follow-up runs.

## 6. Hand over

Push the work branch. Open no pull request: deliver-work opens the one pull
request when the graph is complete. Give the operator the branch, the spec
path and the graph path (§7).

The design approval (define-work step 8) is the operator's word on the
pushed spec and graph. Ask for it one time, here. Record it in the spec
header and in the graph's "Operator decisions" block, with the operator's
words and their date. Nothing is built before it.

When the request includes running the graph and the approval exists, go on
to execution without asking: it follows the operator's instruction, else
the project's execution workflow, else execute-work. Otherwise stop here; do
not start execution, and do not tell the operator what to type to start it.
Any session can continue the graph from its path.

## 7. Report

At hand-over, report:

- the work branch, the spec path and the graph path;
- the size (common §5) and whether the repo has a risk list;
- the node count, the ready set, and the authority specs;
- each choice made as the author's call, so the operator can check it;
- what is still open after the audit, with the decision for each item;
- every check that did not run, marked not run with its reason.

Every claim cites a result from this session.
