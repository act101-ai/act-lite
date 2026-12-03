# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## What this is

act-lite is a Rust workspace that builds one binary, `act-lite`. It parses source files with tree-sitter (43 languages) and answers structural questions (skeleton, symbols, outline, definition, references, callers), runs code-health and dependency analyses, and sequesters `.env` secrets. It does not edit code. Commands: `query`, `analyze`, `mcp serve`, `env`. The README is the user-facing specification and is long (~2000 lines); several tests read it (see below).

## Commands

```sh
cargo build --release                       # binary: target/release/act-lite
cargo test -p act-lite-cli --test query_cli # one integration-test file
cargo test -p act-lite-parser <name>        # filter by test name
```

CI checks (run all before a PR; from CONTRIBUTING.md):

```sh
cargo fmt --check
cargo check --workspace
cargo test --workspace --no-fail-fast
cargo clippy --workspace --all-targets -- -D warnings
cargo deny check
python3 -m unittest discover -s tests/scripts -v   # installers, plugin launcher, release script
python3 -m unittest discover -s tests/skills -v    # plugin skills and work_graph.py
```

- MSRV is `rust-version` in `Cargo.toml` (1.90); edition 2024. CI runs `cargo check --workspace --locked` on the MSRV when a `Cargo.toml`/`Cargo.lock` changes.
- After any dependency change, regenerate licenses (CI fails on a diff):
  `cargo about generate --config about.toml --output-file THIRD-PARTY-LICENSES about.hbs`
- Parser snapshot tests use `insta` (`crates/act-lite-parser/tests/snapshots/`).
- LSP integration tests (`crates/act-lite-lsp/tests/`) skip when the server binary is not on `PATH`. Set `ACT_LITE_REQUIRE_LSP=<binary>[,<binary>]` to make a skip a failure.
- Useful runtime env vars: `ACT_LITE_DISABLE_LSP=1` (never start a language server), `ACT_LITE_INSTALL_LSP=1` (allow auto-install of a missing server).
- CI scopes Rust checks to changed crates plus their dependents (core → parser → lsp → cli; secrets → cli). Every PR starts both the CI and Skills workflows; a first `scope` job in each skips the work jobs when the change is outside that workflow's scope, so a change only under `docs/**`, `plugin/skills/**` or `tests/skills/**` runs no CI work jobs. A change only to `.github/` workflows runs no Rust checks.

## Architecture

Crate dependency order: `act-lite-core` → `act-lite-parser` → `act-lite-lsp` → `act-lite-cli`; `act-lite-secrets` is independent and used only by `cli`.

- **act-lite-core** — no-I/O types: `Location`/`Range`, `Symbol`/`SymbolKind`, `ActError`, and the language registry (`registry.rs`), which collects `LanguageMeta` entries through the `inventory` crate.
- **act-lite-parser** — tree-sitter layer. `Grammar` enum (`grammar.rs`) lists every language; each language has `src/languages/<lang>.rs` implementing `LanguageSupport` and self-registering with `inventory::submit! { LanguageMeta { .. } }`. Tree-sitter queries live in `queries/<lang>/{skeleton,symbols,references,locals}.scm` and are compiled in with `include_str!`. `regions/` splits Vue/Svelte/Astro components into script/template regions. `deps/` extracts imports. Some grammars are vendored (`/vendor/` at the root: dart, kotlin, scss, sequel; `crates/act-lite-parser/vendor/`: css, dockerfile, markdown — see their `LOCAL_PATCHES.md`). Many `tests/*_audit.rs` files enforce invariants over all grammars and query files.
- **act-lite-lsp** — LSP client used for `references`, `callers`, `callees`, `implementations` in languages that have a server. `LspPool` spawns one client per grammar lazily; `servers.rs` lists the servers and install commands; `watchdog.rs`/`job.rs` own child-process lifetime. Without a server, `references` falls back to a name-level search.
- **act-lite-secrets** — `.env` sequestration store, redaction of command output, and `run` with injected secrets (Windows ACLs in `acl.rs`).
- **act-lite-cli** — `cli.rs` (clap), `query.rs` + `definition.rs` (query runners), `analyze/` (analyzers: patterns, hotspots, clones, graph, cycles, coupling, impact; shared `envelope.rs` result format, `discovery.rs`/`ignore.rs` file discovery, `deps/` per-language import resolution for the dependency analyzers), `mcp/` (rmcp stdio server), `env.rs`. Stdout printing is denied by `clippy::print_stdout` outside tests; write through `stdout.rs`, which handles broken pipes.

### Cross-cutting invariants

- **MCP ↔ CLI parity.** Each MCP analyzer tool returns the same JSON as its `act-lite analyze` command. Tool name = command name with `analyze_` removed and `_`→`-`; a `snake_case` parameter = `--kebab-case` flag. Tool descriptions have one source: `mcp/catalog.rs` (`TOOLS`).
- **README is tested.** `tests/readme_languages.rs`, `readme_components.rs` and `analyze_deps_coverage.rs` check the README's language list, capability table and dependency-language table against real behavior. Adding or changing a language or capability requires a matching README change.
- **One version everywhere.** `[workspace.package] version` in `Cargo.toml`, `plugin/.claude-plugin/plugin.json`, and the `act-lite` entry in `.claude-plugin/marketplace.json` must match (`cargo test -p act-lite-cli --test plugin_version`). Bump all three in one commit; tags are `v<version>` and are never moved or deleted.
- **Patch numbers.** An odd patch number (1.3.5, 1.3.7) is a release of the project's own changes. An even patch number (1.3.6) is reserved for a release that fixes a defect that someone outside the project reported.

## Plugin (`plugin/`)

A Claude Code plugin vendored by other marketplaces. `.mcp.json` starts `bin/act-lite-mcp` (sh/cmd/ps1 launchers that download and checksum-verify the release binary into `CLAUDE_PLUGIN_DATA`). Each `plugin/skills/<name>/SKILL.md` frontmatter must be a flat YAML mapping of single-line string values; `name` equals the directory name. CONTRIBUTING.md has the full rules and a validation loop. Shipped skills name no model; they describe work by capability (`lookup`, `mechanical`, `implementation`, `judgment`). `plugin/skills/work-graph/scripts/work_graph.py` is the work-graph tool, tested by `tests/skills/`.

## Work graphs

- Work programs live in `docs/work/<program>/`.
- When a work graph is complete (every node `DONE` or `DROPPED`), the delivery pull request deletes `graph.md`, `history.md` and `nodes/`. `decisions.md` and `design.md` stay. A `backlog.md` stays only when it has open lines. Git history keeps the deleted files.
- A graph with an open node keeps all its files.
