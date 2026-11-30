#!/usr/bin/env python3
"""Run the nodes of a work graph: the node state machine, briefs and the report.

Bundled with the work-graph companion, beside work_graph.py, which dispatches
these commands here. Standard library only. Git through subprocess. This file
is the same in every repo that ships the skill.

    work_graph.py start  <graph.md> <id> [--green-at-base "<reason>"]
    work_graph.py keep   <graph.md> <id> [--review "<one-line result>"]
    work_graph.py block  <graph.md> <id> --reason "<text>"
    work_graph.py reopen <graph.md> <id> --reason "<text>"
    work_graph.py log    <graph.md> "<entry>"
    work_graph.py need   <graph.md> "<text>"
    work_graph.py brief  <graph.md> <id> --kind implement|review|followup
                                         [--since <sha>] [--findings <file>]
    work_graph.py report <graph.md>

Every command checks the graph first and refuses an invalid graph. Every
command takes --dry-run: it prints the actions and changes nothing.

The work branch is the current branch of the checkout that holds the graph.
A node runs in its own git worktree, `<worktrees of the Run line>/<id>`, on
the branch `<work branch>--<id>`. A node branch never changes graph.md,
history.md or backlog.md: those change only on the work branch, in commits
this tool makes. There is no discard: a failed attempt is counted, and the
third one sets the node BLOCKED with its branch and checkout kept; reopen
sets it IN-PROGRESS again on that branch after a re-plan. reopen sets a node
that was blocked before start, and so has no branch, TODO again.

start and keep refuse when the work branch is the default branch of the
repository. Each command that commits (start, keep, block, reopen, log, need)
pushes the work branch after its commit, to the upstream of the branch, else
to origin; --no-push turns that off. When the upstream is a default branch,
the push goes to the branch of the same name as the work branch on origin. A
push that fails is reported as `push: FAILED <reason>` and is never an error
exit and never an attempt. No command pushes to the default branch.

The repo profile is optional; an absent file turns its feature off:

    docs/agents/risk-paths.txt   one glob per line (`**` crosses directories,
                                 `#` starts a comment, several globs on a line
                                 are separated by spaces). The risk list is the
                                 union of the file in the working tree and the
                                 file on the default branch of `origin`.
    docs/agents/profile.md       lines of the form "- **<key>:** `<value>`":
                                 keep-check (a command, run as written at keep),
                                 floor (a command, shown by report), test-count
                                 (a regex with one capture group: the sum of its
                                 integer captures in a check's output is the
                                 number of executed tests).

This module also holds the citation check that `work_graph.py check` runs on
the header rules of a graph.
"""

from __future__ import annotations

import argparse
import datetime as dt
import functools
import json
import os
import re
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path


def _core():
    """The sibling work_graph module: the running script when it is the entry
    point (one copy of its state), else the imported module."""
    sibling = Path(__file__).resolve().parent / "work_graph.py"
    entry = sys.modules.get("__main__")
    entry_file = getattr(entry, "__file__", None)
    if entry_file and Path(entry_file).resolve() == sibling:
        return entry
    if "work_graph" not in sys.modules and str(sibling.parent) not in sys.path:
        sys.path.insert(0, str(sibling.parent))
    import work_graph
    return work_graph


wg = _core()

BACKLOG = "backlog.md"
GRAPH_FILES = (wg.GRAPH, wg.HISTORY, BACKLOG)
RISK_FILE = "docs/agents/risk-paths.txt"
PROFILE_FILE = "docs/agents/profile.md"
REVIEW_FILE = "REVIEW.md"
ATTEMPT_CAP = 3
NEEDS = "Needs operator"
DECISIONS = "Operator decisions"
CONSTRAINTS = "Global constraints"
CITED_SETTINGS = ("Workflows", "Hygiene", "Findings", "Ledger")
STATES = ("TODO", "PLANNED", "IN-PROGRESS", "BLOCKED", "DONE", "DROPPED")
PR_FIELDS = "number,url,state,isDraft,mergeable,mergeStateStatus,statusCheckRollup"

ITEM_RE = re.compile(r"^(?:[-*]|\d+\.)\s+(.*)$")
INSTRUCTION_NAMES = ("CLAUDE.md", "AGENTS.md", "REVIEW.md")
INSTRUCTION_PREFIX = "CONTRIBUTING"
INSTRUCTION_DIRS = (".github/", ".claude/", "docs/agents/")
DEFAULT_NAMES = ("main", "master")
REMOTE_HEAD_TIMEOUT = 5  # seconds: the one question to the remote about its default branch
GITHUB_RE = re.compile(r"^(?:https?://(?:[^@/]+@)?github\.com/|(?:ssh://)?git@github\.com[:/])"
                       r"([^/\s]+)/([^/\s]+?)(?:\.git)?/?$")
QUOTE_RE = re.compile(r'"[^"]+"|“[^”]+”')
DATED_RE = re.compile(r"(?<!\d)\d{4}-\d{2}-\d{2}(?!\d)")
PROFILE_RE = re.compile(r"^\s*[-*]\s+\*\*([A-Za-z-]+):\*\*\s+(`+)(.+?)\2\s*$")
WT_RE = re.compile(r"(?:^|;\s*)wt\s+([^;]+)")
ATTEMPTS_RE = re.compile(r"attempts=(\d+)")
REVIEWED_RE = re.compile(r"completion review:\s*([0-9a-f]{7,40})\b")
GIT_LOCAL_ENV = ("GIT_DIR", "GIT_WORK_TREE", "GIT_INDEX_FILE", "GIT_PREFIX", "GIT_COMMON_DIR")

REVIEW_RULES = (
    "- Find defects. Do not approve.",
    "- Each finding has a file and a line, the failure it causes, and evidence.",
    "- Start no agent.",
    "- Run no mutation test unless the contract asks for one.",
)
PLAN_RULE = "- Risk node: write the checkbox plan under `## Plan` in the node file first."
IMPLEMENT_RULES = (
    "- Check the contract's Premises against the live code first.",
    "- Work test-first. Report the red output, then the green output.",
    "- No stubs, no TODOs, no fake implementations.",
    "- Do not edit graph.md, history.md or backlog.md.",
    "- Change no dependency and no lockfile unless the contract names it.",
    "- Start no agent.",
)
IMPLEMENT_REPORT = (
    "- status",
    "- commits",
    "- the Acceptance output",
    "- each finding with its file and line",
)
FOLLOWUP_RULES = (
    "- Report each finding as closed or not closed.",
    "- A new finding is valid only in code the remediation added.",
    "- Start no agent.",
)

USAGE = """\
run commands (work_graph_run.py; each checks the graph first, takes --dry-run,
and has its own --help; each one that commits pushes the work branch after
its commit unless --no-push is given, and a failed push is not an error):
  start  <graph.md> <id> [--green-at-base "<reason>"]
                         open a ready node: checkout, branch, risk class, red check
  keep   <graph.md> <id> [--review "<one-line result>"]
                         grade the merged tree and land the node, or count a failed attempt
  block  <graph.md> <id> --reason "<text>"
                         set the node BLOCKED; its branch and checkout stay
  reopen <graph.md> <id> --reason "<text>"
                         after a re-plan: a BLOCKED node is IN-PROGRESS again on its kept branch
  log    <graph.md> "<entry>"
                         append a dated Log entry
  need   <graph.md> "<text>"
                         append an entry under `## Needs operator`
  brief  <graph.md> <id> --kind implement|review|followup [--since <sha>] [--findings <file>]
                         print a subagent brief made of pointers
  report <graph.md>      states, closed and blocked nodes, operator entries, backlog, branch and pull request
"""


