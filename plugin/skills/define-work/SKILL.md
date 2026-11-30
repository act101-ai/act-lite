---
name: define-work
description: Turns a request into a design document with no open question, committed and pushed for the operator's approval, before any code is written. Use when the operator asks to build, add, change or design something whose intent, scope or constraints are not yet settled ("I want to add…", "what should we build", "help me think this through", "let's design this"), or asks to brainstorm, scope or spec a change.
---

# Define Work

This skill answers "what should we build". It ends with a design document
that has no open question, committed and pushed. It does not plan, it does
not build, and it opens no pull request.

Read `../work-graph/references/process-common.md` one time in the session.
It is cited below as "common §n" and holds the rules notice, precedence, who
owns what, the question test, the size router and the review loop.

## Procedure

1. **Size the request** (common §5) and tell the operator the size.
   - **Small:** write no design document. Say so, and follow the Small flow
     of common §5. This skill ends here.
   - **Standard or risk path:** steps 2 to 9.

   A request that holds several independent projects: order them by
   dependency and define one at a time. The order is the author's call.

2. **Recon.** Read the project instructions (CLAUDE.md, AGENTS.md,
   CONTRIBUTING and the documents they name), the repo profile (common §6),
   the code and docs the request touches, existing designs and specs, and
   any design workflow the project declares (its template, location, review
   and approval steps). Find what the repo contains where the request
   lands, what the touched files declare, who uses the symbols the change
   touches, and, for a structural change, what else breaks if they change.
   Answer from the repo what the repo can answer. A text match is not a
   binding: report each finding as what it is. Report the play-back of the
   system (what the code does where the request lands, and how the request
   relates to it) in the same message as the questions of step 3, or with
   the document when there are none. It is not a turn that waits for an
   answer.

3. **Decide.** Build the whole design from the request and the recon. Take
   every statement in the request as decided. Decide each open choice by
   the question test (common §4), and send the questions that pass in one
   message, before the document is written. A question that appears after
   the document is written is a defect in the document, and the author
   closes it. When the recon contradicts the request, say so once, with the
   evidence and the resolution you chose. It is a question only when it
   passes the test.

4. **Keep the design the size of the request.** The design is the simplest
   one that meets the stated purpose. Each mechanism the request did not
   ask for names the failure it prevents and what it costs. Drop it when
   the simplest safe behavior (refuse, report, do nothing) is enough. Do
   not remove a behavior the operator asked for to make the design smaller.

5. **Alternatives.** Weigh the approaches and drop any that conflicts with
   the stated purpose. Keep each rejected approach with its reason for the
   document. Show two or three, with your recommendation, only when the
   choice passes the question test.

6. **Design document.** Write it where the project keeps designs, else at
   `docs/specs/YYYY-MM-DD-<topic>-design.md`. The project's template wins;
   otherwise cover:
   - intent: the problem, and why it matters now
   - goals and non-goals
   - constraints
   - the decided parts of the approach, each marked as the operator's or the
     author's call, with a text diagram where several parts interact
   - the seams: the interfaces where a test can drive each behavior
   - alternatives considered and rejected, each with its reason, so that a
     later session does not propose them again
   - the files the change is expected to create or change, from the recon,
     with one line each on why
   - what is left to the builder
   - each premise the design depends on that is not confirmed yet (an
     external service, a device, a live check), with the action for each
     outcome, so that neither planning nor execution has to ask
   - acceptance: what "done" means, as checks a test or a command can decide

   Each limit, timeout, expiry or deletion rule in the document cites the
   operator request it comes from (the operator's words and their date).
   One that has no source is removed, not kept for safety.

   Cite the recon evidence (file:line) for each claim about existing code.
   Match the length to the substance; no filler sections. The document
   states behavior, interfaces, state and acceptance. It leaves to the
   builder what a builder can decide.

   Before the document is finished, the author does all of these, and does
   not leave them to a reviewer:
   - opens every file and symbol the document cites and confirms each
     claim;
   - walks each flow from start to end: the normal path, a failure partway,
     two actors at the same time, and every other entry point to the same
     behavior;
   - names the one owner of each piece of state and checks that every
     reader agrees;
   - checks hostile, malformed and large input at each boundary the design
     adds;
   - checks the design against the project's rules and approved specs, and
     complies;
   - reads the document as a builder who cannot ask: each place where the
     builder must guess is a gap, and the author closes it.

   The finished document has no open question and no "not resolved" list.
   Commit and push it on a work branch when it is first written and after
   each change.

7. **Audit.** One audit covers the design document and the work graph
   together, and plan-work runs it (plan-work §5). When the work goes on to
   planning in this session, run no audit here. Only when this session ends
   at the design document, run the review loop (common §8) one time on the
   document: the reviewer must plan and build from it and cannot ask its
   author. A fix follows step 4: it adds no mechanism when a simpler
   behavior closes the finding, and it removes no behavior the operator
   asked for.

8. **Approval.** Record `**Status:** proposed <YYYY-MM-DD>` in the document
   header and push. Open no pull request. When the work goes on to planning
   in this session, continue to step 9 now: planning is not building, and
   plan-work asks for the approval one time, for the spec and the graph
   (plan-work §6). Otherwise give the operator the branch, the document
   path and the author's calls that change what the operator gets.

   Nothing is built before the operator approves the design. Building is
   product code, scaffolding, dependency installs or project creation;
   reading, recon and planning are not. The approval is the operator's word
   on the pushed text, and it covers only the text the operator saw. An
   explicit instruction to build without review ("just build it", "no need
   to approve") is the approval. Record it in the header: `**Status:**
   approved by <who> <YYYY-MM-DD>`. A spike the operator agrees to is
   labeled throwaway; keeping any of it needs a new approval.

9. **Hand over.** The document is the authority spec for planning. Planning
   follows the operator's instruction, else the project's planning
   workflow, else plan-work. When the request includes planning or
   building, go on without asking.

## Report

The design document is the report. Each claim about existing code cites its
evidence. Each check that did not run is named in the document as not run,
with its reason. The report gives the branch and the document path.
