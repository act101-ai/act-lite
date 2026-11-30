---
name: deliver-work
description: Takes finished work to a reviewed, CI-green pull request, reports it, and carries out a merge or discard only when the operator authorizes it. Use when implementation is complete and the operator asks to finish, wrap up, ship, deliver or open a PR for the work ("open a PR", "ship it", "we're done, wrap this up"), to respond to review feedback on that PR, to merge a finished branch ("merge it", "land it on main") or to discard one.
---

# Deliver Work

This skill takes finished work on a branch to a reviewed, CI-green pull
request and reports it. It opens the one pull request of the work. It does
not plan or build: unfinished work goes back to its plan.

Read `../work-graph/references/process-common.md` one time in the session.
It is cited below as "common §n" and holds precedence, who owns what, open
choices, the size router, the repo profile, the review loop, the wait rule
and the tool.

## Adapt

Precedence is in common §2. When the repo has a steward skill (common §6),
read it: it decides how steps 5 and 6 run. This skill never depends on
`/ship` or `/steward`: an agent cannot start them, so this skill does the
watch itself. Merge, discard, force push, removal of a checkout and a push
to the default branch need the operator's authorization (step 8); a merge
authorization covers pushing that merge. The operator can skip a step; that
removes only that step, and the report lists it as skipped at the operator's
request.

## Procedure

1. **Find the work,** in this order:
   - **Branch:** the current branch, unless the operator names one. On the
     default branch or with no branch checked out, create a branch at the
     current commit with the project's naming convention before anything is
     pushed, and leave the local default branch as it is.
   - **Uncommitted changes:** commit those that belong to the work, with the
     project's message convention. Leave the rest untouched: never stash,
     reset or commit them, and never carry them to another branch. Name them
     in the report when they could change a check's result.
   - **Base,** the first of these that exists: the base of the branch's open
     PR (a closed or merged PR does not count); the base the operator or the
     project declares (the plan, the graph header); the repository's default
     branch. Never the branch's own upstream. When two of these differ, use
     the first, and name the others in the PR body. With no remote, the base
     is the commit the work started from; when that is not known, it is the
     merge base with the local default branch, named in the report. A base
     that is the same commit as the work leaves nothing to deliver: report
     that, and stop.
   - **Requirements:** the design, spec, graph, issue or request the work
     answers. Small work (common §5) has only its request.
   - **A plan or work graph** with an open item is unfinished: say so and
     stop, unless the operator named this point as a milestone. When the
     work comes from a graph, a defect found while delivering goes back to
     it as a new node or a backlog line, or is rejected with a reason
     (step 3); delivery resumes at step 2 when each new node is done.

2. **Verify the tree being delivered.**
   - Merge the base into the branch only when the two conflict. Merge, not
     rebase: rebasing pushed commits needs a force push. Resolve each
     conflict from the code, the requirements and the history of both
     sides. A resolution that chooses between two behaviors is the author's
     call: name it in the PR body.
   - Run every check CI runs for this diff. Read the CI configuration (the jobs a PR triggers, their path filters)
     and the project's verification rules. Include the PR-title and
     commit-message lints where the project has them.
   - Read each check's output and its overall exit status, not a summary
     line. A check that cannot run here (secrets, another OS) is named; CI
     runs it in step 6.
   - The diff changes a dependency or a lockfile only where the contract or
     the request names it. Revert any other such change in a new commit.
   - Fix failures the work caused, test-first for code, and commit. Report
     the others with their output; do not work around them.

