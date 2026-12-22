# Verification topology

## Context

The existing CI, Skills, Plugin check and Release workflows remain unchanged. CI scopes Rust checks by crate and dependents; Skills scopes its Python checks to skill changes. Plugin check runs independently. Release keeps its floor, five target builds, archive and checksum checks, publication and installer smoke checks. These are not interchangeable.

## Decision

Use schema 1 as an advisory shadow proposal only. The workflow is deliberately disabled. No recommendation replaces a required check. Policy and runtime must come from an immutable commit on the protected default branch of the canonical repository, not from a candidate. Candidate objects and all resulting reports are untrusted data. No candidate command, hook, build script, dependency or provider executable may run in the remote pilot.

Before any activation, confirm canonical repository and default branch, branch protection, trusted workflow selection, runner isolation, pinned tooling and safe candidate-object access. A workflow cannot establish its own protection. First merge the policy and trusted runtime to the protected branch. A missing or moving base, divergent history or unavailable provider is unknown, not permission to skip. Local results are advisory.

## Tier justification

### Local

Manual, bounded checks can give early feedback. A full recommendation is not permission to exceed the approved test scope.

### Integration

The current CI and Skills checks remain authoritative. A future manual shadow run may compare recommendations with a separately identified legacy run, without changing either result.

### Async

A full sweep is a proposal, not an active schedule. Its cadence and scope require approval.

## Runner mappings

The file mappings are intentionally narrow: a changed mapped test points to itself. They do not establish coverage of source files. Unmapped files, missing impact evidence and uncertain changes require the broader recommendation. In particular, the runtime's file target cannot reliably name a Rust integration test for Cargo: the Rust targeted command is a non-authoritative placeholder and must not be executed as proof. Use the existing CI crate cascade until a validated Rust mapping exists. No runner invocation is enabled by this proposal.

## Fallback local

When impact, mapping or the provider is uncertain, recommend broader checks, rather than infer coverage. Do not run an unapproved full suite.

## Fallback integration

Keep all existing required checks and target-specific safeguards. A malformed policy or untrusted report cannot waive them.

## Target evidence

The release workflow names x86-64 and AArch64 Linux, x86-64 and AArch64 macOS, and x86-64 Windows builds. Each build and its applicable archive, checksum and smoke checks remains separate. The topology lists these five targets; it does not claim that every smoke check runs on every target. The release workflow is the source for the actual smoke matrix and publication order.

There is no candidate-pinned evidence that a test has equivalent semantics across these targets. The equivalence group is empty. Platform APIs, conditional compilation, native dependencies, toolchains and configuration may differ even for identical source. Unknown affected targets require the broader applicable target set. A future evidence record must identify its test scope, targets, configuration, findings and remaining unknowns before any grouping is proposed.

## Deferred decisions

Confirm deployment premises and a safe plan-only implementation, then collect paired real runs over an operator-selected window. Fixture results are not real-run evidence. Compare skills, leaf and core crate changes, manifests, workflows, launchers, deleted and unknown paths, and target-specific behavior. A mismatch blocks a retirement recommendation for that slice. Each retirement needs explicit approval, evidence, current required-check settings and a rollback plan. Release publication and post-publication installer smoke are separate from pre-release checks.

## Retirement record

No checks retired. Append approved retirement decisions and their evidence here; do not rewrite earlier entries.
