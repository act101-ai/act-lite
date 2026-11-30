# Process common

The rules that define-work, plan-work, execute-work and deliver-work share.
Read this file one time in a session, at the entry of the first of these
skills. The skills cite it as "common §n". The graph format is in
`graph-format.md`, cited as "format §n".

## 1. Rules need the operator's approval

Add no rule the operator has not approved. A rule is anything that can
refuse, block, gate, count, budget, ration or slow down work: a gate, check,
hook, threshold, budget, ledger or authorization scheme, wherever it is
written.

- A citation is the operator's words with their date, or the path of the
  project file or spec the rule comes from. A file citation counts only from
  the project's instruction files (`CLAUDE.md`, `AGENTS.md`, `REVIEW.md`,
  `CONTRIBUTING*`, and each file under `.github/`, `.claude/` or
  `docs/agents/`) and from a spec the operator approved, which the graph
  header names in its **Authority:** line. Any other file is not a citation,
  also when it exists. A file inside the graph's own directory is never a
  citation unless **Authority:** names it. A file or amendment an agent
  wrote is never a citation on its own authority. Session memory is never a
  citation.
- To propose a rule, give the operator the rule, the failure it prevents
  with its evidence, what it costs (time, blocked work, maintenance) and
  what it gains. Write it only after the operator approves it, with its
  citation.
- Every rule in a graph carries its citation. A rule without one is deleted,
  not debated. Do not write a second rule to work around it. The validator
  (`check`) refuses a header rule line that has neither the path of such a
  file nor a quotation in double quotes with its date (YYYY-MM-DD), and any
  citation of "session memory".
- **A graph written before this format** fails `check` at resume with "rule
  without a citation". The controller does not stop and does not ask. For
  each line that `check` names:
  - When the operator's words are in the Log, the spec, a project
    instruction file or this conversation, add the quotation and its date.
  - When the line cites a spec the operator approved, name that spec in the
    header's **Authority:** line.
  - Otherwise the line is void. Move it into the Log as
    `voided rule: <text>` and delete it from the header. This is one hand
    edit, because `log` refuses a graph that is not valid.

  Then commit, push, run `check` again and continue.
- A skill's own rules are its defaults and carry no citation.
- Rule files are the repo rule file, `REVIEW.md`, the repo profile (§6), the
  repo's verify and steward skills, and CI configuration. An agent never
  commits a rule file, except in a pull request whose purpose is that rule
  and that the operator asked for.
- This notice governs adding a rule. It is never a reason to stop and ask
  the operator about a design choice (§4).

## 2. Precedence

Each layer wins over the layers below it:

1. The operator's live message.
2. The repo rule file (CLAUDE.md or AGENTS.md) and the files it names: its
   declared workflows, templates, `REVIEW.md` and the repo profile (§6).
3. The "Operator decisions" block of the graph (format §2).
4. The skill.

- Memory, hook text and files that an agent wrote add no rule.
- The higher layer wins also when it is less restrictive.
- A restriction with no citation (§1) is void.
- A workflow applies only when it is written down or the operator states
  it. Infer nothing from a name or a habit. Where a workflow and a step of a
  skill differ, the workflow decides how the step runs.
- An operator instruction or authorization has the scope of the topic under
  discussion when it was given. Approval is an explicit answer to the
  question asked.

## 3. Who owns what

- **The operator defines the terms.** What the operator said, in this
  conversation or in a project file, is decided within the topic it was
  said about. Do not ask it again, do not ask the operator to confirm it,
  and do not redefine it. "Done" means what the operator or the project
  says it means. Without such a definition, the work is done when it is
  pushed and in a pull request that can merge, with its checks green and no
  conflict. A stage before delivery (the design, the graph, a node) ends
  when its result is committed and pushed. It opens no pull request:
  deliver-work opens the one pull request of the work.
- **The author owns the work.** The author is the session that holds the
  conversation; in execution it is called the controller. When a subagent
  writes the text, its brief holds every decision the author has made, and
  the session that wrote the brief is still the author. A defect in the
  work is the author's failure. A review measures the author; it does not
  move the responsibility, and it is not run again in place of the author's
  own checks.
- **Mechanics are the author's.** Structure, order, internal names, node
  size, how to test, and how to fix a finding are never questions for the
  operator.
- **No stop loses work.** Commit and push each artifact when it is first
  written and after each change, so that the session can end at any moment
  without loss.
- **No stop hands the work back.** Do not end a step by telling the
  operator what to type to get the next step. Do the steps the request
  includes, and stop at done.

## 4. Questions and open choices

