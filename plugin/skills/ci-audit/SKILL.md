---
name: ci-audit
description: Audit continuous integration coverage, release checks and parity using evidence.
---

# CI audit

Audit read-only. Inspect only relevant job and trigger summaries, then inspect the cited steps or files needed to establish their behavior. Do not assume `act-lite` or `act101` is installed. Use ordinary file search when unavailable.

Inventory `.github/workflows/ci.yml`, `skills.yml`, `plugin-check.yml` and `release.yml`; `CONTRIBUTING.md`, `scripts/check_release.sh`, `install.sh`, `install.ps1`, `plugin/bin/act-lite-mcp`, `Cargo.toml`, `plugin/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` and `crates/act-lite-cli/tests/plugin_version.rs`. Record trigger, scope, runner, target, configuration, identity, purpose, evidence and measured timing and cost when available. Mark missing values unknown, never zero.

Separate pull request, default branch, tag and manual contexts. Inventory the required floor, each target build, archive and checksum smoke, publication, post-publication installer smoke and published asset verification separately. Manual dispatch does not publish. Record immutable tags and fix-forward policy. Do not count release checks as pull request duplicates.

Make JSON arrays of observed and recommended records with `identity`, `context`, `base`, `candidate`, `kind`, `target`, `config` and `evidence`. Use the same base and candidate trees for comparisons. Supply `timing` only when measured; record flaky results as `outcome: "flaky"`. For equivalent platform-independent tests, give both records the same `equivalence` only when evidence supports it; for divergent target semantics record `semantics`. Mark incomplete evidence with `evidence_missing: true`. Kinds distinguish tests, builds and smoke checks.

Run `python3 plugin/skills/ci-audit/scripts/parity.py --observed PATH --recommended PATH`. Review the JSON findings, evidence and unknowns; this is a candidate report, not proof of production parity. Check target-specific code, conditional compilation, flags and features, native dependencies, operating system APIs, environment, paths, application binary interface and toolchain differences. Where affected targets are unknown, recommend the broader applicable target set. Identical source or names do not prove equivalence. Test grouping never proves shipped artifact builds or smoke checks. Report false negatives, true positives, flakes, possible duplicates, safe-skip candidates and unknowns with sources. Do not change checks, triggers or safeguards; any retirement needs separate approval and real evidence.