class Refusal(Exception):
    """The command does not run, or stops. The message is the output line."""

    def __init__(self, message: str, code: int = 1):
        super().__init__(message)
        self.code = code


# --- The citation check (called from work_graph.check) ---------------------------------------


def repo_root(start: Path) -> Path | None:
    """The nearest directory at or above `start` that holds `.git`."""
    for directory in (start, *start.parents):
        if (directory / ".git").exists():
            return directory
    return None


def header_rules(lines: list[str], labels: tuple[str, ...] = CITED_SETTINGS) -> list[tuple[str, str]]:
    """(label, text) of each header line that states a rule: the Workflows,
    Hygiene, Findings and Ledger settings (or the settings `labels` names),
    each with its continuation lines. A setting whose value is empty or —
    states no rule."""
    out: list[tuple[str, list[str]]] = []
    open_item = False
    for raw in lines:
        line = raw.rstrip()
        if line.startswith("## "):
            break
        match = wg.SETTING_RE.match(line)
        if match:
            open_item = match.group(1) in labels
            if open_item:
                out.append((match.group(1), [match.group(2).strip()]))
        elif not line.strip() or line.startswith(("#", "<!--")):
            open_item = False
        elif open_item:
            out[-1][1].append(line.strip())
    return [(label, " ".join(parts).strip()) for label, parts in out if " ".join(parts).strip() not in ("", wg.NONE)]


def section_items(lines: list[str], section: str) -> list[str]:
    """The list items under `## section`, each with its continuation lines."""
    out: list[list[str]] = []
    in_section = open_item = False
    for raw in lines:
        line = raw.rstrip()
        if line.startswith("## "):
            in_section, open_item = line[3:].strip() == section, False
            continue
        if not in_section:
            continue
        match = ITEM_RE.match(line)
        if match:
            out.append([match.group(1).strip()])
            open_item = True
        elif not line.strip():
            open_item = False
        elif open_item:
            out[-1].append(line.strip())
    return [" ".join(parts) for parts in out]


def named_files(text: str, graph) -> list[Path]:
    """The files of the repo that `text` names and that exist. A path is read
    from the repo root, or from the graph's directory."""
    own = graph.root.resolve()
    root = repo_root(own)
    out: list[Path] = []
    if root is None:
        return out
    for token in re.split(r"[\s`]+", text):
        token = token.strip("()[]{}<>,;:'\"“”").rstrip(".")
        token = re.sub(r"(?::\d+(?:-\d+)?|#[^/]*)$", "", token)
        if not token or set(token) <= set("./"):
            continue
        for base in (root, own):
            try:
                path = (base / token).resolve()
                found = path.is_file()
            except (OSError, ValueError):
                continue
            if found and path.is_relative_to(root) and path not in out:
                out.append(path)
    return out


def instruction_file(path: str) -> bool:
    """True when `path` (from the repo root, `/` separators) is an instruction
    file of the project: CLAUDE.md, AGENTS.md, REVIEW.md or CONTRIBUTING* in
    any directory, or a file under .github/, .claude/ or docs/agents/."""
    name = path.rsplit("/", 1)[-1]
    return name in INSTRUCTION_NAMES or name.startswith(INSTRUCTION_PREFIX) or path.startswith(INSTRUCTION_DIRS)


def cites_file(text: str, graph) -> bool:
    """True when `text` names a file that counts as a citation: a file that the
    header's Authority line names, or an instruction file of the project
    outside the graph's own directory. Any other file is not a citation."""
    own = graph.root.resolve()
    root = repo_root(own)
    if root is None:
        return False
    lines = graph.docs.get(wg.GRAPH, [])
    authority = [path for _, value in header_rules(lines, ("Authority",)) for path in named_files(value, graph)]
    for path in named_files(text, graph):
        if path in authority:
            return True
        if not path.is_relative_to(own) and instruction_file(path.relative_to(root).as_posix()):
            return True
    return False


def short(text: str, limit: int = 80) -> str:
    text = " ".join(text.split())
    return text if len(text) <= limit else text[: limit - 1].rstrip("\\") + "…"


def citation_defects(graph) -> list[str]:
    """One line per header rule without a citation. A citation is the path of
    an instruction file of the project or of a file that the Authority line
    names (see cites_file), or a quotation in double quotes together with a
    YYYY-MM-DD date. Session memory is never a citation. Each
    `## Operator decisions` entry has a date and a quotation."""
    lines = graph.docs.get(wg.GRAPH, [])
    rules = header_rules(lines) + [(CONSTRAINTS, text) for text in section_items(lines, CONSTRAINTS)]
    out = []
    for label, text in rules:
        if "session memory" in text.lower():
            out.append(f"{label}: session memory is not a citation: {short(text)}")
        elif not (cites_file(text, graph) or (QUOTE_RE.search(text) and DATED_RE.search(text))):
            out.append(f"{label}: rule without a citation: {short(text)} — cite an instruction file of the "
                       "project (CLAUDE.md, AGENTS.md, REVIEW.md, CONTRIBUTING*, a file under .github/, .claude/ "
                       "or docs/agents/), a file that the Authority line names, or a quotation in double quotes "
                       "with its YYYY-MM-DD date")
    for text in section_items(lines, DECISIONS):
        if not (QUOTE_RE.search(text) and DATED_RE.search(text)):
            out.append(f"{DECISIONS}: entry without a date and a quotation: {short(text)}")
    return out


# --- Git and the repo profile ------------------------------------------------------------------


def clean_env() -> dict[str, str]:
    """The environment without the variables that bind git to another checkout."""
    return {k: v for k, v in os.environ.items() if k not in GIT_LOCAL_ENV}


def git(cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True, errors="replace", env=clean_env())
    if check and done.returncode != 0:
        detail = (done.stderr.strip() or done.stdout.strip()).splitlines()
        raise Refusal(f"git {' '.join(args)} failed: {detail[-1] if detail else 'exit ' + str(done.returncode)}")
    return done


def git_out(cwd: Path, *args: str) -> str:
    return git(cwd, *args).stdout.strip()


def git_ok(cwd: Path, *args: str) -> bool:
    return git(cwd, *args, check=False).returncode == 0


def why(done: subprocess.CompletedProcess) -> str:
    """The last output line of a git command that failed."""
    detail = (done.stderr.strip() or done.stdout.strip()).splitlines()
    return detail[-1].strip() if detail else f"exit {done.returncode}"


@dataclass
class Context:
    graph: object
    top: Path  # the checkout that holds the graph
    work: str  # the work branch: the current branch of that checkout
    dir: str  # the graph's directory, from `top`, with `/` separators
    dry: bool

    def rel(self, name: str) -> str:
        """The path of a graph file, from the repo root."""
        return name if self.dir == "." else f"{self.dir}/{name}"

    def node_branch(self, node_id: str) -> str:
        return f"{self.work}--{node_id}"


def context(graph, dry: bool) -> Context:
    root = graph.root.resolve()
    found = git(root, "rev-parse", "--show-toplevel", check=False)
    if found.returncode != 0:
        raise Refusal(f"{graph.path}: not in a git repository")
    top = Path(found.stdout.strip()).resolve()
    work = git_out(top, "branch", "--show-current")
    if not work:
        raise Refusal(f"{top}: no current branch (detached HEAD); switch to the work branch")
    remote_head.cache_clear()  # one command asks the remote at most once
    return Context(graph, top, work, root.relative_to(top).as_posix(), dry)