**Before the build (define-work, plan-work).** A choice is a question for
the operator only when all of these are true:

1. The request, the conversation, the repo, a project rule and an approved
   spec do not answer it.
2. The answer changes what the product does for its user.
3. A wrong guess is expensive to reverse.

Every other choice is the author's call: decide it and record it. Mechanics
never pass this test. A design does not ask for an exception to a project
rule; it complies. Send the questions that pass in one message, each with
your recommendation, so that one word answers it. If none pass, ask none.
While a question is open, continue all work that does not depend on it, on
your recommendation.

**During execution and delivery.** Planning exists so that execution never
asks: the plan made the decisions, and each premise and live-check outcome
has its fallback in the node's contract. A graph that leaves a choice to the
operator during execution is a failed plan, and a run that stops to ask is a
failed run.

- A choice that the graph, the specs, the project and the operator's words
  leave open is the author's call. Take the option that best meets the spec
  with the least to reverse, record it with `log` as the author's call with
  its reason, and continue.
- Never call a blocking question tool (a tool that holds the session until
  the operator answers). When something needs the operator's word, write it
  with `need "<text>"` to the graph's "Needs operator" list (format §2) and
  continue every step that does not depend on it. Without a graph, put it
  in the report.
- These need the operator's word: a merge; a destructive or irreversible
  action outside the work branch and its node branches (a push to the
  default branch, a force push, the deletion of a branch, data or a
  resource that the work did not create); a spec requirement that the work
  cannot meet without a redesign or a wider scope; an open security issue
  outside the work's scope; a delivery failure that three pushes did not
  fix.
- An action the session cannot do (hardware or access it does not have) is
  not a question. Apply the fallback that the node's contract fixes
  (format §4), report the check as not run with its reason, and continue.
  When the contract fixes no fallback, it is an open choice.
- A live check (a check against a real service, device or account) is run
  by the executor, like every other check, as the repo's verify skill says
  when there is one. It is never handed to the operator.

## 5. The size router

Size the work at the entry of each skill and tell the operator the size in
one line. It is not a question. The operator can change it, and an
operator's request for a design document or a graph is followed for any
size.

| Size | Sign | Flow |
|---|---|---|
| Small | The change fits one session and touches no risk path. | Implement test-first on a work branch, run the scoped checks, then deliver-work: its one review and one pull request. No design document, no graph. |
| Standard | The change needs more than one session. | define-work, then plan-work in the same session, one audit of the spec and the graph together, the operator's approval, execute-work, deliver-work. |
| Risk path | A file the change is expected to touch matches the repo's risk list (§6). | Standard. In addition, each node on the risk list gets a written plan, one node review with one fix check, and the `judgment` capability. |

- A risk path is never Small, also when the change is short.
- "Fits one session": one implementer can hold the request, the code it
  touches and its tests in one context.
- Small work is still test-first, with the failing output and then the
  passing output kept as evidence, and has no stubs. A choice that passes
  the question test (§4) is asked in one message; the rest are the author's
  calls, listed in the pull request body.
- When the work outgrows its size, say so in one line and step up. Work
  already done is kept.
- The planner does not choose the risk class. The tool sets it from the
  risk list (§6, §10).

## 6. The repo profile

What differs between repos is in files of the repo, not in the skills. Each
file is optional and is a rule file (§1).

| File | Holds | When it is absent |
|---|---|---|
| `docs/agents/risk-paths.txt` | Globs, one for each line: the risk paths the operator approved. The list is the union of the file on the work branch and the file on the default branch, so a branch cannot shorten it. The strictest match wins. | No path is a risk path. Say "no risk list" in the size line and in the report. |
| `docs/agents/profile.md` | `- **keep-check:** \`cmd\`` (run at each keep), `- **floor:** \`cmd\`` (the full floor; `report` shows it, the controller runs it), `- **test-count:** \`regex\`` (one capture group; the sum of its matches is the number of tests a run executed). | The keep-check is not run. The floor is the graph header's Verification floor (format §2). The executed-test count is not checked. |
| `REVIEW.md` | What blocks, and the repo's review rules (§8). | The default definition in §8. |
| The repo's verify skill | How to run the live checks. | The executor runs each live check as its contract states. |
| The repo's steward skill | How to care for an open pull request. | deliver-work's own steps. |

- **Scoped checks** are the checks that cover the files a change touched.
  They run during the graph. The **full floor** runs at graph completion and
  at a milestone the operator names, not at each node.
- A check run that executed no test is not a pass.

## 7. Capabilities

A node's capability is chosen at creation by the work's complexity, nuance
and technicality:

| Capability | Work |
|---|---|
| `lookup` | Read-only work: find files, trace code, summarize, classify, extract; run a check and report its output. Changes no file. |
| `mechanical` | Small edits the contract fully decides: copying, renaming, fixtures, docs that restate code. |
| `implementation` | Ordinary implementation from a complete contract. |
| `judgment` | Design choices the contract leaves to the implementer; core or shared code; concurrency, security or data-loss risk; interfaces between nodes; each node on a risk path and its review; a second or later attempt at a node; the audit and the whole-branch reviews. |

A node that edits files is never `lookup`.

A capability names the class of task. A session maps it to the subagent or model it uses for that class of task — `judgment` for demanding or nuanced coding work, `implementation` for normal coding work, `mechanical` and `lookup` for simple work — and never to a newer or frontier model beyond that class. When the session's configuration assigns a model to a role (an implementer, a reviewer, a planner), that assignment wins over the capability.

Choose the subagent by its capability as the session describes it; do not set a model on the call when the session describes subagents.

## 8. The review loop

One rule for the audit of the spec and the graph (plan-work §5), the node
review on a risk path (execute-work §4), the completion review
(execute-work §5.6) and the delivery review (deliver-work step 3).

1. **One review.** The reviewer is the operator's or the project's declared
   reviewer; otherwise a fresh reviewer that has not seen this session, with
   the `judgment` capability.
2. **Triage** by the controller, for each finding, before any fix:
   - **Confirm** it: read the code or text it cites, or run a small check.
     Record a refuted finding with its reason and drop it.
   - **Rank** it: blocking or not, and its blast radius (users, code paths,
     or tests only).
   - **Decide.** Fix a blocking finding now, with the cheapest correct fix.
     A finding that does not block is one line in `backlog.md` (in the
     report when there is no graph), or is rejected with a reason.

   The agent that fixes does not judge the findings. The fix for a finding
   is the controller's call; a finding goes to the operator only by §4.
3. **One fix pass** for the findings decided as fix now, test-first for
   code. With no such finding, the loop ends here.
4. **One follow-up.** The same reviewer or a fresh one reads only the
   finding list and the fix diff. It reports each finding as closed or not
   closed. It may raise a new finding only in code that the fix added.
5. **Stop.** No second fix pass and no second follow-up. The controller
   decides what is still open: fix it inside the next stage, write it to
   the backlog, or reject it with a reason. A reviewer is not required to
   agree: review is input, and the controller decides.

**Blocking** is defined by the repo's `REVIEW.md` when it exists. The
default definition: a wrong result; lost data; a leaked secret or leaked
data; a broken contract or spec requirement; anything that blocks a
rollback. Test strength, text, names and style never block.

**Briefs.** For a node, the brief comes from the tool:
`brief <id> --kind review`, and
`brief <id> --kind followup --since <sha> --findings <file>` for the
follow-up. The controller adds to it only the unit header (execute-work
§5.3) and the probe list below. The tool
has no brief for the audit or for a whole branch: write that one by the
same rules:

- It is pointers, not pasted summaries: the paths or the commit range, the
  spec section, the contracts touched, the header's review focus, and
  `REVIEW.md` when it exists. It holds no summary, reasoning, concern or
  history from this session.
- The task: find defects, not approve. Report each finding with its
  location (file and line, or spec section), the failure it causes, and the
  evidence.
- For code, probe at least: every entry point that reaches the changed
  code; the state left when a write fails partway; which component owns
  each piece of state the change touches, and whether every reader agrees;
  hostile, malformed and large input; the seams with recently merged work.
- For the audit, also report "requirements with no source": each limit,
  timeout, expiry or deletion rule that cites no operator request.
- The reviewer starts no agent. It runs no mutation test unless the
  contract asks for one.

A blocking finding, or several findings of one kind, shows which of the
author's own checks was skipped. Do that check again over the whole
artifact.

## 9. Waiting and status

- Wait on completion notifications only. Do not poll with sleep, do not run
  a command that does nothing, and do not send a message that holds only
  status.
- Each watcher has a timeout, and it reads the state of the pull request,
  not only its checks: conflict, mergeable, and comments.
- Each background subagent has a progress deadline, stated when it starts.
  At the deadline, look at it one time and replace an agent that has
  stopped.
- A status claim comes from `report`. Every claim cites a result from this
  session. Something not run is reported as not run, with its reason.

## 10. The tool

`python3 <skills directory>/work-graph/scripts/work_graph.py <command> <graph> …`
keeps the state of a graph. The controller does not edit the state in
`graph.md` by hand and makes no bookkeeping commit: the tool does both. Each
command validates first and takes `--dry-run`.

