---
name: define-work
description: Turns a request into a design document and the first decisions-ledger rows, before any code is written. Use when the operator asks to build, add, change or design something whose intent, scope or constraints are not yet settled ("I want to add…", "what should we build", "help me think this through", "let's design this"), or asks to brainstorm, scope or spec a change.
---

# Define Work

This skill answers "what should we build". It writes `design.md` and the
first ledger rows. It does not plan or build, and it opens no pull request.

Read `../work-graph/references/process-common.md` ("common §n") one time
in the session. `graph-format.md` beside it is "format §n".

## Procedure

1. **Size** the request (common §4). Small work gets no design: follow the
   Small flow.

2. **Recon.** Read the project instructions, the repo profile (common §7),
   the code and docs where the request lands, and the operator's
   material, with an earlier `design.md` and `decisions.md`. Answer from
   the repo what the repo can answer.

3. **Interview.** The open choices are a tree: each depends on those above
   it. Do not show the tree.
   - Record each operator statement at once (common §5).
   - List the open questions once, one line each. Then ask one per
     turn: the one whose answer removes the most others.
   - Give your hypothesis, your recommendation and the result of each
     answer, so that "yes" answers it.
   - Read each reply against the whole tree. Say in one line what closed
     and opened, then choose again.
   - Challenge a vague term and a statement the recon contradicts.
   - Stop when no open choice changes the design.

4. **Write `design.md`** in the program's directory (format §1). The
   project's template wins. Otherwise cover:
   - intent;
   - goals and non-goals;
   - the behaviour and the interfaces;
   - the seams where a test drives each behaviour;
   - alternatives rejected, each with its reason;
   - acceptance, as checks a command can decide.

   The design is the size of the request: each mechanism the request did
   not ask for names the failure it prevents and its cost. Each limit,
   timeout, expiry or deletion rule cites the operator request it comes
   from; one with no source is removed. List no file paths: the node
   contracts hold them.

5. **Write `decisions.md`** by hand (common §5). Row D1 is
   `proposed`.

6. **Commit and push** the two files on a work branch (create one on the
   default branch).

7. **Hand over.** When the request includes planning or building,
   continue with plan-work; Gate 1 runs there. Otherwise run the gate on
   the design's rows (common §6); D1 stays `proposed`.

Nothing is built before Gate 1.
