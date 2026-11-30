# Node template

Copy the block below to `docs/work/<program>/nodes/<id>.md` at creation. Fill
the contract; write `—` for Files, Consumes, Produces or Premises when there
is nothing to list. Leave the **Demonstrates:** line out when the node title
already states it. The fields are defined in `graph-format.md` §4.

```markdown
# <id> — <what the node delivers>

**Spec:** <spec path> §<section>
**Files:** `<path>`, `<path>`
**Consumes:** `<name>` (<id of the node that produces it>)
**Produces:** `<name(params) -> return type>`
**Seams:** <the interface or entry point where a test drives the behaviour>
**Demonstrates:** <what can be shown on the work branch when the node is done>
**Acceptance:** `<check>` → <the result that means pass>; false when <the observation that shows it false>
**Premises:** <premise>: <outcome> → <action>; <outcome> → <action>
```

A node that preserves behaviour (a move, a rename, a refactor) cannot be red
at the starting commit. Add its reason at the end of the Acceptance line:
`; green at base: <reason>`.

## Plan section: risk-path nodes only

A standard node has no `## Plan`: its implementer plans from the contract.
For a node on a risk path, the implementer adds the block below to the node
file as its first commit after `start`, before any code. Write it for an
implementer who has not seen the codebase or the spec.

- **Steps.** Each step is one action with a checkable result, as a checkbox
  (`- [ ]`): write the failing test; run it and see it fail; implement; run
  it and see it pass; commit.
- **A test step** gives the test name and its assertions as code, with the
  spec's exact values.
- **A code step** gives the exact signature, the file, and the values the
  spec fixes. It gives a body only for an algorithm that the signature and
  the tests do not decide.
- **A verification step** gives the check and the result that means pass.
- **Interfaces.** Copy the contract's Consumes and Produces with the exact
  signatures as they exist in the code now.
- **No placeholders.** "TBD", "handle edge cases", "add validation", "same
  as N3", and any name that no node defines are defects.

The plan's author runs these checks one time and fixes what they find:

1. **Spec coverage.** Every requirement in the spec section maps to a step.
2. **Step scan.** Every step lets the implementer write exactly one
   reasonable thing.
3. **Interface match.** Names and signatures match the contracts of the
   nodes this node consumes from and the nodes that consume from it.
4. **Review focus.** Every review-focus line assigned to this node has its
   test.
5. **Proportion.** A plan longer than the code it describes has written the
   code. Replace bodies with signatures and assertions.
6. **Live code.** Open every path, symbol and signature the plan cites and
   confirm each against the code as it is now. Search the code for an
   existing function that already does what a step builds.

```markdown
## Plan

**Interfaces (as they exist now):**
- Consumes: `<exact signature>`
- Produces: `<exact signature>`

- [ ] Write the failing test `<test name>`:
      <assertions as code, with the spec's exact values>
- [ ] Run `<check>` → FAIL: <expected failure>
- [ ] Implement `<signature>` in `<path>`
- [ ] Run `<check>` → PASS
- [ ] Commit
```