Each tool commit is pushed: `start`, `keep` (also for a failed attempt),
`block`, `reopen`, `log` and `need` push the work branch after the commit,
unless `--no-push` is given. A push that fails or is rejected is printed as
`push: FAILED <reason>`. It is not an error exit and not an attempt: the
commit is made, and the next push carries it. `start` and `keep` refuse on
the repository's default branch: create a work branch first. No command
pushes to the default branch.

| Command | Does |
|---|---|
| `check` | Refuses a graph that is not valid (format §7). Exit status 0 is the only proof of validity. |
| `ready`, `status` | The nodes to run now; counts for each state, the schedule and the stuck nodes. |
| `start <id> [--green-at-base "<reason>"]` | Creates the checkout and the branch `<work-branch>--<id>`. Sets the risk class from the node's Files. Runs Acceptance and requires it to fail (a run that executes no test counts as a failure). Sets `IN-PROGRESS`, with the checkout, the risk class and the attempt count in Refs. Commits and pushes. |
| `keep <id> [--review "<result>"]` | Refuses a node branch that edits `graph.md`, `history.md` or `backlog.md`. Sets the risk class again from the real diff and requires `--review` on a risk node. Merges the work tip into the node branch. Runs Acceptance and the keep-check there. Fast-forwards the work branch. Sets `DONE`, archives, makes one commit, pushes, and removes the checkout and the node branch. A failure (a merge conflict included) counts an attempt; the third sets `BLOCKED` and keeps the commits, the branch and the checkout. When a step fails after the fast-forward and before the graph commit (a commit hook, for example), `keep` puts the work branch and the graph files back, keeps the checkout and the node branch, counts no attempt and exits non-zero: correct the cause and run `keep` again. |
| `block <id> --reason "<text>"` | Sets `BLOCKED(<reason>)`. The branch and the checkout stay. Commits and pushes. |
| `reopen <id> --reason "<text>"` | After a re-plan: sets a `BLOCKED` node `IN-PROGRESS` again on its kept branch and checkout, with `attempts=0`, or, when the node has no branch because it was blocked before `start`, sets it `TODO` again with empty Refs for `start` to run; in the two cases it adds the Log entry `<id> re-planned: <reason>`. Makes the checkout again from the branch when it is gone. Deletes nothing. Commits and pushes. |
| `log "<entry>"` | Adds a Log entry. Commits and pushes. |
| `need "<text>"` | Adds an entry to `## Needs operator`. Commits and pushes. |
| `brief <id> --kind implement\|review\|followup [--since <sha>] [--findings <file>]` | Writes the brief for a subagent. The implement brief holds the risk class, the implementer's rules (the plan first on a risk node, the Premises check, test-first with the red and the green output, no stubs, no edit of the graph files, no dependency change the contract does not name, no agent) and what the implementer reports: status, commits, the Acceptance output, each finding with its file and line. |
| `report` | Writes the status report: the states, the closed and blocked nodes, the operator entries, the lines of `backlog.md`, the Log entries that hold "author's call" and "not run", the graph path, the work branch, its web link for a GitHub `origin` and whether it is pushed, the last reviewed head, the floor command, and the pull request state. |
| `archive` | Moves closed rows and old Log entries to `history.md`. |

When the session cannot run the tool, do the same steps by hand, in the
same order, and say so in the report. A change of plan (a new or split
node, an edge, a contract, a `DROPPED(<evidence>)` node) is not state: the
controller edits it, records the reason with `log`, runs `check`, commits
and pushes.

After `BLOCKED`, the controller re-plans the node or splits it, on the kept
commits. Nothing is deleted.

- **Re-plan:** change the contract when the re-plan changes it, then run
  `reopen <id> --reason "<text>"`.
- **Split:** make the new nodes and run `check`. Set the old node
  `DROPPED(split into <ids>)` by hand edit, and record it with `log`.

## 11. A spec change

A spec changes only when the operator changes a requirement, a premise has
drifted, a blocking audit finding is in the spec, or the operator accepts
delivered behaviour in place of a requirement. A finding that does not
block changes no spec.

Rewrite the affected section as final text, never as an appended amendment:
the implementer reads the section, and two texts that disagree mislead it.
Keep the section's heading and number, because the graph points to them. Add
one line to the spec's `## Change log` (create it at the end if absent): the
date, the section, who decided (the operator, or the author's call), and
the reason. A section an agent rewrote is the author's call until the
operator approves it, and is never a citation on its own authority. The
rewrite does not wait for that approval: record it and continue.