def profile(top: Path) -> dict[str, str]:
    lines = wg.read_lines(top / PROFILE_FILE) or []
    out = {m.group(1): m.group(3).strip() for m in map(PROFILE_RE.match, lines) if m}
    pattern = out.get("test-count")
    if pattern is not None:
        try:
            groups = re.compile(pattern).groups
        except re.error as err:
            raise Refusal(f"{PROFILE_FILE}: test-count is not a regex ({err})") from err
        if groups != 1:
            raise Refusal(f"{PROFILE_FILE}: test-count needs one capture group, found {groups}")
    return out


@functools.lru_cache(maxsize=None)
def remote_head(top: Path) -> str:
    """The name of the branch that HEAD of the remote `origin` names, asked
    from the remote. "" when there is no origin, the remote does not answer in
    time, or the question fails: a failure is never an error."""
    if not git_ok(top, "remote", "get-url", "origin"):
        return ""
    try:
        done = subprocess.run(["git", "ls-remote", "--symref", "origin", "HEAD"], cwd=top, capture_output=True,
                              text=True, errors="replace", stdin=subprocess.DEVNULL, timeout=REMOTE_HEAD_TIMEOUT,
                              env={**clean_env(), "GIT_TERMINAL_PROMPT": "0"})
    except (OSError, subprocess.SubprocessError):
        return ""
    if done.returncode != 0:
        return ""
    for line in done.stdout.splitlines():
        found = re.match(r"ref:\s+refs/heads/(\S+)\s+HEAD$", line)
        if found:
            return found.group(1)
    return ""


def default_name(top: Path) -> str:
    """The name of the default branch of `origin`: the branch that origin/HEAD
    names; when origin/HEAD is not set in this repository, the branch that the
    remote names. "" when neither answers."""
    head = git(top, "symbolic-ref", "--quiet", "--short", "refs/remotes/origin/HEAD", check=False)
    name = head.stdout.strip().removeprefix("origin/") if head.returncode == 0 else ""
    return name or remote_head(top)


def default_ref(top: Path) -> str | None:
    """The default branch of `origin` as a remote-tracking ref, or None."""
    name = default_name(top)
    for ref in ((f"origin/{name}",) if name else ()) + tuple(f"origin/{fallback}" for fallback in DEFAULT_NAMES):
        if git_ok(top, "rev-parse", "--verify", "--quiet", f"refs/remotes/{ref}"):
            return ref
    return None


def default_branches(top: Path) -> tuple[str, ...]:
    """The name of the default branch of the repository: the branch that
    origin/HEAD names, else the branch that the remote names. When neither
    answers, `main` and `master`."""
    name = default_name(top)
    return (name,) if name else DEFAULT_NAMES


def refuse_default_branch(ctx: Context) -> None:
    """start and keep run on a work branch, never on the default branch."""
    if ctx.work in default_branches(ctx.top):
        raise Refusal(f"{ctx.work} is the default branch of the repository; create a work branch first")


def risk_globs(top: Path) -> list[str]:
    """The risk list: the globs of the file in the working tree and of the file
    on the default branch of origin. A branch cannot shorten the list."""
    texts = []
    local = top / RISK_FILE
    if local.is_file():
        texts.append(local.read_text(encoding="utf-8"))
    ref = default_ref(top)
    if ref:
        shown = git(top, "show", f"{ref}:{RISK_FILE}", check=False)
        if shown.returncode == 0:
            texts.append(shown.stdout)
    globs: list[str] = []
    for text in texts:
        for line in text.splitlines():
            for glob in line.split("#", 1)[0].split():
                glob = glob.removeprefix("./").lstrip("/")
                if glob and glob not in globs:
                    globs.append(glob)
    return globs


def glob_regex(glob: str) -> re.Pattern:
    """A glob over a path from the repo root: `**/` is any number of
    directories, `**` any text, `*` and `?` stay inside one path segment, and a
    glob that ends in `/` covers everything under that directory."""
    out, i = [], 0
    while i < len(glob):
        if glob.startswith("**/", i):
            out.append("(?:.*/)?")
            i += 3
        elif glob.startswith("**", i):
            out.append(".*")
            i += 2
        elif glob[i] == "*":
            out.append("[^/]*")
            i += 1
        elif glob[i] == "?":
            out.append("[^/]")
            i += 1
        else:
            out.append(re.escape(glob[i]))
            i += 1
    if glob.endswith("/"):
        out.append(".*")
    return re.compile("".join(out))


def risky(paths, globs: list[str]) -> list[str]:
    """The paths a risk glob covers. A path that ends in `/` is a directory (a
    contract's Files may name one): it is covered when a glob can match a file
    under it."""
    hits = []
    for path in sorted(set(paths)):
        for glob in globs:
            prefix = re.split(r"[*?]", glob, maxsplit=1)[0]
            if glob_regex(glob).fullmatch(path) or (
                    path.endswith("/") and (prefix.startswith(path) or path.startswith(prefix))):
                hits.append(path)
                break
    return hits


def run_check(command: str, cwd: Path) -> tuple[int, str]:
    done = subprocess.run(command, shell=True, cwd=cwd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT,
                          text=True, errors="replace", env=clean_env())
    return done.returncode, done.stdout


def executed_tests(prof: dict[str, str], output: str) -> int | None:
    """The number of executed tests in a check's output; None when the profile
    sets no test-count."""
    pattern = prof.get("test-count")
    if pattern is None:
        return None
    return sum(int(m.group(1)) for m in re.finditer(pattern, output, re.MULTILINE)
               if m.group(1) and m.group(1).isdigit())


def acceptance_command(graph, node_id: str) -> tuple[str, str]:
    """(the Acceptance line, its command) from the node's contract."""
    fields = wg.contract(graph, node_id) or {}
    line = fields.get("Acceptance", "")
    match = wg.TICKED_RE.search(line)
    if not match:
        raise Refusal(f"{node_id}: the contract has no Acceptance command")
    return line, match.group(1)


def tail(output: str, count: int = 15) -> None:
    for line in output.rstrip().splitlines()[-count:]:
        print(f"  {line}")


# --- Edits of graph.md ---------------------------------------------------------------------------


def today() -> str:
    return dt.date.today().isoformat()


def cell(text: str) -> str:
    """Text made safe for one table cell: one line, `|` escaped."""
    return " ".join(text.split()).replace("\\|", "|").replace("|", "\\|")


def find_row(graph, node_id: str):
    for row in graph.rows:
        if row.id == node_id:
            return row
    raise Refusal(f"{node_id}: no such node in {graph.path.name}")


def row_line(line: str, state: str | None, refs: str | None) -> str:
    cells = wg.split_cells(line)
    if state is not None:
        cells[3] = state
    if refs is not None:
        cells[5] = refs
    new = wg.normal(cells)
    if len(new) > wg.ROW_CAP:
        raise Refusal(f"{cells[0]}: the row would exceed {wg.ROW_CAP} characters ({len(new)}); shorten the text")
    return new


def log_line(entry: str, fit: bool = False) -> str:
    """A Log row dated today. An entry over the cap is refused; with `fit`, it
    is cut to the cap (entries this tool writes about a failure)."""
    text = cell(entry)
    over = len(wg.normal([today(), text])) - wg.LOG_ENTRY_CAP
    if over > 0:
        if not fit:
            raise Refusal(f"the Log entry exceeds {wg.LOG_ENTRY_CAP} characters ({wg.LOG_ENTRY_CAP + over}); "
                          "move detail to the node file or the commit message")
        text = text[: len(text) - over - 1].rstrip("\\") + "…"
    return wg.normal([today(), text])