3. **Review stage:** the review loop (common §8) over the whole branch,
   from where it left its base to its head, with two reviewers on two axes:
   correctness, and conformance to the requirements.
   - **Skip it** when the graph's Log holds `completion review: <sha>` and
     only graph files changed after that sha (`report`: "last reviewed
     head"). The sha is the head of the work branch that includes the fixes
     of the completion review, recorded after its fix pass and its follow-up
     passed (execute-work §5.6). Cite the entry in the report.
   - After the one fix pass, run step 2's checks again, then the one
     follow-up. Then stop: what is still open is decided as a new node, a
     backlog line or a rejected finding, each with its reason.
   - A requirement the delivered code does not meet is fixed in the code.
     When the operator accepts the delivered behavior instead, rewrite the
     requirement section to describe what shipped, marked as the operator's
     call (common §11).
   - Keep each refuted, deferred and rejected finding with its reason for
     the report.

4. **Review feedback** from the operator or a PR reviewer. Read every item
   first, before changing anything: items interact. Check each item against
   the code. Take an unclear item in its most likely sense from the code
   and the requirements, and state that sense in the answer to the item. An
   item from the operator that changes an earlier decision of theirs is the
   new decision. An item from another reviewer that contradicts a decision
   of the operator is not applied: answer it with that decision and its
   citation. Then, in order: fix each correct item test-first; run step 2's
   checks; push; answer each item where it was raised, with the
   pushed commit that fixed it, or, for a wrong item, the evidence
   (file:line, test output).

5. **Push and open the PR.**
   - Open it now, as ready and not as a draft: the head has passed steps 2
     and 3. Open it when the graph is complete, at a milestone the operator
     names, or for Small work. When the branch already has an open PR, push
     to it and update its body.
   - Title and body: the project's conventions and PR template. Otherwise
     the title states the change, and the body gives what changed, why, the
     verification evidence (each check and its result, the review result),
     the author's calls and the open items. With a graph, take the state
     from `report`. Link the ticket the way the project's workflow says.
   - A rejected push means the remote branch moved: read the new commits,
     merge them, and run step 2 again. Never force it (step 8).
   - A failing commit or push hook: fix its cause. Never bypass it.
   - No remote: push, PR and CI do not apply; deliver the branch locally and
     report it.

6. **Watch CI to green,** by the wait rule (common §9): a watcher with a
   timeout that reads the PR state (checks, conflict, mergeable, comments).
   - On a failure, read the failing job's log, not a local reproduction,
     and list the differences between CI and this machine (license, HOME,
     OS, toolchain) before you guess a cause. Find the cause by reading the
     code path from the log's symptom to its source. Fix what the work
     caused test-first, run step 2's checks, push, and watch again.
   - One failure gets at most 3 pushes. After the third, the approach is
     wrong: stop pushing for it, and write what was tried to `need` (to the
     report when there is no graph).
   - A conflict with the base: merge the base (step 2) and push.
   - A failure the work did not cause: report it with the log excerpt;
     re-run the job only when the log shows an infrastructure fault.
   - Never merge the PR without the operator's word (step 8).

7. **Report** (below).

8. **After delivery.** Each action below needs the operator's authorization:
   their words in this session, or a standing authorization in the project's
   instruction files (CLAUDE.md, AGENTS.md, CONTRIBUTING, the documents they
   name). A workflow an agent wrote, or one stated only in a tracker or
   ticket, is not one, and a standing authorization never covers a discard.
   The request that started this skill authorizes the delivery (push and
   PR), not a merge, unless it asks for the merge in so many words ("merge
   it", "land it on main"); "ship it", "wrap up" and "finish" do not.
   Words in this session cover the state the operator saw. A merge asked
   for in the starting request also covers the commits this skill makes for
   this delivery in steps 1-6. Show the commits and ask again for commits
   from elsewhere, or for commits made after the operator saw a report and
   answered it.

   Never change a checkout that has uncommitted files, except by a confirmed
   discard (below).
   - **Merge** only when authorized. First confirm the head being merged is
     the head that passed steps 2, 3 and 6. Show a failing check or an open
     blocking finding to the operator and wait for their answer. Deferred
     and rejected findings go in the report; the merge does not wait on
     them. Use the project's merge method; when the project declares none,
     use the method that the base branch's recent history shows, and name
     it in the report.
   - **Merge without a forge** into the local base branch. When the base has
     moved, merge it into the work branch first and run steps 2 and 3 again.
     When the base branch has commits that are not on the remote base, stop
     and ask: never merge onto unreviewed local commits. Run step 2's checks
     on the merged tree before the merge commit; on failure, abandon the
     merge, which leaves the base branch as it was, and stop. With a remote,
     push the base branch; the merge authorization covers this push. A
     rejected push stops: report it, and never force it.
   - **Discard** only on the operator's words in this session. First name
     what will be lost: the branch, its commits, whether they were pushed,
     any open PR, and any checkout with its uncommitted files. Act only after
     the operator confirms that list in this session, local steps first;
     when a local step fails, stop before closing the PR and report. Delete a
     remote branch only when the operator names it.
   - **Remove a checkout** only when authorized, only if this delivery or its
     plan created it, and only after the merge or a discard. Show a refused
     removal to the operator; never force it outside a confirmed discard.
     Leave any other checkout in place and say so.
   - **Delete the branch** only when the operator asks. Show a refusal; do not
     escalate to a forced delete unasked.
   - **Force push** only when authorized for this branch, and only in the
     form that refuses to overwrite commits you have not seen.

## Report

- branch, base, and PR link;
- every commit hash on the branch since its base;
- each check and its result, and the CI and PR state (conflict and
  mergeable included);
- the review, or the `completion review` entry that replaced it: fixed
  findings; refuted, deferred and rejected findings with their reason; and
  the requirement sections rewritten;
- every open item, every step skipped at the operator's request, and every
  check that did not run, marked not run with its reason.

With a graph, the state comes from `report`. Every claim cites a result
from this session (common §9). Then wait for the operator for the actions
that still need authorization (step 8). When the merge is already
authorized and that authorization covers the head, continue to step 8.