def add_log(lines: list[str], row: str) -> None:
    wg.insert_table_lines(lines, "Log", wg.LOG_HEADER, [row])


def add_need(lines: list[str], item: str) -> None:
    """Append `item` under `## Needs operator`; the section is created before
    the Log when it is absent."""
    heads = {line.rstrip()[3:].strip(): i for i, line in enumerate(lines) if line.startswith("## ")}
    if NEEDS not in heads:
        at = heads.get("Log", len(lines))
        block = [f"## {NEEDS}", "", item, ""]
        if at == len(lines):
            block = ([""] if lines and lines[-1].strip() else []) + block[:-1]
        lines[at:at] = block
        return
    head = heads[NEEDS]
    end = next((i for i in range(head + 1, len(lines)) if lines[i].startswith("## ")), len(lines))
    last = max(i for i in range(head, end) if lines[i].strip())
    lines[last + 1:last + 1] = [item] if last > head else ["", item]


def save(ctx: Context, lines: list[str], message: str, paths: list[str] | None = None) -> str:
    """Write graph.md and commit the graph files, and only them, as one commit
    on the work branch. Returns the short id of the commit."""
    wg.write_docs(ctx.graph, {wg.GRAPH: lines})
    paths = paths or [ctx.rel(wg.GRAPH)]
    git(ctx.top, "add", "--", *paths)
    git(ctx.top, "commit", "-q", "-m", message, "--only", "--", *paths)
    if wg.old_log_dates(wg.load(ctx.graph.path)):
        print(f"note: the Log now holds entries older than {wg.LOG_WINDOW_DAYS} days; run archive and commit it")
    return git_out(ctx.top, "rev-parse", "--short", "HEAD")


def graph_changes(ctx: Context) -> list[str]:
    """The graph files with uncommitted changes: graph.md, history.md,
    backlog.md and the findings evidence the archive pass writes."""
    listed = git(ctx.top, "status", "--porcelain", "-z", "--untracked-files=all", "--", ctx.dir).stdout
    prefix = "" if ctx.dir == "." else ctx.dir + "/"
    out = []
    for entry in listed.split("\0"):
        path = entry[3:]
        name = path[len(prefix):] if path.startswith(prefix) else None
        if name and (name in GRAPH_FILES or name.startswith("findings/")):
            out.append(path)
    return sorted(out)


def planned(actions: list[str]) -> int:
    for action in actions:
        print(f"would: {action}")
    return 0


# --- Commands ------------------------------------------------------------------------------------


def cmd_start(ctx: Context, args) -> int:
    graph, node_id = ctx.graph, args.id
    refuse_default_branch(ctx)
    row = find_row(graph, node_id)
    ready = wg.ready_set(graph)
    if node_id not in ready:
        raise Refusal(f"{node_id} is not in the ready set (state {row.state}; ready: {', '.join(ready) or wg.NONE})")
    setting = graph.run().get("worktrees")
    if not setting:
        raise Refusal("Run: no worktrees=<dir> setting; start needs it")
    wt_ref = f"{setting.rstrip('/')}/{node_id}"
    wt = ctx.top / wt_ref
    branch = ctx.node_branch(node_id)
    if wt.exists():
        raise Refusal(f"{node_id}: {wt_ref} exists already")
    if git_ok(ctx.top, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"):
        raise Refusal(f"{node_id}: the branch {branch} exists already")
    _, command = acceptance_command(graph, node_id)
    prof = profile(ctx.top)
    hits = risky(wg.files_of(graph, node_id), risk_globs(ctx.top))
    risk = "yes" if hits else "no"
    refs = f"wt {wt_ref}; risk={risk}; attempts=0"
    lines = list(graph.docs[wg.GRAPH])
    lines[row.index] = row_line(lines[row.index], "IN-PROGRESS", refs)
    green_log = None
    if args.green_at_base is not None:
        if not args.green_at_base.strip():
            raise Refusal("--green-at-base needs a reason")
        green_log = log_line(f"{node_id}: green at base: {args.green_at_base}")
    if ctx.dry:
        print(f"risk: {risk}" + (f" ({', '.join(hits)})" if hits else ""))
        return planned([
            f"git worktree add -b {branch} {wt_ref} {ctx.work}",
            f"run `{command}` in {wt_ref}; it must be red (non-zero exit"
            + (", or 0 executed tests" if "test-count" in prof else "") + ") unless --green-at-base is given",
            f"set {node_id} IN-PROGRESS with Refs `{refs}`",
            f"commit {ctx.rel(wg.GRAPH)} on {ctx.work}: work({node_id}): start",
            push_plan(ctx, args.no_push),
        ])
    original = graph.path.read_bytes()
    git(ctx.top, "worktree", "add", "-q", "-b", branch, str(wt), ctx.work)
    try:
        code, output = run_check(command, wt)
        count = executed_tests(prof, output)
        green = code == 0 and count != 0
        if green and green_log is None:
            raise Refusal(
                f"{node_id}: Acceptance `{command}` is green at start"
                + (f" ({count} tests)" if count is not None else "")
                + ": the check grades nothing. Change the contract, or give --green-at-base \"<reason>\".")
        if green:
            add_log(lines, green_log)
        commit = save(ctx, lines, f"work({node_id}): start")
    except BaseException:
        # Undo the start: the new branch holds no commit of its own.
        if graph.path.read_bytes() != original:
            graph.path.write_bytes(original)
            git(ctx.top, "reset", "-q", "--", ctx.rel(wg.GRAPH), check=False)
        git(ctx.top, "worktree", "remove", "--force", str(wt), check=False)
        git(ctx.top, "branch", "-D", branch, check=False)
        raise
    # The node checkout starts at the start commit: it reads its own row as IN-PROGRESS.
    git(wt, "merge", "-q", "--ff-only", ctx.work, check=False)
    pushed = push(ctx, args.no_push)
    print(f"node: {node_id}")
    print(f"branch: {branch}")
    print(f"worktree: {wt_ref}")
    print(f"risk: {risk}")
    if hits:
        print(f"risk paths: {', '.join(hits)}")
    print("acceptance: " + ("green at base" if green else "red"))
    print(f"exit: {code}")
    if count is not None:
        print(f"tests: {count}")
    print(f"commit: {commit}")
    print(f"push: {pushed}")
    return 0


def fail_attempt(ctx: Context, node_id: str, failure: str, output: str = "", no_push: bool = False) -> int:
    """Count a failed attempt in Refs, commit it and push the work branch. The
    third one sets the node BLOCKED, with a Log entry; the branch and the
    checkout stay."""
    ctx.graph = graph = wg.load(ctx.graph.path)
    row = find_row(graph, node_id)
    found = ATTEMPTS_RE.search(row.refs)
    count = (int(found.group(1)) if found else 0) + 1
    refs = ATTEMPTS_RE.sub(f"attempts={count}", row.refs) if found else f"{row.refs}; attempts={count}"
    blocked = count >= ATTEMPT_CAP
    lines = list(graph.docs[wg.GRAPH])
    state = None
    if blocked:
        state = f"BLOCKED({count} attempts: {short(cell(failure))})"
        match = WT_RE.search(row.refs)
        add_log(lines, log_line(
            f"{node_id}: BLOCKED after {count} attempts: {failure}; branch {ctx.node_branch(node_id)} and "
            f"checkout {match.group(1).strip() if match else '?'} kept; split or re-plan", fit=True))
    lines[row.index] = row_line(lines[row.index], state, refs)
    save(ctx, lines, f"work({node_id}): attempt {count} failed")
    pushed = push(ctx, no_push)
    if output:
        tail(output)
    print(f"{node_id}: attempt {count} failed: {failure}")
    if blocked:
        print(f"{node_id}: {state}; the branch and the checkout are kept; split the node or re-plan it, "
              "then run reopen")
    print(f"push: {pushed}")
    return 3 if blocked else 1


def push_target(ctx: Context) -> tuple[str, str] | None:
    """(remote, branch) the work branch is pushed to: its upstream, else the
    branch of the same name on origin. An upstream that is a default branch
    (the work branch tracks `origin/main`) is not a push target: the branch of
    the same name on origin is. None without a target."""
    remote = git(ctx.top, "config", "--get", f"branch.{ctx.work}.remote", check=False).stdout.strip()
    merge = git(ctx.top, "config", "--get", f"branch.{ctx.work}.merge", check=False).stdout.strip()
    target = merge.removeprefix("refs/heads/")
    if remote and remote != "." and merge and target not in default_branches(ctx.top):
        return remote, target
    if git_ok(ctx.top, "remote", "get-url", "origin"):
        return "origin", ctx.work
    return None


def push(ctx: Context, skip: bool) -> str:
    """Push the work branch and return the result line. A push that fails or is
    rejected is a `FAILED <reason>` line, never an error: the commit is made,
    and a later push carries it. No command pushes to the default branch."""
    if skip:
        return "skipped (--no-push)"
    if ctx.work in default_branches(ctx.top):
        return f"skipped ({ctx.work} is the default branch; no command pushes to it)"
    found = push_target(ctx)
    if found is None:
        return "skipped (no upstream and no remote origin)"
    remote, target = found
    done = git(ctx.top, "push", "-q", remote, f"{ctx.work}:refs/heads/{target}", check=False)
    if done.returncode != 0:
        return f"FAILED to {remote} {target}: {why(done)}"
    return f"{remote} {target}"


def push_plan(ctx: Context, skip: bool) -> str:
    """The push, as a --dry-run action line."""
    return "skip the push (--no-push)" if skip else f"push {ctx.work} to its upstream, else to origin"


def graph_files(ctx: Context) -> dict[Path, bytes]:
    """The content of each graph file on disk: graph.md, history.md, backlog.md
    and the findings evidence."""
    base = ctx.top / ctx.dir
    paths = [base / name for name in GRAPH_FILES]
    if (base / "findings").is_dir():
        paths += sorted((base / "findings").rglob("*"))
    return {path: path.read_bytes() for path in paths if path.is_file()}


def undo_keep(ctx: Context, sha: str, files: dict[Path, bytes]) -> str | None:
    """Put back the state before keep moved the work branch: unstage the graph
    files, move the work branch back to `sha`, and write the graph files as
    they were. The node branch holds every commit: nothing is lost. Returns
    None, or why the work branch did not move back."""
    prefix = "" if ctx.dir == "." else ctx.dir + "/"
    staged = [name for name in git(ctx.top, "diff", "--cached", "--name-only", "--", ctx.dir, check=False)
              .stdout.splitlines()
              if name.startswith(prefix) and (name[len(prefix):] in GRAPH_FILES
                                              or name[len(prefix):].startswith("findings/"))]
    if staged:
        git(ctx.top, "reset", "-q", "--", *staged, check=False)
    # --keep moves the branch and the files the node changed; it leaves the graph files as they are.
    moved = git(ctx.top, "reset", "-q", "--keep", sha, check=False)
    for path in graph_files(ctx):
        if path not in files:
            path.unlink()
    for path, content in files.items():
        if not path.is_file() or path.read_bytes() != content:
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_bytes(content)
    return None if moved.returncode == 0 else why(moved)


def cmd_keep(ctx: Context, args) -> int:
    graph, node_id = ctx.graph, args.id
    refuse_default_branch(ctx)
    row = find_row(graph, node_id)
    if row.state != "IN-PROGRESS":
        raise Refusal(f"{node_id} is {row.state}, not IN-PROGRESS")
    match = WT_RE.search(row.refs)
    if not match:
        raise Refusal(f"{node_id}: Refs names no `wt <path>`; open the node with start")
    wt_ref = match.group(1).strip()
    wt = ctx.top / wt_ref
    branch = ctx.node_branch(node_id)
    if not wt.is_dir():
        raise Refusal(f"{node_id}: the checkout {wt_ref} does not exist")
    current = git_out(wt, "branch", "--show-current")
    if current != branch:
        raise Refusal(f"{node_id}: the checkout {wt_ref} is on {current or 'a detached HEAD'}, not on {branch}")
    if git_out(wt, "status", "--porcelain"):
        raise Refusal(f"{node_id}: the checkout {wt_ref} is dirty; commit the work, then keep")
    names = git_out(wt, "diff", "--name-only", f"{ctx.work}...{branch}").splitlines()
    touched = sorted(set(names) & {ctx.rel(name) for name in GRAPH_FILES})
    if touched:
        raise Refusal(f"{node_id}: the node branch changes {', '.join(touched)}; "
                      "graph files change only on the work branch")
    hits = risky(names, risk_globs(ctx.top))
    risk = "yes" if hits or "risk=yes" in row.refs else "no"
    review = cell(args.review) if args.review is not None else ""
    if risk == "yes" and not review:
        cause = f"{node_id} changes {', '.join(hits)}" if hits else f"{node_id} has risk=yes from its Files"
        raise Refusal(f"risk path: one node review is required ({cause}); give --review \"<one-line result>\"")
    _, command = acceptance_command(graph, node_id)
    prof = profile(ctx.top)
    keep_check = prof.get("keep-check")
    tests = " 999999 tests" if "test-count" in prof else ""
    row_line(graph.docs[wg.GRAPH][row.index], "DONE",
             f"{'0' * 12}; acceptance pass{tests}" + (f"; review: {review}" if review else ""))
    if ctx.dry:
        print(f"risk: {risk}" + (f" ({', '.join(hits)})" if hits else ""))
        return planned([
            f"git merge {ctx.work} into {branch} in {wt_ref} (a conflict is a failed attempt)",
            f"run `{command}` in {wt_ref}; it must exit 0"
            + (" and execute at least 1 test" if "test-count" in prof else ""),
            *([f"run `{keep_check}` in {wt_ref}; it must exit 0"] if keep_check else []),
            f"git merge --ff-only {branch} on {ctx.work}",
            f"set {node_id} DONE, run the archive pass, commit the graph files: work({node_id}): keep",
            push_plan(ctx, args.no_push),
            f"git worktree remove {wt_ref}; git branch -d {branch}",
        ])

    merged = git(wt, "merge", "--no-edit", "-q", ctx.work, check=False)
    if merged.returncode != 0:
        if not git_ok(wt, "rev-parse", "--verify", "--quiet", "MERGE_HEAD"):
            raise Refusal(f"{node_id}: git merge {ctx.work} failed: {why(merged)}")
        conflicts = git_out(wt, "diff", "--name-only", "--diff-filter=U").split()
        git(wt, "merge", "--abort")
        return fail_attempt(ctx, node_id, f"merge conflict with {ctx.work} in {', '.join(conflicts) or '?'}",
                            no_push=args.no_push)
    code, output = run_check(command, wt)
    count = executed_tests(prof, output)
    if code != 0:
        return fail_attempt(ctx, node_id, f"acceptance exit {code}", output, args.no_push)
    if count == 0:
        return fail_attempt(ctx, node_id, "acceptance executed 0 tests", output, args.no_push)
    if keep_check:
        code, output = run_check(keep_check, wt)
        if code != 0:
            return fail_attempt(ctx, node_id, f"keep-check exit {code}", output, args.no_push)

    # From the fast-forward to the graph commit, keep is one step: a failure puts the state back.
    before, files = git_out(ctx.top, "rev-parse", ctx.work), graph_files(ctx)
    moves: list[str] = []
    notes: list[str] = []
    try:
        git(ctx.top, "merge", "-q", "--ff-only", branch)
        sha = git_out(ctx.top, "rev-parse", "--short", branch)
        ctx.graph = graph = wg.load(graph.path)
        row = find_row(graph, node_id)
        refs = (f"{sha}; acceptance pass" + (f" {count} tests" if count is not None else "")
                + (f"; review: {review}" if review else ""))
        lines = list(graph.docs[wg.GRAPH])
        lines[row.index] = row_line(lines[row.index], "DONE", refs)
        wg.write_docs(graph, {wg.GRAPH: lines})
        try:
            moves = wg.archive(wg.load(graph.path))
        except ValueError as err:
            notes.append(f"archive: refused ({str(err).splitlines()[0]}); run archive when it is fixed")
        ctx.graph = wg.load(graph.path)
        commit = save(ctx, ctx.graph.docs[wg.GRAPH], f"work({node_id}): keep", graph_changes(ctx))
    except BaseException as err:
        stuck = undo_keep(ctx, before, files)
        ctx.graph = wg.load(graph.path)
        if not isinstance(err, Exception):
            raise
        state = (f"the work branch {ctx.work} is back at {before[:12]}" if stuck is None
                 else f"the work branch {ctx.work} did not move back to {before[:12]} ({stuck})")
        raise Refusal(f"{node_id}: keep failed after the fast-forward: {err}\n"
                      f"{node_id}: {state}; the graph files are as they were; the checkout {wt_ref} and the branch "
                      f"{branch} are kept with every commit; no attempt is counted. Correct the cause and run keep "
                      "again.") from err
    for note in notes:
        print(note)
    pushed = push(ctx, args.no_push)
    removal = git(ctx.top, "worktree", "remove", "--force", str(wt), check=False)
    deletion = git(ctx.top, "branch", "-d", branch, check=False) if removal.returncode == 0 else None
    print(f"node: {node_id}")
    print("state: DONE")
    print(f"commit: {sha}")
    print(f"refs: {refs}")
    print(f"risk: {risk}")
    for move in moves:
        print(f"archive: {move}")
    print(f"graph commit: {commit}")
    print(f"push: {pushed}")
    if removal.returncode != 0:
        print(f"not removed: {wt_ref} and {branch} ({why(removal)}); the node is DONE; remove them by hand")
    elif deletion.returncode != 0:
        print(f"removed: {wt_ref}")
        print(f"not removed: {branch} ({why(deletion)}); the node is DONE; delete the branch by hand")
    else:
        print(f"removed: {wt_ref}, {branch}")
    return 0


def cmd_block(ctx: Context, args) -> int:
    graph, node_id = ctx.graph, args.id
    row = find_row(graph, node_id)
    if row.closed:
        raise Refusal(f"{node_id} is {row.state.split('(')[0]}; only an open node can be blocked")
    reason = cell(args.reason)
    if not reason:
        raise Refusal("--reason needs a text")
    lines = list(graph.docs[wg.GRAPH])
    lines[row.index] = row_line(lines[row.index], f"BLOCKED({reason})", None)
    add_log(lines, log_line(f"{node_id}: BLOCKED: {reason}"))
    if ctx.dry:
        return planned([f"set {node_id} BLOCKED({reason})", f"append the Log entry `{node_id}: BLOCKED: {reason}`",
                        f"commit {ctx.rel(wg.GRAPH)} on {ctx.work}: work({node_id}): block",
                        push_plan(ctx, args.no_push)])
    commit = save(ctx, lines, f"work({node_id}): block")
    pushed = push(ctx, args.no_push)
    print(f"node: {node_id}")
    print(f"state: BLOCKED({reason})")
    print(f"commit: {commit}")
    print(f"push: {pushed}")
    return 0


def reopen_unstarted(ctx: Context, row, reason: str, no_push: bool) -> int:
    """reopen for a node that was blocked before start: it has no branch and no
    checkout to continue on, so it is TODO again and `start` runs it."""
    node_id = row.id
    lines = list(ctx.graph.docs[wg.GRAPH])
    lines[row.index] = row_line(lines[row.index], "TODO", wg.NONE)
    entry = f"{node_id} re-planned: {reason}"
    add_log(lines, log_line(entry))
    if ctx.dry:
        return planned([
            f"set {node_id} TODO with Refs `{wg.NONE}`",
            f"append the Log entry `{entry}`",
            f"commit {ctx.rel(wg.GRAPH)} on {ctx.work}: work({node_id}): reopen",
            push_plan(ctx, no_push),
        ])
    commit = save(ctx, lines, f"work({node_id}): reopen")
    pushed = push(ctx, no_push)
    print(f"node: {node_id}")
    print("state: TODO")
    print(f"refs: {wg.NONE}")
    print(f"log: {entry}")
    print(f"commit: {commit}")
    print(f"push: {pushed}")
    return 0


def cmd_reopen(ctx: Context, args) -> int:
    """After a re-plan: a BLOCKED node is IN-PROGRESS again on its kept branch
    and checkout, with the attempt count at 0. Nothing is deleted. A node that
    was blocked before start has no branch: it is TODO again, with empty Refs."""
    graph, node_id = ctx.graph, args.id
    row = find_row(graph, node_id)
    if not row.state.startswith("BLOCKED("):
        raise Refusal(f"{node_id} is {row.state.split('(')[0]}, not BLOCKED; reopen is for a BLOCKED node")
    reason = cell(args.reason)
    if not reason:
        raise Refusal("--reason needs a text")
    branch = ctx.node_branch(node_id)
    if not git_ok(ctx.top, "rev-parse", "--verify", "--quiet", f"refs/heads/{branch}"):
        return reopen_unstarted(ctx, row, reason, args.no_push)
    match = WT_RE.search(row.refs)
    if match:
        wt_ref = match.group(1).strip()
    else:
        setting = graph.run().get("worktrees")
        if not setting:
            raise Refusal(f"{node_id}: Refs names no `wt <path>` and Run has no worktrees=<dir> setting")
        wt_ref = f"{setting.rstrip('/')}/{node_id}"
    wt = ctx.top / wt_ref
    present = wt.is_dir()
    if present:
        current = git(wt, "branch", "--show-current", check=False).stdout.strip()
        if current != branch:
            raise Refusal(f"{node_id}: the checkout {wt_ref} is on {current or 'a detached HEAD'}, not on {branch}")
    elif wt.exists():
        raise Refusal(f"{node_id}: {wt_ref} exists and is not a directory")
    if ATTEMPTS_RE.search(row.refs):
        refs = ATTEMPTS_RE.sub("attempts=0", row.refs)
    else:
        refs = "; ".join(part for part in ("" if row.refs == wg.NONE else row.refs, "attempts=0") if part)
    if not match:
        refs = f"wt {wt_ref}; {refs}"
    lines = list(graph.docs[wg.GRAPH])
    lines[row.index] = row_line(lines[row.index], "IN-PROGRESS", refs)
    entry = f"{node_id} re-planned: {reason}"
    add_log(lines, log_line(entry))
    if ctx.dry:
        return planned([
            *([] if present else [f"git worktree add {wt_ref} {branch}"]),
            f"set {node_id} IN-PROGRESS with Refs `{refs}`",
            f"append the Log entry `{entry}`",
            f"commit {ctx.rel(wg.GRAPH)} on {ctx.work}: work({node_id}): reopen",
            push_plan(ctx, args.no_push),
        ])
    if not present:
        # A checkout deleted by hand leaves its registration: clear it, then add the checkout again.
        git(ctx.top, "worktree", "prune", check=False)
        git(ctx.top, "worktree", "add", "-q", str(wt), branch)
    commit = save(ctx, lines, f"work({node_id}): reopen")
    pushed = push(ctx, args.no_push)
    print(f"node: {node_id}")
    print("state: IN-PROGRESS")
    print(f"branch: {branch}")
    print(f"worktree: {wt_ref}" + ("" if present else f" (recreated from {branch})"))
    print(f"refs: {refs}")
    print(f"log: {entry}")
    print(f"commit: {commit}")
    print(f"push: {pushed}")
    return 0


def cmd_log(ctx: Context, args) -> int:
    if not args.entry.strip():
        raise Refusal("log needs an entry")
    row = log_line(args.entry)
    lines = list(ctx.graph.docs[wg.GRAPH])
    add_log(lines, row)
    if ctx.dry:
        return planned([f"append the Log row `{row}`", f"commit {ctx.rel(wg.GRAPH)} on {ctx.work}: work: log",
                        push_plan(ctx, args.no_push)])
    commit = save(ctx, lines, "work: log")
    pushed = push(ctx, args.no_push)
    print(f"log: {row}")
    print(f"commit: {commit}")
    print(f"push: {pushed}")
    return 0


def cmd_need(ctx: Context, args) -> int:
    text = " ".join(args.text.split())
    if not text:
        raise Refusal("need needs a text")
    item = f"- {today()} {text}"
    lines = list(ctx.graph.docs[wg.GRAPH])
    add_need(lines, item)
    if ctx.dry:
        return planned([f"append `{item}` under `## {NEEDS}`",
                        f"commit {ctx.rel(wg.GRAPH)} on {ctx.work}: work: need", push_plan(ctx, args.no_push)])
    commit = save(ctx, lines, "work: need")
    pushed = push(ctx, args.no_push)
    print(f"need: {item[2:]}")
    print(f"commit: {commit}")
    print(f"push: {pushed}")
    return 0


def cmd_brief(ctx: Context, args) -> int:
    graph, node_id = ctx.graph, args.id
    row = find_row(graph, node_id)
    findings = None
    if args.kind == "followup":
        if not args.since or not args.findings:
            raise Refusal("brief: followup needs --since <sha> and --findings <file>")
        if not Path(args.findings).is_file():
            raise Refusal(f"brief: {args.findings}: not found")
        findings = Path(args.findings).read_text(encoding="utf-8")
    fields = wg.contract(graph, node_id)
    if fields is None:
        raise Refusal(f"{node_id}: no contract file {ctx.rel('nodes/' + node_id + '.md')}")
    match = WT_RE.search(row.refs)
    wt = ctx.top / match.group(1).strip() if match else None
    if wt is not None and wt.is_dir():
        checkout, branch = wt, ctx.node_branch(node_id)
    elif row.state in ("TODO", "PLANNED"):
        checkout, branch = None, None
    else:
        checkout, branch = ctx.top, ctx.work
    if args.since and not git_ok(checkout or ctx.top, "rev-parse", "--verify", "--quiet", f"{args.since}^{{commit}}"):
        raise Refusal(f"brief: --since {args.since} is not a commit")
    prof = profile(ctx.top)
    print(f"brief: {args.kind} {node_id} — {row.node}")
    print(f"repo: {ctx.top}")
    print(f"node: {ctx.rel('nodes/' + node_id + '.md')}")
    print(f"graph: {ctx.rel(wg.GRAPH)} (read the header)")
    producers: list[str] = []
    for _, producer in wg.consumed_items(fields.get("Consumes", wg.NONE))[0]:
        if producer not in producers:
            producers.append(producer)
    for producer in producers:
        print(f"consumes from {producer}: {ctx.rel('nodes/' + producer + '.md')}")
    if checkout is None:
        print(f"checkout: not started (run start {node_id})")
    else:
        print(f"checkout: {checkout}")
        print(f"branch: {branch}")
    if (ctx.top / REVIEW_FILE).is_file():
        print(f"review rules: {REVIEW_FILE}")
    print(f"acceptance: {fields.get('Acceptance', wg.NONE)}")
    if prof.get("keep-check"):
        print(f"keep-check: `{prof['keep-check']}`")
    if args.kind == "implement":
        found = re.search(r"risk=(yes|no)", row.refs)
        risk = found.group(1) if found else (
            "yes" if risky(wg.files_of(graph, node_id), risk_globs(ctx.top)) else "no")
        print(f"risk: {risk}")
        print("rules:")
        for line in ((PLAN_RULE,) if risk == "yes" else ()) + IMPLEMENT_RULES:
            print(line)
        print("report:")
        for line in IMPLEMENT_REPORT:
            print(line)
    if args.kind == "review":
        print("rules:")
        for line in REVIEW_RULES:
            print(line)
    if args.kind == "followup":
        print(f"findings ({args.findings}):")
        print(findings.rstrip("\n"))
        where = f"-C {checkout} " if checkout else ""
        print(f"diff: git {where}diff {args.since}..HEAD")
        print("rules:")
        for line in FOLLOWUP_RULES:
            print(line)
    return 0


def pushed_state(ctx: Context) -> str:
    upstream = git(ctx.top, "rev-parse", "--abbrev-ref", "--symbolic-full-name", f"{ctx.work}@{{upstream}}",
                   check=False)
    if upstream.returncode == 0 and upstream.stdout.strip():
        ref = upstream.stdout.strip()
    elif git_ok(ctx.top, "rev-parse", "--verify", "--quiet", f"refs/remotes/origin/{ctx.work}"):
        ref = f"origin/{ctx.work}"
    else:
        return "no (no upstream and no origin branch)"
    ahead = int(git_out(ctx.top, "rev-list", "--count", f"{ref}..{ctx.work}"))
    return f"yes ({ref})" if ahead == 0 else f"no ({ahead} ahead of {ref})"


def reviewed_state(ctx: Context) -> str:
    """The head the last `completion review: <sha>` Log entry names, and whether
    it is HEAD of the work branch."""
    shas = [m.group(1) for _, event in ctx.graph.log for m in [REVIEWED_RE.search(event)] if m]
    if not shas:
        return "none"
    sha = shas[-1]
    full = git(ctx.top, "rev-parse", "--verify", "--quiet", f"{sha}^{{commit}}", check=False)
    if full.returncode != 0:
        return f"{sha} (not a commit of this repo)"
    reviewed, head = full.stdout.strip(), git_out(ctx.top, "rev-parse", ctx.work)
    if reviewed == head:
        return f"{sha} (HEAD)"
    count = int(git_out(ctx.top, "rev-list", "--count", f"{reviewed}..{ctx.work}"))
    names = git_out(ctx.top, "diff", "--name-only", reviewed, ctx.work).splitlines()
    prefix = "" if ctx.dir == "." else ctx.dir + "/"
    only_graph = bool(names) and all(name.startswith(prefix) for name in names)
    since = f"{count} commit{'' if count == 1 else 's'} since"
    return (f"{sha} (not HEAD {head[:len(sha)]}; {since}, "
            + ("graph files only" if only_graph else "files outside the graph changed") + ")")


def branch_link(ctx: Context) -> str | None:
    """The web address of the work branch when the origin URL is a GitHub URL."""
    url = git(ctx.top, "remote", "get-url", "origin", check=False)
    match = GITHUB_RE.match(url.stdout.strip()) if url.returncode == 0 else None
    return f"https://github.com/{match.group(1)}/{match.group(2)}/tree/{ctx.work}" if match else None


def pull_request(ctx: Context) -> tuple[str, str | None]:
    """(the pull request state, a note). Never fails: no gh, no login, no pull
    request and unreadable output all read as no pull request."""
    if not shutil.which("gh"):
        return "no pull request", "gh is not installed; the pull request state was not read"
    try:
        done = subprocess.run(["gh", "pr", "view", "--json", PR_FIELDS], cwd=ctx.top, capture_output=True,
                              text=True, errors="replace", env=clean_env())
        data = json.loads(done.stdout) if done.returncode == 0 else None
    except (OSError, ValueError):
        data = None
    if not isinstance(data, dict):
        return "no pull request", None
    tally: dict[str, int] = {}
    for item in data.get("statusCheckRollup") or []:
        key = str(item.get("conclusion") or item.get("state") or item.get("status") or "UNKNOWN")
        tally[key] = tally.get(key, 0) + 1
    checks = ", ".join(f"{k} {tally[k]}" for k in sorted(tally)) or "none"
    return (f"#{data.get('number')} {data.get('state')} · draft {'yes' if data.get('isDraft') else 'no'} · "
            f"mergeable {data.get('mergeable')} · merge state {data.get('mergeStateStatus')} · "
            f"checks {checks} · {data.get('url')}"), None


def cmd_report(ctx: Context, args) -> int:
    graph = ctx.graph
    tally = {name: 0 for name in STATES}
    for row in graph.rows:
        key = row.state.split("(")[0]
        tally[key] = tally.get(key, 0) + 1
    print("states: " + " · ".join(f"{name} {tally[name]}" for name in STATES))
    closed = [(r, "") for r in graph.rows if r.state == "DONE"]
    closed += [(r, " (history.md)") for r in graph.history if r.state == "DONE"]
    for row, where in closed:
        print(f"closed: {row.id} {row.refs.split(';')[0].strip() or wg.NONE}{where}")
    if not closed:
        print(f"closed: {wg.NONE}")
    blocked = [r for r in graph.rows + graph.extra if r.state.startswith("BLOCKED(")]
    for row in blocked:
        print(f"blocked: {row.id} {row.state[len('BLOCKED('):-1]}")
    if not blocked:
        print(f"blocked: {wg.NONE}")
    lines = graph.docs[wg.GRAPH]
    for label, section in (("needs operator", NEEDS), ("operator decision", DECISIONS)):
        items = section_items(lines, section)
        for item in items:
            print(f"{label}: {item}")
        if not items:
            print(f"{label}: {wg.NONE}")
    backlog = wg.read_lines(graph.root / BACKLOG)
    for line in backlog or []:
        if line.strip():
            print(f"backlog: {line.rstrip()}")
    for label, marks in (("author's call", ("author's call", "author’s call")), ("not run", ("not run",))):
        entries = [(date, event) for date, event in graph.log if any(mark in event.lower() for mark in marks)]
        for date, event in entries:
            print(f"{label}: {date} {event}")
        if not entries:
            print(f"{label}: {wg.NONE}")
    print(f"graph: {ctx.rel(wg.GRAPH)}")
    print(f"work branch: {ctx.work}")
    link = branch_link(ctx)
    if link:
        print(f"branch link: {link}")
    print(f"pushed: {pushed_state(ctx)}")
    print(f"last reviewed head: {reviewed_state(ctx)}")
    floor = profile(ctx.top).get("floor")
    if floor:
        print(f"floor: `{floor}`")
    state, note = pull_request(ctx)
    print(f"pull request: {state}")
    if note:
        print(f"note: {note}")
    return 0


COMMANDS = {"start": cmd_start, "keep": cmd_keep, "block": cmd_block, "reopen": cmd_reopen, "log": cmd_log,
            "need": cmd_need, "brief": cmd_brief, "report": cmd_report}


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="work_graph.py", description=__doc__.splitlines()[0],
        epilog="Every command checks the graph first and refuses an invalid graph.")
    sub = parser.add_subparsers(dest="command", required=True, metavar="command")

    def add(name: str, text: str, node: bool = False, pushes: bool = True) -> argparse.ArgumentParser:
        command = sub.add_parser(name, help=text, description=text)
        command.add_argument("graph", type=Path, help="the path of graph.md")
        if node:
            command.add_argument("id", help="the node id")
        command.add_argument("--dry-run", action="store_true", help="print the actions, change nothing")
        if pushes:
            command.add_argument("--no-push", action="store_true",
                                 help="do not push the work branch after the commit")
        return command

    start = add("start", "open a ready node: checkout, branch, risk class, red check", node=True)
    start.add_argument("--green-at-base", metavar="REASON",
                       help="accept an Acceptance check that passes at start; the reason goes to the Log")
    keep = add("keep", "grade the merged tree and land the node, or count a failed attempt (exit 3 at the third)",
               node=True)
    keep.add_argument("--review", metavar="RESULT", help="the one-line result of the node review (risk paths need it)")
    block = add("block", "set the node BLOCKED; its branch and checkout stay", node=True)
    block.add_argument("--reason", required=True, help="why the node is blocked")
    reopen = add("reopen", "after a re-plan: a BLOCKED node is IN-PROGRESS again on its kept branch and checkout, "
                 "attempts=0; a node that was blocked before start is TODO again", node=True)
    reopen.add_argument("--reason", required=True, help="the re-plan; the Log entry is `<id> re-planned: <reason>`")
    log = add("log", "append a dated Log entry")
    log.add_argument("entry", help=f"the entry; the row is at most {wg.LOG_ENTRY_CAP} characters")
    need = add("need", f"append an entry under `## {NEEDS}`")
    need.add_argument("text", help="what the operator must decide or supply")
    brief = add("brief", "print a subagent brief made of pointers", node=True, pushes=False)
    brief.add_argument("--kind", required=True, choices=["implement", "review", "followup"])
    brief.add_argument("--since", metavar="SHA", help="followup: the commit the remediation started from")
    brief.add_argument("--findings", metavar="FILE", help="followup: the file that lists the findings")
    add("report", "states, closed and blocked nodes, operator entries, backlog, branch and pull request",
        pushes=False)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    graph = wg.load(args.graph)
    defects = wg.check(graph)
    if defects:
        for defect in defects:
            print(defect)
        print(f"{args.graph}: the graph is not valid; {args.command} refused")
        return 1
    try:
        return COMMANDS[args.command](context(graph, args.dry_run), args)
    except Refusal as err:
        print(err)
        return err.code


if __name__ == "__main__":
    sys.exit(main())
