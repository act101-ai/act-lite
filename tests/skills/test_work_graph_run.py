"""Tests for the work-graph run commands (work_graph_run.py) and the citation check.

Each test builds a temporary git repository that holds one graph, and drives
the commands through `work_graph.main`, as the command line does.
"""

from __future__ import annotations

import datetime as dt
import io
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stderr, redirect_stdout
from pathlib import Path
from unittest import mock

SCRIPTS = Path(__file__).resolve().parents[2] / "plugin" / "skills" / "work-graph" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import work_graph as wg  # noqa: E402
import work_graph_run as run  # noqa: E402

HEADER = "| ID | Node | Depends | State | Capability | Refs |\n|----|------|---------|-------|------------|------|\n"
LOG_HEADER = "| Date | Event |\n|------|-------|\n"
TODAY = dt.date.today().isoformat()
GRAPH_DIR = "docs/work/t"
GRAPH = f"{GRAPH_DIR}/graph.md"
RED = "`test -f done.txt` → exit 0"
DECISIONS = f"{GRAPH_DIR}/decisions.md"
LEDGER_HEAD = ("# Decisions\n\n| ID | Date | Decision | By | Reason | State |\n"
               "|----|------|----------|----|--------|-------|\n")


def decision(id_, text="The design and the graph as pushed", by="author", reason="—", state=f'approved {TODAY} "go"'):
    return f"| {id_} | {TODAY} | {text} | {by} | {reason} | {state} |"


def ledger(*rows):
    return LEDGER_HEAD + "".join(line + "\n" for line in rows)


APPROVED = ledger(decision("D1"))  # Gate 1 is passed: D1 is approved


def row(id_, depends="—", state="TODO", capability="implementation", refs="—"):
    return f"| {id_} | Node {id_} | {depends} | {state} | {capability} | {refs} |"


def contract(files="—", consumes="—", produces="—", acceptance=RED):
    fields = {"Spec": "spec.md §1", "Files": files, "Consumes": consumes, "Produces": produces,
              "Acceptance": acceptance}
    return "# node\n\n" + "".join(f"**{k}:** {v}\n" for k, v in fields.items()) + "\n## Plan\n"


def git(cwd, *args, check=True):
    done = subprocess.run(["git", *args], cwd=cwd, capture_output=True, text=True)
    if check and done.returncode != 0:
        raise AssertionError(f"git {' '.join(args)}: {done.stdout}{done.stderr}")
    return done.stdout.strip()


class Repo:
    """A temporary git repository on the branch `work` with one graph in docs/work/t/."""

    def __init__(self, rows, nodes, extra_header="", sections="", files=None, log=None, decisions=APPROVED):
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name).resolve()
        self.root = self.tmp / "repo"
        self.root.mkdir()
        git(self.root, "init", "-q", "-b", "work")
        git(self.root, "config", "user.name", "Test")
        git(self.root, "config", "user.email", "test@example.invalid")
        git(self.root, "config", "commit.gpgsign", "false")
        log = log if log is not None else [(TODAY, "Graph created.")]
        text = (
            "# Test Work Graph\n\n<!-- work-graph -->\n\n"
            "**Goal:** test.\n**Authority:** spec.md\n"
            f"**Run:** parallel=3 · worktrees=.worktrees/t/ · disk-per-node=—\n{extra_header}\n{sections}"
            "## Nodes\n\n" + HEADER + "\n".join(rows) + "\n\n## Log\n\n" + LOG_HEADER
            + "\n".join(f"| {d} | {e} |" for d, e in log) + "\n"
        )
        tree = {".gitignore": ".worktrees/\n", "spec.md": "# spec\n", GRAPH: text}
        tree.update({f"{GRAPH_DIR}/nodes/{id_}.md": body for id_, body in nodes.items()})
        if decisions is not None:
            tree[DECISIONS] = decisions
        tree.update(files or {})
        self.write(self.root, tree)
        git(self.root, "add", "-A")
        git(self.root, "commit", "-q", "-m", "init")
        self.graph = self.root / GRAPH

    @staticmethod
    def write(base, tree):
        for name, body in tree.items():
            path = Path(base) / name
            path.parent.mkdir(parents=True, exist_ok=True)
            path.write_text(body, encoding="utf-8")

    def commit(self, base, tree, message="impl"):
        self.write(base, tree)
        git(base, "add", "-A")
        git(base, "commit", "-q", "-m", message)
        return git(base, "rev-parse", "--short", "HEAD")

    def cli(self, *args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main([args[0], str(self.graph), *args[1:]])
        return code, out.getvalue()

    def head(self, ref="work"):
        return git(self.root, "rev-parse", ref)

    def subjects(self, ref="work"):
        return git(self.root, "log", "--format=%s", ref).splitlines()

    def changed(self, ref="HEAD"):
        return sorted(git(self.root, "show", "--name-only", "--format=", ref).split())

    def branches(self):
        return git(self.root, "branch", "--format=%(refname:short)").split()

    def wt(self, id_):
        return self.root / ".worktrees" / "t" / id_

    def row(self, id_):
        return next(r for r in wg.load(self.graph).rows if r.id == id_)

    def text(self):
        return self.graph.read_text(encoding="utf-8")

    def add_origin(self, head="main"):
        origin = self.tmp / "origin.git"
        git(self.tmp, "init", "-q", "--bare", "-b", head, str(origin))
        git(self.root, "remote", "add", "origin", str(origin))
        return origin

    def hook(self, base, name, body):
        """Install the executable git hook `name` in the repository at `base`."""
        hooks = Path(git(base, "rev-parse", "--path-format=absolute", "--git-common-dir")) / "hooks"
        hooks.mkdir(parents=True, exist_ok=True)
        path = hooks / name
        path.write_text(body, encoding="utf-8")
        path.chmod(path.stat().st_mode | stat.S_IXUSR)
        return path

    def ledger(self):
        """(id, decision, by, reason, state) of each row of decisions.md."""
        return [(d.id, d.decision, d.by, d.reason, d.state) for d in wg.decisions(wg.load(self.graph))]

    def log_events(self):
        return [event for date, event in wg.load(self.graph).log if date == TODAY]

    def close(self):
        self._tmp.cleanup()


class RunCase(unittest.TestCase):
    def setUp(self):
        # The operator's git configuration (hooks, signing) stays out of the test repositories.
        patch = mock.patch.dict(os.environ, {"GIT_CONFIG_GLOBAL": os.devnull, "GIT_CONFIG_NOSYSTEM": "1"})
        patch.start()
        self.addCleanup(patch.stop)

    def repo(self, rows=None, nodes=None, **kw):
        rows = rows if rows is not None else [row("N1"), row("N2", "N1")]
        nodes = nodes if nodes is not None else {"N1": contract(files="`done.txt`"), "N2": contract()}
        r = Repo(rows, nodes, **kw)
        self.addCleanup(r.close)
        return r

    def started(self, **kw):
        r = self.repo(**kw)
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 0, out)
        return r

    def snapshot(self, r):
        return (r.head(), r.text(), r.branches(), git(r.root, "worktree", "list"),
                git(r.root, "status", "--porcelain"))


class StartTests(RunCase):
    def test_non_ready_node_refused(self):
        r = self.repo()
        before = self.snapshot(r)
        code, out = r.cli("start", "N2")
        self.assertEqual(code, 1)
        self.assertIn("N2 is not in the ready set", out)
        self.assertEqual(self.snapshot(r), before)

    def test_unknown_node_refused(self):
        r = self.repo()
        code, out = r.cli("start", "N9")
        self.assertEqual(code, 1)
        self.assertIn("N9: no such node", out)

    def test_invalid_graph_refused(self):
        r = self.repo(rows=[row("N1", "N9")], nodes={"N1": contract()})
        before = self.snapshot(r)
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 1)
        self.assertIn("N1 depends on unknown node N9", out)
        self.assertIn("the graph is not valid", out)
        self.assertEqual(self.snapshot(r), before)

    def test_start_opens_the_node(self):
        r = self.repo()
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 0, out)
        self.assertTrue((r.wt("N1") / "spec.md").is_file())
        self.assertEqual(git(r.wt("N1"), "branch", "--show-current"), "work--N1")
        node = r.row("N1")
        self.assertEqual(node.state, "IN-PROGRESS")
        self.assertEqual(node.refs, "wt .worktrees/t/N1; attempts=0")
        self.assertEqual(r.subjects()[:2], ["work(N1): start", "init"])
        self.assertEqual(r.changed(), [GRAPH])
        self.assertEqual(git(r.root, "status", "--porcelain"), "")
        for line in ("node: N1", "branch: work--N1", "worktree: .worktrees/t/N1"):
            self.assertIn(line, out.splitlines())
        self.assertFalse(any(line.startswith(("risk", "acceptance:", "exit:", "tests:")) for line in out.splitlines()), out)

    def test_start_runs_no_check(self):
        # The Acceptance passes at start and would leave a file: start does not run it.
        r = self.repo(nodes={"N1": contract(acceptance="`touch ran.txt` → exit 0"), "N2": contract()},
                      files={"docs/agents/profile.md": "- **test-count:** `(\\d+) passed`\n"})
        with mock.patch.object(run, "run_check", side_effect=AssertionError("start ran a check")):
            code, out = r.cli("start", "N1")
        self.assertEqual(code, 0, out)
        self.assertFalse((r.wt("N1") / "ran.txt").exists())
        self.assertEqual(r.row("N1").state, "IN-PROGRESS")
        self.assertEqual(r.log_events(), ["Graph created."])
        code, out = r.cli("start", "N1", "--dry-run")
        self.assertNotIn("touch ran.txt", out)

    def test_start_needs_an_acceptance_command(self):
        r = self.repo()
        path = r.root / GRAPH_DIR / "nodes" / "N1.md"
        with mock.patch.object(wg, "check", return_value=[]):
            path.write_text(path.read_text(encoding="utf-8").replace(RED, "it works → exit 0"), encoding="utf-8")
            code, out = r.cli("start", "N1")
        self.assertEqual(code, 1)
        self.assertIn("N1: the contract has no Acceptance command", out)

    def test_gate_1_refuses_without_a_ledger(self):
        r = self.repo(decisions=None)
        before = self.snapshot(r)
        for args in (("start", "N1"), ("start", "N1", "--dry-run")):
            code, out = r.cli(*args)
            self.assertEqual(code, 1, out)
            self.assertIn(f"Gate 1: {DECISIONS} does not exist", out)
            self.assertIn("the operator reviews the ledger first", out)
        self.assertEqual(self.snapshot(r), before)
        self.assertFalse(r.wt("N1").exists())

    def test_gate_1_refuses_while_d1_is_not_approved(self):
        cases = (
            (ledger(decision("D1", state="proposed"), decision("D2", "later")), "proposed"),
            (ledger(decision("D1", state="open")), "open"),
            (ledger(decision("D1", state="replaced by D2"), decision("D2", "later")), "replaced"),
            (ledger(decision("D2", "later")), "absent"),
        )
        for text, kind in cases:
            with self.subTest(kind=kind):
                r = self.repo(decisions=text)
                before = self.snapshot(r)
                code, out = r.cli("start", "N1")
                self.assertEqual(code, 1, out)
                self.assertIn(f"Gate 1: D1 is {kind} in {DECISIONS}, not approved", out)
                self.assertIn("the operator reviews the ledger first", out)
                self.assertNotIn("D2", out)
                self.assertEqual(self.snapshot(r), before)

    def test_gate_1_passes_with_later_proposed_and_open_rows(self):
        # The author records proposed rows during execution: the work continues.
        r = self.repo(decisions=ledger(decision("D1"), decision("D2", "N9 needs a choice", state="open"),
                                       decision("D3", "old", state="replaced by D4"),
                                       decision("D4", "new", by="operator"),
                                       decision("D5", "cache by path", state="proposed")))
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 0, out)
        self.assertEqual(r.row("N1").state, "IN-PROGRESS")

    def test_gate_1_passes_after_approve(self):
        r = self.repo(decisions=ledger(decision("D1", state="proposed")))
        self.assertEqual(r.cli("start", "N1")[0], 1)
        self.assertEqual(r.cli("approve", "all", "--words", "approved, go")[0], 0)
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 0, out)

    def test_node_checkout_holds_the_start_commit(self):
        r = self.started()
        self.assertEqual(r.head("work--N1"), r.head("work"))

    def test_dry_run_changes_nothing(self):
        r = self.repo()
        before = self.snapshot(r)
        code, out = r.cli("start", "N1", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("work--N1", out)
        self.assertFalse(r.wt("N1").exists())
        self.assertEqual(self.snapshot(r), before)

    def test_default_branch_refused_by_fallback_name(self):
        for name in ("main", "master"):
            with self.subTest(name=name):
                r = self.repo()
                git(r.root, "branch", "-m", "work", name)
                for args in (("start", "N1"), ("start", "N1", "--dry-run")):
                    code, out = r.cli(*args)
                    self.assertEqual(code, 1, out)
                    self.assertIn("create a work branch first", out)
                self.assertEqual(r.subjects(name), ["init"])
                self.assertEqual(r.branches(), [name])
                self.assertFalse(r.wt("N1").exists())

    def test_default_branch_refused_by_origin_head(self):
        r = self.repo()
        r.add_origin()
        git(r.root, "push", "-q", "origin", "work:trunk")
        git(r.root, "remote", "set-head", "origin", "trunk")
        git(r.root, "branch", "-m", "work", "trunk")
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 1, out)
        self.assertIn("trunk is the default branch", out)
        self.assertIn("create a work branch first", out)
        self.assertEqual(r.branches(), ["trunk"])
        # origin/HEAD names the default branch: `main` is then a work branch like any other.
        git(r.root, "branch", "-m", "trunk", "main")
        code, out = r.cli("start", "N1", "--no-push")
        self.assertEqual(code, 0, out)

    def test_default_branch_is_asked_from_the_remote_without_origin_head(self):
        r = self.repo()
        r.add_origin(head="trunk")
        git(r.root, "push", "-q", "origin", "work:trunk")
        self.assertNotEqual(git(r.root, "symbolic-ref", "-q", "refs/remotes/origin/HEAD", check=False), "origin/trunk")
        git(r.root, "branch", "-m", "work", "trunk")
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 1, out)
        self.assertIn("trunk is the default branch", out)
        self.assertEqual(r.branches(), ["trunk"])
        # The remote names the default branch: `main` is then a work branch like any other.
        git(r.root, "branch", "-m", "trunk", "main")
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 0, out)
        self.assertIn("push: origin main", out.splitlines())

    def test_remote_is_asked_once_and_its_failure_is_ignored(self):
        r = self.repo()
        r.add_origin(head="trunk")
        git(r.root, "push", "-q", "origin", "work:trunk")
        real, asked = subprocess.run, []

        def spy(argv, *args, **kw):
            if "ls-remote" in argv:
                asked.append((argv, kw.get("timeout")))
            return real(argv, *args, **kw)

        with mock.patch.object(run.subprocess, "run", spy):
            code, out = r.cli("start", "N1")
        self.assertEqual(code, 0, out)
        self.assertEqual(len(asked), 1, asked)
        self.assertEqual(asked[0][0][-4:], ["ls-remote", "--symref", "origin", "HEAD"])
        self.assertIsNotNone(asked[0][1])  # a timeout: a remote that does not answer does not hang the command
        # A remote that cannot be read: the fallback names decide.
        git(r.root, "remote", "set-url", "origin", str(r.tmp / "absent.git"))
        git(r.root, "branch", "-m", "work", "master")
        code, out = r.cli("start", "N2")
        self.assertEqual(code, 1, out)
        self.assertIn("master is the default branch", out)

    def test_start_pushes_the_work_branch(self):
        r = self.repo(rows=[row("N1"), row("N2")], nodes={"N1": contract(), "N2": contract()})
        origin = r.add_origin()
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 0, out)
        self.assertEqual(git(origin, "rev-parse", "work"), r.head())
        self.assertIn("push: origin work", out.splitlines())
        pushed = r.head()
        code, out = r.cli("start", "N2", "--no-push")
        self.assertEqual(code, 0, out)
        self.assertEqual(git(origin, "rev-parse", "work"), pushed)
        self.assertIn("push: skipped (--no-push)", out.splitlines())

    def test_start_refuses_unignored_worktrees_dir(self):
        r = self.repo(files={".gitignore": ""})
        before = self.snapshot(r)
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 1)
        self.assertIn("is not gitignored", out)
        self.assertEqual(self.snapshot(r), before)

    def test_gate_1_refuses_unapproved_header_cited_decision(self):
        r = self.repo(
            extra_header="**Workflows:** custom flow — D2\n",
            decisions=ledger(decision("D1"), decision("D2", "custom flow", state="proposed")),
        )
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 1)
        self.assertIn("Gate 1: header rules cite D2", out)
        self.assertEqual(r.cli("approve", "D2", "--words", "ok")[0], 0)
        self.assertEqual(r.cli("start", "N1")[0], 0)

    def test_start_resume_reattaches_missing_worktree(self):
        r = self.started()
        sha = r.commit(r.wt("N1"), {"done.txt": "x\n"})
        # Simulate a missing local worktree (e.g. fresh container) while the branch exists.
        git(r.root, "worktree", "remove", "--force", str(r.wt("N1")))
        self.assertFalse(r.wt("N1").exists())
        code, out = r.cli("start", "N1", "--resume", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("git worktree add", out)
        self.assertFalse(r.wt("N1").exists())
        code, out = r.cli("start", "N1", "--resume")
        self.assertEqual(code, 0, out)
        self.assertIn("resumed: yes", out.splitlines())
        self.assertTrue((r.wt("N1") / "done.txt").is_file())
        self.assertEqual(git(r.wt("N1"), "rev-parse", "--short", "HEAD"), sha)
        # Re-attaching from origin when local branch is also gone.
        origin = r.add_origin()
        git(r.root, "push", "-q", "origin", "work--N1")
        git(r.root, "worktree", "remove", "--force", str(r.wt("N1")))
        git(r.root, "branch", "-D", "work--N1")
        git(r.root, "fetch", "-q", "origin")
        code, out = r.cli("start", "N1", "--resume")
        self.assertEqual(code, 0, out)
        self.assertTrue((r.wt("N1") / "done.txt").is_file())
        # Refuses non-IN-PROGRESS node.
        code, out = r.cli("start", "N2", "--resume")
        self.assertEqual(code, 1)
        self.assertIn("not IN-PROGRESS", out)


class KeepTests(RunCase):
    def test_happy_path(self):
        r = self.started()
        sha = r.commit(r.wt("N1"), {"done.txt": "x\n"})
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 0, out)
        self.assertTrue((r.root / "done.txt").is_file())
        node = r.row("N1")
        self.assertEqual(node.state, "DONE")
        self.assertEqual(node.refs, f"{sha}; acceptance pass")
        self.assertEqual(r.subjects(), ["work(N1): keep", "impl", "work(N1): start", "init"])
        self.assertEqual(git(r.root, "log", "--merges", "--format=%h", "work"), "")
        self.assertEqual(r.changed(), [GRAPH])
        self.assertFalse(r.wt("N1").exists())
        self.assertEqual(r.branches(), ["work"])
        self.assertEqual(git(r.root, "status", "--porcelain"), "")
        self.assertIn("state: DONE", out.splitlines())
        self.assertIn(f"commit: {sha}", out.splitlines())
        self.assertNotIn("risk", out)

    def test_refs_of_an_older_graph_with_a_risk_class_still_work(self):
        r = self.started()
        text = r.text().replace("wt .worktrees/t/N1; attempts=0", "wt .worktrees/t/N1; risk=yes; attempts=1")
        r.commit(r.root, {GRAPH: text}, "an older graph")
        git(r.wt("N1"), "merge", "-q", "work")
        sha = r.commit(r.wt("N1"), {"done.txt": "x\n"})
        code, out = r.cli("keep", "N1")  # no review is asked for
        self.assertEqual(code, 0, out)
        self.assertEqual(r.row("N1").refs, f"{sha}; acceptance pass")

    def test_archive_runs_in_the_same_commit(self):
        done = [row(f"A{i}", state="DONE", refs="abc1234") for i in range(wg.CLOSED_CAP)]
        r = self.started(rows=done + [row("N1")], nodes={"N1": contract()})
        r.commit(r.wt("N1"), {"done.txt": "x\n"})
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 0, out)
        self.assertEqual(r.subjects()[:2], ["work(N1): keep", "impl"])
        self.assertEqual(r.changed(), [GRAPH, f"{GRAPH_DIR}/history.md"])
        graph = wg.load(r.graph)
        self.assertEqual([h.id for h in graph.history], ["A0"])
        self.assertEqual(wg.check(graph), [])

    def test_not_in_progress_refused(self):
        r = self.repo()
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 1)
        self.assertIn("N1 is TODO, not IN-PROGRESS", out)

    def test_dirty_checkout_refused(self):
        r = self.started()
        (r.wt("N1") / "done.txt").write_text("x\n", encoding="utf-8")
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 1)
        self.assertIn("is dirty", out)
        self.assertEqual(r.row("N1").refs, "wt .worktrees/t/N1; attempts=0")

    def test_node_branch_that_edits_graph_refused(self):
        self.assertEqual(run.GRAPH_FILES, ("graph.md", "history.md", "backlog.md", "decisions.md"))
        for name in ("graph.md", "history.md", "backlog.md", "decisions.md", "design.md", "nodes/N1.md", "nodes/N2.md"):
            with self.subTest(name=name):
                r = self.started()
                r.commit(r.wt("N1"), {"done.txt": "x\n", f"{GRAPH_DIR}/{name}": "# edited by the node\n"})
                head = r.head()
                code, out = r.cli("keep", "N1")
                self.assertEqual(code, 1)
                self.assertIn(f"the node branch changes {GRAPH_DIR}/{name}", out)
                self.assertEqual(r.head(), head)
                self.assertEqual(r.row("N1").refs, "wt .worktrees/t/N1; attempts=0")

    def test_merged_tree_failure_when_the_work_branch_moved(self):
        r = self.started(nodes={"N1": contract(acceptance="`test -f done.txt && ! test -f poison.txt` → exit 0"),
                                "N2": contract()})
        r.commit(r.wt("N1"), {"done.txt": "x\n"})
        r.commit(r.root, {"poison.txt": "x\n"}, "another node landed")
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 1)
        self.assertIn("attempt 1 failed: acceptance exit 1", out)
        node = r.row("N1")
        self.assertEqual(node.state, "IN-PROGRESS")
        self.assertEqual(node.refs, "wt .worktrees/t/N1; attempts=1")
        self.assertEqual(r.subjects()[:2], ["work(N1): attempt 1 failed", "another node landed"])
        self.assertEqual(r.changed(), [GRAPH])
        self.assertFalse((r.root / "done.txt").exists())
        self.assertTrue((r.wt("N1") / "poison.txt").is_file())  # the merged tree was the one graded
        self.assertIn("work--N1", r.branches())

    def test_merge_conflict_is_a_refusal_that_counts_no_attempt(self):
        r = self.started()
        r.commit(r.wt("N1"), {"done.txt": "node\n"})
        r.commit(r.root, {"done.txt": "work\n"}, "conflicting change")
        before = self.snapshot(r), r.head("work--N1")
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 1)
        self.assertIn("N1: merge conflict with work in done.txt", out)
        self.assertIn("no attempt is counted", out)
        self.assertIn("Merge work into work--N1 in the checkout .worktrees/t/N1", out)
        self.assertIn("run keep again", out)
        self.assertNotIn("attempt 1 failed", out)
        self.assertEqual((self.snapshot(r), r.head("work--N1")), before)  # no commit, the node branch as it was
        self.assertEqual(git(r.wt("N1"), "status", "--porcelain"), "")  # the merge was aborted
        self.assertEqual(r.row("N1").refs, "wt .worktrees/t/N1; attempts=0")
        # The controller merges in the checkout; keep then lands the node.
        git(r.wt("N1"), "merge", "-q", "work", check=False)
        r.commit(r.wt("N1"), {"done.txt": "merged\n"}, "merge work")
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 0, out)
        self.assertEqual(r.row("N1").state, "DONE")

    def test_zero_executed_tests_fails_the_attempt(self):
        r = self.started(
            nodes={"N1": contract(acceptance="`cat count.txt` → all pass"), "N2": contract()},
            files={"docs/agents/profile.md": "- **test-count:** `(\\d+) passed`\n"})
        r.commit(r.wt("N1"), {"count.txt": "0 passed\n"})
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 1)
        self.assertIn("attempt 1 failed: acceptance executed 0 tests", out)
        sha = r.commit(r.wt("N1"), {"count.txt": "3 passed\n1 passed\n"})
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 0, out)
        refs = r.row("N1").refs
        self.assertTrue(refs.endswith("; acceptance pass 4 tests"), refs)
        self.assertNotEqual(refs.split(";")[0], sha)  # the work branch moved: the node tip is a merge

    def test_keep_check_failure_fails_the_attempt(self):
        r = self.started(files={"docs/agents/profile.md": "- **keep-check:** `test -f lint.ok`\n"})
        r.commit(r.wt("N1"), {"done.txt": "x\n"})
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 1)
        self.assertIn("attempt 1 failed: keep-check exit 1", out)
        r.commit(r.wt("N1"), {"lint.ok": "\n"})
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 0, out)

    def test_a_failed_keep_never_blocks_and_has_no_attempt_cap(self):
        r = self.started()
        node_tip = r.commit(r.wt("N1"), {"wrong.txt": "x\n"})
        for n in range(1, 5):
            code, out = r.cli("keep", "N1")
            self.assertEqual(code, 1, out)
            node = r.row("N1")
            self.assertEqual(node.state, "IN-PROGRESS")
            self.assertEqual(node.refs, f"wt .worktrees/t/N1; attempts={n}")
            self.assertEqual(r.subjects()[0], f"work(N1): attempt {n} failed")
            self.assertEqual(r.changed(), [GRAPH])  # no decision row
            self.assertIn(f"N1: attempt {n} failed: acceptance exit 1", out)
            self.assertIn("brief <graph.md> N1 --kind triage", out)
            self.assertIn((TODAY, f"N1 attempt {n}: keep failed: acceptance exit 1"), wg.load(r.graph).log)
        self.assertEqual([d[4] for d in r.ledger()].count("open"), 0)
        self.assertEqual(len(r.ledger()), 1)
        self.assertEqual(git(r.root, "status", "--porcelain"), "")
        self.assertIn("work--N1", r.branches())
        self.assertTrue((r.wt("N1") / "wrong.txt").is_file())
        self.assertEqual(r.head("work--N1^{/impl}")[:len(node_tip)], node_tip)  # no commit was deleted
        self.assertEqual(wg.check(wg.load(r.graph)), [])
        r.commit(r.wt("N1"), {"done.txt": "x\n"})
        self.assertEqual(r.cli("keep", "N1")[0], 0)
        self.assertEqual(r.row("N1").state, "DONE")

    def test_dry_run_changes_nothing(self):
        r = self.started()
        r.commit(r.wt("N1"), {"done.txt": "x\n"})
        before = self.snapshot(r), r.head("work--N1")
        code, out = r.cli("keep", "N1", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("merge --ff-only work--N1", out)
        self.assertEqual((self.snapshot(r), r.head("work--N1")), before)
        self.assertTrue(r.wt("N1").is_dir())

    def test_push_to_origin_and_no_push(self):
        r = self.started(rows=[row("N1"), row("N2")],
                         nodes={"N1": contract(), "N2": contract(acceptance="`test -f two.txt` → exit 0")})
        origin = r.add_origin()
        r.commit(r.wt("N1"), {"done.txt": "x\n"})
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 0, out)
        self.assertEqual(git(origin, "rev-parse", "work"), r.head())
        self.assertIn("push: origin work", out.splitlines())
        self.assertEqual(r.cli("start", "N2")[0], 0)
        pushed = r.head()
        self.assertEqual(git(origin, "rev-parse", "work"), pushed)
        r.commit(r.wt("N2"), {"two.txt": "x\n"})
        code, out = r.cli("keep", "N2", "--no-push")
        self.assertEqual(code, 0, out)
        self.assertEqual(git(origin, "rev-parse", "work"), pushed)
        self.assertNotEqual(r.head(), pushed)

    def test_default_branch_refused(self):
        r = self.started()
        r.commit(r.wt("N1"), {"done.txt": "x\n"})
        git(r.root, "branch", "-m", "work", "main")
        head = r.head("main")
        for args in (("keep", "N1"), ("keep", "N1", "--dry-run")):
            code, out = r.cli(*args)
            self.assertEqual(code, 1, out)
            self.assertIn("main is the default branch", out)
            self.assertIn("create a work branch first", out)
        self.assertEqual(r.head("main"), head)
        self.assertEqual(r.row("N1").state, "IN-PROGRESS")

    def test_failing_graph_commit_restores_the_state_before_keep(self):
        done = [row(f"A{i}", state="DONE", refs="abc1234") for i in range(wg.CLOSED_CAP)]
        r = self.started(rows=done + [row("N1")], nodes={"N1": contract()})
        tip = r.commit(r.wt("N1"), {"done.txt": "x\n"})
        hook = r.hook(r.root, "pre-commit", "#!/bin/sh\necho 'hook: the commit is refused' >&2\nexit 1\n")
        pending = APPROVED + decision("D2", "not committed yet", state="open") + "\n"
        (r.root / DECISIONS).write_text(pending, encoding="utf-8")
        before = self.snapshot(r), r.head("work--N1")
        code, out = r.cli("keep", "N1")
        self.assertNotEqual(code, 0, out)
        self.assertIn("N1: keep failed after the fast-forward", out)
        self.assertIn("run keep again", out)
        self.assertEqual((self.snapshot(r), r.head("work--N1")), before)  # head, graph.md, branches, checkouts, status
        self.assertEqual(git(r.root, "diff", "--cached", "--name-only"), "")
        self.assertFalse((r.root / "done.txt").exists())  # the work branch is back at its sha
        self.assertFalse((r.root / GRAPH_DIR / "history.md").exists())  # the archive pass is undone
        self.assertEqual((r.root / DECISIONS).read_text(encoding="utf-8"), pending)  # the ledger is as it was
        node = r.row("N1")
        self.assertEqual(node.state, "IN-PROGRESS")
        self.assertEqual(node.refs, "wt .worktrees/t/N1; attempts=0")  # no attempt was counted
        self.assertEqual(r.subjects()[0], "work(N1): start")
        self.assertTrue((r.wt("N1") / "done.txt").is_file())
        self.assertEqual(r.head("work--N1")[:len(tip)], tip)  # the node branch keeps every commit
        hook.unlink()
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 0, out)
        self.assertEqual(r.row("N1").state, "DONE")
        self.assertEqual(r.subjects()[:2], ["work(N1): keep", "impl"])
        self.assertEqual(r.changed(), [DECISIONS, GRAPH, f"{GRAPH_DIR}/history.md"])
        self.assertEqual(git(r.root, "status", "--porcelain"), "")

    def test_rejected_push_is_reported_and_keep_is_done(self):
        r = self.started()
        origin = r.add_origin()
        r.hook(origin, "pre-receive", "#!/bin/sh\necho 'rejected by the server' >&2\nexit 1\n")
        r.commit(r.wt("N1"), {"done.txt": "x\n"})
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 0, out)
        self.assertEqual(r.row("N1").state, "DONE")
        self.assertNotIn("attempt", out)  # no attempt was counted
        self.assertEqual(r.subjects()[0], "work(N1): keep")
        self.assertTrue(any(line.startswith("push: FAILED ") for line in out.splitlines()), out)
        self.assertEqual(git(origin, "branch", "--format=%(refname:short)"), "")
        self.assertFalse(r.wt("N1").exists())

    def test_failed_checkout_removal_is_reported_and_keep_is_done(self):
        r = self.started()
        r.commit(r.wt("N1"), {"done.txt": "x\n"})
        git(r.root, "worktree", "lock", str(r.wt("N1")))
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 0, out)
        self.assertEqual(r.row("N1").state, "DONE")
        self.assertEqual(r.subjects()[0], "work(N1): keep")
        self.assertTrue(any(line.startswith("not removed: .worktrees/t/N1") for line in out.splitlines()), out)
        self.assertFalse(any(line.startswith("removed:") for line in out.splitlines()), out)
        self.assertTrue(r.wt("N1").is_dir())
        self.assertIn("work--N1", r.branches())

    def test_failed_attempt_is_pushed(self):
        r = self.started()
        origin = r.add_origin()
        r.commit(r.wt("N1"), {"wrong.txt": "x\n"})
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 1, out)
        self.assertEqual(r.subjects()[0], "work(N1): attempt 1 failed")
        self.assertEqual(git(origin, "rev-parse", "work"), r.head())
        self.assertIn("push: origin work", out.splitlines())
        pushed = r.head()
        code, out = r.cli("keep", "N1", "--no-push")
        self.assertEqual(code, 1, out)
        self.assertEqual(git(origin, "rev-parse", "work"), pushed)


DECIDE = ("decide", "cache by path", "--by", "author", "--reason", "the spec leaves it open")


class BlockLogTests(RunCase):
    def test_log_appends_and_commits(self):
        r = self.repo()
        code, out = r.cli("log", "completion review: abc1234 | no finding")
        self.assertEqual(code, 0, out)
        self.assertEqual(wg.load(r.graph).log[-1], (TODAY, "completion review: abc1234 \\| no finding"))
        self.assertEqual(r.subjects()[0], "work: log")
        self.assertEqual(r.changed(), [GRAPH])
        self.assertEqual(wg.check(wg.load(r.graph)), [])

    def test_log_cap_enforced(self):
        r = self.repo()
        before = self.snapshot(r)
        code, out = r.cli("log", "x" * 300)
        self.assertEqual(code, 1)
        self.assertIn("exceeds 300 characters", out)
        self.assertEqual(self.snapshot(r), before)
        fits = "x" * (300 - len(wg.normal([TODAY, ""])))
        self.assertEqual(r.cli("log", fits)[0], 0)
        self.assertEqual(wg.check(wg.load(r.graph)), [])

    def test_each_graph_commit_is_pushed(self):
        r = self.started()
        origin = r.add_origin()
        for args in (("log", "an entry"), DECIDE, ("approve", "all", "--words", "yes")):
            with self.subTest(command=args[0]):
                pushed = r.head()
                code, out = r.cli(*args, "--no-push")
                self.assertEqual(code, 0, out)
                self.assertNotEqual(r.head(), pushed)
                self.assertIn("push: skipped (--no-push)", out.splitlines())
                if args[0] == "approve":  # a second `approve all` needs a new proposed row
                    self.assertEqual(r.cli(*DECIDE, "--no-push")[0], 0)
                code, out = r.cli(*args)
                self.assertEqual(code, 0, out)
                self.assertEqual(git(origin, "rev-parse", "work"), r.head())
                self.assertIn("push: origin work", out.splitlines())

    def test_rejected_push_is_not_an_error(self):
        r = self.started()
        origin = r.add_origin()
        r.hook(origin, "pre-receive", "#!/bin/sh\necho 'rejected by the server' >&2\nexit 1\n")
        for args in (("log", "an entry"), DECIDE, ("approve", "all", "--words", "yes")):
            with self.subTest(command=args[0]):
                head = r.head()
                code, out = r.cli(*args)
                self.assertEqual(code, 0, out)
                self.assertNotEqual(r.head(), head)  # the command's own work is committed
                self.assertTrue(any(line.startswith("push: FAILED ") for line in out.splitlines()), out)
        self.assertEqual(r.row("N1").refs, "wt .worktrees/t/N1; attempts=0")
        self.assertEqual(git(origin, "branch", "--format=%(refname:short)"), "")

    def test_upstream_on_the_default_branch_pushes_the_work_branch_by_name(self):
        r = self.repo()
        origin = r.add_origin()
        git(r.root, "push", "-q", "-u", "origin", "work:main")  # the upstream of `work` is origin main
        main = git(origin, "rev-parse", "main")
        for args in (("start", "N1"), ("log", "an entry"), DECIDE, ("approve", "all", "--words", "yes")):
            with self.subTest(command=args[0]):
                code, out = r.cli(*args)
                self.assertEqual(code, 0, out)
                self.assertEqual(git(origin, "rev-parse", "main"), main)  # never the default branch
                pushes = [line for line in out.splitlines() if line.startswith("push: ")]
                self.assertEqual(pushes, ["push: origin work"], out)
                self.assertEqual(git(origin, "rev-parse", "work"), r.head())
        self.assertEqual(git(origin, "branch", "--format=%(refname:short)").split(), ["main", "work"])

    def test_no_command_pushes_the_default_branch(self):
        r = self.repo()
        origin = r.add_origin()
        git(r.root, "branch", "-m", "work", "main")
        git(r.root, "push", "-q", "-u", "origin", "main")
        main = git(origin, "rev-parse", "main")
        for args in (("log", "an entry"), DECIDE, ("approve", "all", "--words", "yes")):
            with self.subTest(command=args[0]):
                code, out = r.cli(*args)
                self.assertEqual(code, 0, out)
                self.assertEqual(git(origin, "rev-parse", "main"), main)
                pushes = [line for line in out.splitlines() if line.startswith("push: ")]
                self.assertEqual(pushes, ["push: skipped (main is the default branch; no command pushes to it)"], out)
        self.assertEqual(git(origin, "branch", "--format=%(refname:short)"), "main")

    def test_dry_run_changes_nothing(self):
        r = self.started()
        self.assertEqual(r.cli(*DECIDE)[0], 0)
        before = self.snapshot(r)
        for args in (("log", "an entry"), DECIDE,
                     ("decide", "x", "--by", "operator", "--reason", "y", "--replaces", "D2", "--words", "do it"),
                     ("approve", "D2", "--words", "yes"), ("approve", "all", "--words", "yes")):
            code, out = r.cli(*args, "--dry-run")
            self.assertEqual(code, 0, out)
            self.assertTrue(out.strip())
            self.assertEqual(self.snapshot(r), before)

    def test_invalid_graph_refused(self):
        r = self.repo(rows=[row("N1", "N9")], nodes={"N1": contract()})
        before = self.snapshot(r)
        for args in (("log", "an entry"), DECIDE,
                     ("approve", "all", "--words", "yes"), ("keep", "N1"), ("brief", "N1", "--kind", "implement"),
                     ("brief", "--kind", "review"), ("report",)):
            code, out = r.cli(*args)
            self.assertEqual(code, 1, args)
            self.assertIn("the graph is not valid", out)
        self.assertEqual(self.snapshot(r), before)


class DecideTests(RunCase):
    def test_decide_appends_a_proposed_row_and_commits(self):
        r = self.repo()
        origin = r.add_origin()
        code, out = r.cli("decide", "cache by | path\nnot by hash", "--by", "author", "--reason", "the spec\nleaves it open")
        self.assertEqual(code, 0, out)
        self.assertEqual(r.ledger(), [
            ("D1", "The design and the graph as pushed", "author", "—", f'approved {TODAY} "go"'),
            ("D2", "cache by \\| path not by hash", "author", "the spec leaves it open", "proposed")])
        self.assertIn(f"| D2 | {TODAY} | cache by \\| path not by hash | author |", (r.root / DECISIONS).read_text("utf-8"))
        self.assertEqual(r.subjects()[0], "work: decide D2")
        self.assertEqual(r.changed(), [DECISIONS])
        self.assertEqual(git(r.root, "status", "--porcelain"), "")
        self.assertEqual(git(origin, "rev-parse", "work"), r.head())
        for line in ("decision: D2", "state: proposed", "push: origin work"):
            self.assertIn(line, out.splitlines())
        self.assertEqual(wg.check(wg.load(r.graph)), [])

    def test_decide_creates_the_file(self):
        r = self.repo(decisions=None)
        code, out = r.cli("decide", "cache by path", "--by", "author", "--reason", "the spec leaves it open")
        self.assertEqual(code, 0, out)
        # The standard row D1 comes first: the new row is D2.
        self.assertEqual((r.root / DECISIONS).read_text(encoding="utf-8"), ledger(
            decision("D1", state="proposed"),
            decision("D2", "cache by path", reason="the spec leaves it open", state="proposed")))
        self.assertIn("decision: D2", out.splitlines())
        self.assertEqual(r.changed(), [DECISIONS])
        self.assertEqual(wg.check(wg.load(r.graph)), [])
        for extra, state in ((("--open",), "open"), (("--words", "go"), f'approved {TODAY} "go"')):
            with self.subTest(state=state):
                r = self.repo(decisions=None)
                code, out = r.cli("decide", "region eu", "--by", "operator", "--reason", "data law", *extra)
                self.assertEqual(code, 0, out)
                self.assertEqual([(d[0], d[1], d[4]) for d in r.ledger()],
                                 [("D1", "The design and the graph as pushed", "proposed"), ("D2", "region eu", state)])
                self.assertEqual(r.cli("start", "N1")[0], 1)  # D1 is not approved

    def test_decide_open_and_approved_states(self):
        r = self.repo()
        code, out = r.cli("decide", "which region", "--by", "author", "--reason", "the spec names two", "--open")
        self.assertEqual(code, 0, out)
        code, out = r.cli("decide", "region eu", "--by", "operator", "--reason", "data law", "--words", 'use "eu" | only')
        self.assertEqual(code, 0, out)
        self.assertEqual([row_[4] for row_ in r.ledger()[1:]], ["open", f'approved {TODAY} "use "eu" \\| only"'])
        self.assertIn(f'state: approved {TODAY} "use "eu" \\| only"', out.splitlines())
        self.assertEqual(wg.check(wg.load(r.graph)), [])

    def test_decide_replaces_a_row(self):
        r = self.repo(decisions=ledger(decision("D1"), decision("D2", "cache by path", state="proposed")))
        code, out = r.cli("decide", "cache by hash", "--by", "operator", "--reason", "faster", "--replaces", "D2")
        self.assertEqual(code, 0, out)
        self.assertEqual([(row_[0], row_[4]) for row_ in r.ledger()[1:]], [("D2", "replaced by D3"), ("D3", "proposed")])
        self.assertIn("replaces: D2", out.splitlines())
        self.assertEqual(len(r.subjects()), 2)  # one commit
        self.assertEqual(wg.check(wg.load(r.graph)), [])
        # Ids are never reused: the next row is D4.
        self.assertIn("decision: D4", r.cli("decide", "x", "--by", "author", "--reason", "y")[1].splitlines())

    def test_decide_refusals(self):
        r = self.repo(decisions=ledger(decision("D1"), decision("D2", "old", state="replaced by D3"),
                                       decision("D3", "new")))
        before = self.snapshot(r)
        base = ("decide", "x", "--by", "author", "--reason", "y")
        for args, message in (
                ((*base, "--words", "yes"), "--words needs --by operator"),
                (("decide", "x", "--by", "operator", "--reason", "y", "--open", "--words", "yes"),
                 "--open and --words exclude each other"),
                (("decide", "x", "--by", "operator", "--reason", "y", "--words", "  "), "--words needs the operator's words"),
                (("decide", "  ", "--by", "author", "--reason", "y"), "decide needs a decision"),
                (("decide", "x", "--by", "author", "--reason", " "), "--reason needs a text"),
                ((*base, "--replaces", "D9"), "D9: no such row"),
                ((*base, "--replaces", "D1"), "D1 is never replaced: correct the design, then approve D1"),
                ((*base, "--replaces", "D1", "--dry-run"), "D1 is never replaced"),
                ((*base, "--replaces", "D2"), "D2 is replaced already (replaced by D3)")):
            with self.subTest(message=message):
                code, out = r.cli(*args)
                self.assertEqual(code, 1, out)
                self.assertIn(message, out)
                self.assertEqual(self.snapshot(r), before)

    def test_decide_refuses_an_invalid_ledger(self):
        r = self.repo(decisions=ledger(decision("D1", by="lead")))
        code, out = r.cli(*DECIDE)
        self.assertEqual(code, 1)
        self.assertIn("decisions.md: D1: By lead is not operator or author", out)
        self.assertIn("the graph is not valid", out)


class ApproveTests(RunCase):
    def waiting(self):
        return self.repo(decisions=ledger(
            decision("D1", state="proposed"), decision("D2", "cache by path", state="proposed"),
            decision("D3", "N1 needs a choice", state="open"), decision("D4", "old", state="replaced by D5"),
            decision("D5", "new", by="operator")))

    def test_approve_ids(self):
        r = self.waiting()
        code, out = r.cli("approve", "D2", "D3", "--words", 'yes, "go" | both')
        self.assertEqual(code, 0, out)
        state = f'approved {TODAY} "yes, "go" \\| both"'
        self.assertEqual([row_[4] for row_ in r.ledger()], ["proposed", state, state, "replaced by D5",
                                                           f'approved {TODAY} "go"'])
        self.assertEqual(r.subjects()[:2], ["work: approve D2, D3", "init"])
        self.assertEqual(r.changed(), [DECISIONS])
        self.assertEqual(git(r.root, "status", "--porcelain"), "")
        self.assertIn("approved: D2, D3", out.splitlines())
        self.assertEqual(wg.check(wg.load(r.graph)), [])

    def test_gate_1_d1_is_approved_with_or_after_every_proposed_row(self):
        def waiting():
            return self.repo(decisions=ledger(
                decision("D1", state="proposed"), decision("D2", "cache by path", state="proposed"),
                decision("D3", "which region", state="open"), decision("D4", "names", state="proposed")))

        r = waiting()
        before = self.snapshot(r)
        for args in (("approve", "D1", "--words", "yes"), ("approve", "D2", "D1", "--words", "yes"),
                     ("approve", "D1", "--words", "yes", "--dry-run")):
            code, out = r.cli(*args)
            self.assertEqual(code, 1, out)
            waits = "D2, D4" if "D2" not in args else "D4"
            self.assertIn(f"Gate 1: D1 is approved with or after every proposed row; {waits} wait", out)
            self.assertNotIn("D3", out)  # an open row does not stop the approval of D1
            self.assertEqual(self.snapshot(r), before)
        self.assertEqual(r.cli("start", "N1")[0], 1)
        # In the same call as every other proposed row.
        code, out = r.cli("approve", "D4", "D1", "D2", "--words", "yes")
        self.assertEqual(code, 0, out)
        self.assertEqual([row_[4].split()[0] for row_ in r.ledger()], ["approved", "approved", "open", "approved"])
        self.assertEqual(r.cli("start", "N1")[0], 0)
        # After every other proposed row.
        r = waiting()
        self.assertEqual(r.cli("approve", "D2", "D4", "--words", "yes")[0], 0)
        code, out = r.cli("approve", "D1", "--words", "yes")
        self.assertEqual(code, 0, out)
        # `all` passes by definition.
        r = waiting()
        code, out = r.cli("approve", "all", "--words", "yes")
        self.assertEqual(code, 0, out)
        self.assertIn("approved: D1, D2, D4", out.splitlines())

    def test_approve_all_is_every_proposed_row(self):
        r = self.waiting()
        code, out = r.cli("approve", "all", "--words", "approved")
        self.assertEqual(code, 0, out)
        state = f'approved {TODAY} "approved"'
        self.assertEqual([row_[4] for row_ in r.ledger()][:3], [state, state, "open"])  # not the open row
        self.assertIn("approved: D1, D2", out.splitlines())
        self.assertEqual(len(r.subjects()), 2)  # one commit

    def test_approve_refusals(self):
        r = self.waiting()
        before = self.snapshot(r)
        for args, message in ((("approve", "D9", "--words", "yes"), "D9: no such row"),
                              (("approve", "D1", "D5", "--words", "yes"), "D5 is approved already"),
                              (("approve", "D4", "--words", "yes"), "D4 is replaced by D5"),
                              (("approve", "D1", "--words", "  "), "--words needs the operator's words"),
                              (("approve", "all", "D1", "--words", "yes"), "`all` stands alone")):
            with self.subTest(message=message):
                code, out = r.cli(*args)
                self.assertEqual(code, 1, out)
                self.assertIn(message, out)
                self.assertEqual(self.snapshot(r), before)
        r = self.repo()
        code, out = r.cli("approve", "all", "--words", "yes")
        self.assertEqual(code, 1)
        self.assertIn("no proposed row", out)
        r = self.repo(decisions=None)
        code, out = r.cli("approve", "D1", "--words", "yes")
        self.assertEqual(code, 1)
        self.assertIn(f"{DECISIONS} does not exist", out)


class SafeWriteTests(RunCase):
    """No command commits a graph or a ledger that `check` refuses."""

    HARD = "a | b (c) `d"

    def padded(self, length, state="TODO", refs="—"):
        """A repo whose N1 row has `length` characters after start (IN-PROGRESS, attempts=0)."""
        def line(pad, state_, refs_):
            return f"| N1 | {'x' * pad} | — | {state_} | implementation | {refs_} |"
        pad = length - len(line(0, "IN-PROGRESS", "wt .worktrees/t/N1; attempts=0"))
        return self.repo(rows=[line(pad, state, refs)], nodes={"N1": contract()})

    def valid(self, r):
        self.assertEqual(wg.check(wg.load(r.graph)), [])
        self.assertEqual(git(r.root, "status", "--porcelain"), "")

    def test_decide_with_backticks_pipes_and_parentheses(self):
        r = self.repo()
        code, out = r.cli("decide", "use the `x flag", "--by", "operator", "--reason", self.HARD,
                          "--words", "yes ``do` (it) | now")
        self.assertEqual(code, 0, out)
        self.valid(r)
        self.assertEqual(r.ledger()[1], ("D2", "use the 'x flag", "operator", "a \\| b (c) 'd",
                                         f'approved {TODAY} "yes \'\'do\' (it) \\| now"'))
        code, out = r.cli("decide", "keep `a | b` and ``c ` d``", "--by", "author", "--reason", "(x)")
        self.assertEqual(code, 0, out)
        self.valid(r)
        self.assertEqual(r.ledger()[2][1], "keep `a \\| b` and ``c ` d``")  # closed code spans stay
        code, out = r.cli("approve", "D3", "--words", "ok `then")
        self.assertEqual(code, 0, out)
        self.valid(r)
        self.assertEqual(r.ledger()[2][4], f'approved {TODAY} "ok \'then"')

    def test_log_with_an_open_code_span(self):
        r = self.repo()
        code, out = r.cli("log", "ran `make test | tee; then (stopped")
        self.assertEqual(code, 0, out)
        self.valid(r)
        self.assertIn("ran 'make test \\| tee; then (stopped", r.log_events())

    def test_a_result_that_check_refuses_is_not_written(self):
        # The sanitising is switched off: the shared save path is then the guard.
        raw = mock.patch.object(run, "cell", lambda text: " ".join(text.split()))
        r = self.repo()
        r.graph.write_text(r.text().replace("worktrees=.worktrees/t/", "worktrees=.worktrees/t|x/"), encoding="utf-8")
        git(r.root, "commit", "-qam", "run setting")
        before = self.snapshot(r), (r.root / DECISIONS).read_bytes()
        with raw:
            for args, defect in ((("decide", "use the `x flag", "--by", "author", "--reason", "y"),
                                  "decisions.md: malformed row"),
                                 (("start", "N1"), "graph.md: malformed node row")):
                with self.subTest(command=args[0]):
                    code, out = r.cli(*args)
                    self.assertEqual(code, 1, out)
                    self.assertIn(defect, out)
                    self.assertIn(f"{args[0]}: the result is not a valid graph; nothing is written", out)
                    self.assertEqual((self.snapshot(r), (r.root / DECISIONS).read_bytes()), before)

    def test_an_old_log_entry_is_a_note_not_a_refusal(self):
        old = (dt.date.today() - dt.timedelta(days=wg.LOG_WINDOW_DAYS + 5)).isoformat()
        r = self.repo(log=[(old, "Graph created.")])
        code, out = r.cli("log", "an entry")
        self.assertEqual(code, 0, out)
        self.assertIn("run archive and commit it", out)
        self.assertEqual(r.subjects()[0], "work: log")

    def test_a_failed_keep_is_recorded_for_a_row_at_the_cap(self):
        r = self.padded(wg.ROW_CAP, refs="wt .worktrees/old/N1; attempts=9")
        self.assertEqual(r.cli("start", "N1")[0], 0)
        r.commit(r.wt("N1"), {"wrong.txt": "x\n"})
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 1, out)
        self.assertIn("N1: attempt 10 failed: acceptance exit 1", out)
        self.assertEqual(r.row("N1").refs, "wt .worktrees/t/N1; attempts=10")
        self.assertLessEqual(len(r.row("N1").line), wg.ROW_CAP)
        self.assertIn((TODAY, "N1 attempt 10: keep failed: acceptance exit 1"), wg.load(r.graph).log)
        self.valid(r)

    def test_start_keeps_the_attempt_count(self):
        r = self.repo(rows=[row("N1", refs="wt .worktrees/old/N1; attempts=2"), row("N2", "N1")])
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 0, out)
        self.assertEqual(r.row("N1").refs, "wt .worktrees/t/N1; attempts=2")
        r.commit(r.wt("N1"), {"wrong.txt": "x\n"})
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 1, out)
        self.assertEqual(r.row("N1").state, "IN-PROGRESS")
        self.assertEqual(r.row("N1").refs, "wt .worktrees/t/N1; attempts=3")


class CommitFailureTests(RunCase):
    """A commit that fails leaves every file as it was before the command, and nothing staged."""

    HOOK = "#!/bin/sh\necho 'hook: the commit is refused' >&2\nexit 1\n"

    def state(self, r):
        # The work branch, the graph files, the index and the working tree. (keep merges the work
        # branch into the node branch before it grades: the node branch is not part of this state.)
        path = r.root / DECISIONS
        return (r.head(), r.text(), path.read_bytes() if path.is_file() else None,
                git(r.root, "diff", "--cached", "--name-only"), git(r.root, "status", "--porcelain"), r.branches())

    def two_failed(self):
        r = self.started(decisions=ledger(decision("D1"), decision("D2", "cache by path", state="proposed")))
        r.commit(r.wt("N1"), {"wrong.txt": "x\n"})
        self.assertEqual([r.cli("keep", "N1")[0] for _ in range(2)], [1, 1])
        return r

    def test_each_command_puts_its_files_back(self):
        r = self.two_failed()
        hook = r.hook(r.root, "pre-commit", self.HOOK)
        before = self.state(r)
        for args in (("log", "an entry"), DECIDE, ("approve", "D2", "--words", "yes"),
                     ("keep", "N1")):
            with self.subTest(command=args[0]):
                code, out = r.cli(*args)
                self.assertEqual(code, 1, out)
                self.assertIn("the commit failed", out)
                self.assertIn("hook: the commit is refused", out)
                self.assertIn("nothing is committed", out)
                self.assertEqual(self.state(r), before)
        self.assertIn("no attempt is counted", out)  # the third failed keep
        self.assertEqual(r.row("N1").refs, "wt .worktrees/t/N1; attempts=2")
        self.assertEqual(r.row("N1").state, "IN-PROGRESS")
        hook.unlink()
        self.assertEqual(r.cli("keep", "N1")[0], 1)
        self.assertEqual(r.changed(), [GRAPH])

    def test_a_ledger_that_decide_would_create_is_removed(self):
        r = self.repo(decisions=None)
        r.hook(r.root, "pre-commit", self.HOOK)
        before = self.snapshot(r)
        for args in (DECIDE,):
            code, out = r.cli(*args)
            self.assertEqual(code, 1, out)
            self.assertIn("the commit failed", out)
            self.assertFalse((r.root / DECISIONS).exists())
            self.assertEqual(git(r.root, "diff", "--cached", "--name-only"), "")
            self.assertEqual(self.snapshot(r), before)


class LedgerGuardTests(RunCase):
    MESSAGE = "decisions.md has uncommitted changes; commit or discard them first"

    def dirty(self, kind):
        r = self.repo(decisions=None if kind == "untracked" else ledger(
            decision("D1"), decision("D2", "cache by path", state="proposed")))
        text = ledger(decision("D1"), decision("D2", "cache by path", state="proposed"),
                      decision("D3", "by hand", state="proposed"))
        (r.root / DECISIONS).write_text(text, encoding="utf-8")
        if kind == "staged":
            git(r.root, "add", "--", DECISIONS)
        return r

    def test_decide_and_approve_refuse_a_ledger_with_uncommitted_changes(self):
        for kind in ("unstaged", "staged", "untracked"):
            r = self.dirty(kind)
            before = self.snapshot(r), (r.root / DECISIONS).read_bytes()
            for args in (DECIDE, (*DECIDE, "--dry-run"), ("approve", "D2", "--words", "yes"),
                         ("approve", "all", "--words", "yes")):
                with self.subTest(kind=kind, command=args[0]):
                    code, out = r.cli(*args)
                    self.assertEqual(code, 1, out)
                    self.assertIn(self.MESSAGE, out)
                    self.assertEqual((self.snapshot(r), (r.root / DECISIONS).read_bytes()), before)
            self.assertEqual(r.cli("log", "an entry")[0], 0)  # a command that leaves the ledger alone runs

    def test_dirty_graph_refused_by_graph_editing_commands(self):
        r = self.started()
        r.commit(r.wt("N1"), {"done.txt": "x\n"})
        r.graph.write_text(r.text() + "\n", encoding="utf-8")
        for args in (("start", "N2"), ("keep", "N1"), ("log", "entry"), ("drop", "N1", "--reason", "see D2")):
            with self.subTest(command=args[0]):
                code, out = r.cli(*args)
                self.assertEqual(code, 1, out)
                self.assertIn("graph.md has uncommitted changes", out)


class DropTests(RunCase):
    def test_drop_in_progress_removes_checkout_and_warns_stuck(self):
        r = self.started()
        r.commit(r.wt("N1"), {"wip.txt": "x\n"})
        code, out = r.cli("drop", "N1", "--reason", "see D2", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertEqual(r.row("N1").state, "IN-PROGRESS")
        code, out = r.cli("drop", "N1", "--reason", "see D2")
        self.assertEqual(code, 0, out)
        self.assertEqual(r.row("N1").state, "DROPPED(see D2)")
        self.assertEqual(r.row("N1").refs, "attempts=0")
        self.assertFalse(r.wt("N1").exists())
        self.assertNotIn("work--N1", r.branches())
        self.assertIn("stuck: N2 (depends on DROPPED N1)", out.splitlines())
        self.assertEqual(r.subjects()[0], "work(N1): drop")
        # Already closed node is refused.
        code, out = r.cli("drop", "N1", "--reason", "again")
        self.assertEqual(code, 1)
        self.assertIn("already", out)


class StandaloneLedgerTests(RunCase):
    def test_decide_and_approve_on_decisions_md_without_graph(self):
        r = self.repo(decisions=None)
        # Remove graph.md (simulates define-work before plan-work, or deliver-work after close).
        git(r.root, "rm", "-q", "-r", GRAPH_DIR)
        git(r.root, "commit", "-q", "-m", "no graph yet")
        decisions = r.root / DECISIONS
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main(["decide", str(decisions), "use json", "--by", "author", "--reason", "simpler"])
        self.assertEqual(code, 0, out.getvalue())
        self.assertTrue(decisions.is_file())
        self.assertEqual(r.subjects()[0], "work: decide D2")
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main(["approve", str(decisions), "D2", "--words", "yes"])
        self.assertEqual(code, 0, out.getvalue())
        self.assertEqual(r.subjects()[0], "work: approve D2")
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main(["check", str(decisions)])
        self.assertEqual(code, 0, out.getvalue())

class ParserTests(RunCase):
    """Removed commands and flags are not accepted."""

    def test_removed_commands_and_flags_are_rejected(self):
        r = self.repo()
        before = self.snapshot(r)
        for args in (("reopen", "N1", "--reason", "x"), ("need", "a request"),
                     ("start", "N1", "--green-at-base", "x"), ("keep", "N1", "--review", "x"),
                     ("brief", "N1", "--kind", "followup"), ("brief", "--kind", "review", "--since", "HEAD"),
                     ("brief", "--kind", "review", "--findings", "f.md"),
                     ("decide", "x", "--by", "lead", "--reason", "y"), ("decide", "x", "--by", "author"),
                     ("approve", "D1")):
            with self.subTest(args=args):
                err = io.StringIO()
                with redirect_stderr(err), self.assertRaises(SystemExit) as raised:
                    r.cli(*args)
                self.assertEqual(raised.exception.code, 2)
                self.assertEqual(self.snapshot(r), before)
        with redirect_stderr(io.StringIO()), self.assertRaises(SystemExit) as raised:
            r.cli("block", "N1", "--reason", "x")
        self.assertEqual(raised.exception.code, 2)
        self.assertNotIn("block", run.COMMANDS)
        self.assertEqual(sorted(run.COMMANDS), ["approve", "brief", "decide", "drop", "keep", "log", "report", "start"])
        for gone in ("reopen", "need <", "green-at-base", "--review", "followup", "risk", "re-plan", "Needs operator",
                     "Operator decisions"):
            self.assertNotIn(gone, run.__doc__ + run.USAGE + wg.__doc__)


PROBES = ("probe:",
          "- Every entry point that reaches the changed code.",
          "- The state left when a write fails partway.",
          "- Which component owns each piece of state the change touches.",
          "- Malformed input at each boundary the change adds.",
          "- The seams with recently merged work.")


class BriefTests(RunCase):
    def two_nodes(self, **kw):
        r = self.repo(
            rows=[row("N1", state="DONE", refs="abc1234"), row("N2", "N1")],
            nodes={"N1": contract(produces="`parse(path)`"),
                   "N2": contract(files="`src/b.py`", consumes="`parse` (N1)")},
            files={"REVIEW.md": "# Review rules\n",
                   "docs/agents/profile.md": "- **keep-check:** `cargo check --workspace`\n- **floor:** `make floor`\n"},
            **kw)
        self.assertEqual(r.cli("start", "N2")[0], 0)
        return r

    def test_implement_brief_is_pointers(self):
        r = self.two_nodes()
        code, out = r.cli("brief", "N2", "--kind", "implement")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        for line in ("brief: implement N2 — Node N2",
                     f"repo: {r.root}",
                     f"node: {GRAPH_DIR}/nodes/N2.md",
                     f"graph: {GRAPH} (read the header)",
                     "spec: spec.md",
                     f"decisions: {DECISIONS}",
                     f"consumes from N1: {GRAPH_DIR}/nodes/N1.md",
                     f"checkout: {r.wt('N2')}",
                     "branch: work--N2",
                     "review rules: REVIEW.md",
                     f"acceptance: {RED}",
                     "keep-check: `cargo check --workspace`"):
            self.assertIn(line, lines)
        self.assertNotIn("## Plan", out)  # pointers, not pasted content
        self.assertNotIn("Find defects", out)
        self.assertNotIn("risk", out)
        self.assertFalse(any(line.startswith(("severity:", "floor:", "diff:")) for line in lines), out)

    def test_implement_brief_has_the_rules_the_probes_and_the_output_contract(self):
        r = self.two_nodes()
        code, out = r.cli("brief", "N2", "--kind", "implement")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        rules = ["- Check the contract's Premises against the live code first.",
                 "- Work test-first. Keep the failing output and the passing output.",
                 "- Run the node's Acceptance yourself before you report.",
                 "- Run only the checks that cover the files you touched, not the full floor.",
                 "- No stubs, no TODOs, no fake implementations.",
                 "- Do not edit graph.md, history.md, backlog.md, decisions.md or the node's contract.",
                 "- Change no dependency and no lockfile unless the contract names it.",
                 "- Start no agent.",
                 "- A defect that does not stop the Acceptance is reported, not fixed: no new scope."]
        at = lines.index("rules:")
        self.assertEqual(lines[at:at + len(rules) + 1], ["rules:", *rules])
        at = lines.index("probe:")
        self.assertEqual(tuple(lines[at:at + len(PROBES)]), PROBES)
        at = lines.index("report:")
        self.assertEqual(lines[at:], ["report:", "- status", "- commits", "- the Acceptance output",
                                      "- each finding with its file and line"])
        self.assertLess(lines.index("rules:"), lines.index("probe:"))
        self.assertLess(lines.index("probe:"), lines.index("report:"))

    def test_triage_brief_has_the_expectation_the_attempts_and_the_report(self):
        r = self.two_nodes()
        r.commit(r.wt("N2"), {"wrong.txt": "x\n"})
        for _ in range(2):
            self.assertEqual(r.cli("keep", "N2")[0], 1)
        before = self.snapshot(r)
        code, out = r.cli("brief", "N2", "--kind", "triage")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        for line in ("brief: triage N2 — Node N2",
                     f"node: {GRAPH_DIR}/nodes/N2.md",
                     "spec: spec.md",
                     f"decisions: {DECISIONS}",
                     f"acceptance: {RED}",
                     "attempts (what has been tried):",
                     f"- {TODAY} N2 attempt 1: keep failed: acceptance exit 1",
                     f"- {TODAY} N2 attempt 2: keep failed: acceptance exit 1",
                     "rules:", "report:", "- root cause:", "- proposed solution:"):
            self.assertIn(line, lines)
        self.assertTrue(any(line.startswith("failure: the controller appends") for line in lines), out)
        for perspective in ("mechanical problem", "implementation problem", "judgment problem", "design problem"):
            self.assertIn(perspective, out)
        self.assertIn("Do not repeat a solution already tried in the Log", out)
        self.assertIn("recommend an `open` row", out)
        self.assertIn("- Edit no file. Start no agent.", lines)
        self.assertEqual(lines[lines.index("report:"):], ["report:", "- root cause:", "- proposed solution:"])
        self.assertEqual(self.snapshot(r), before)  # the brief edits no file

    def test_triage_brief_reads_the_attempts_archived_to_history(self):
        old = (dt.date.today() - dt.timedelta(days=wg.LOG_WINDOW_DAYS + 5)).isoformat()
        r = self.two_nodes()
        self.assertEqual(r.cli("log", "N2 attempt 1: use a cache; acceptance exit 1")[0], 0)
        r.graph.write_text(r.text().replace(f"| {TODAY} | N2 attempt 1", f"| {old} | N2 attempt 1"), encoding="utf-8")
        code, out = r.cli("archive")
        self.assertEqual(code, 0, out)
        git(r.root, "add", "-A")
        git(r.root, "commit", "-q", "-m", "archive")
        self.assertNotIn("N2 attempt 1", r.text())
        self.assertIn("N2 attempt 1", (r.graph.parent / "history.md").read_text(encoding="utf-8"))
        self.assertEqual(r.cli("log", "N2 attempt 2: use a lock; exit 1")[0], 0)
        code, out = r.cli("brief", "N2", "--kind", "triage")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertIn(f"- {old} N2 attempt 1: use a cache; acceptance exit 1", lines)
        self.assertIn(f"- {TODAY} N2 attempt 2: use a lock; exit 1", lines)
        self.assertLess(lines.index(f"- {old} N2 attempt 1: use a cache; acceptance exit 1"),
                        lines.index(f"- {TODAY} N2 attempt 2: use a lock; exit 1"))
        self.assertFalse(any("none in the Log" in line for line in lines), out)

    def test_triage_brief_needs_a_node_id(self):
        r = self.two_nodes()
        code, out = r.cli("brief", "--kind", "triage")
        self.assertEqual(code, 1)
        self.assertIn("brief: triage needs a node id", out)

    def test_brief_of_a_node_that_is_not_started(self):
        r = self.repo()
        code, out = r.cli("brief", "N1", "--kind", "implement")
        self.assertEqual(code, 0, out)
        self.assertIn("checkout: not started (run start N1)", out.splitlines())
        self.assertFalse(any(line.startswith("review rules:") or line.startswith("keep-check:")
                             for line in out.splitlines()))

    def test_kind_and_id_must_fit(self):
        r = self.two_nodes()
        code, out = r.cli("brief", "--kind", "implement")
        self.assertEqual(code, 1)
        self.assertIn("brief: implement needs a node id", out)
        code, out = r.cli("brief", "N2", "--kind", "review")
        self.assertEqual(code, 1)
        self.assertIn("brief: review takes no node id: it covers the whole branch", out)

    def reviewed(self):
        r = self.two_nodes()
        r.graph.write_text(r.text().replace("**Authority:** spec.md", "**Authority:** spec.md, `docs/design.md`"),
                           encoding="utf-8")
        r.commit(r.root, {"docs/design.md": "# design\n"}, "design")
        git(r.root, "branch", "main", "HEAD~1")
        r.commit(r.root, {"src/a.py": "x = 1\n"}, "more work")
        return r

    def test_review_brief_is_pointers_for_the_whole_branch(self):
        r = self.reviewed()
        base = git(r.root, "rev-parse", "--short", "main")
        code, out = r.cli("brief", "--kind", "review")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        for line in ("brief: review — the branch work",
                     f"repo: {r.root}",
                     f"graph: {GRAPH} (read the header)",
                     "spec: spec.md",
                     "spec: docs/design.md",
                     f"decisions: {DECISIONS}",
                     "review rules: REVIEW.md",
                     f"diff: git -C {r.root} diff {base}..HEAD",
                     "floor: `make floor`"):
            self.assertIn(line, lines)
        self.assertFalse(any(line.startswith(("node:", "acceptance:", "checkout:", "keep-check:", "report:"))
                             for line in lines), out)
        self.assertNotIn("# design", out)  # pointers, not pasted content

    def test_review_brief_has_the_severity_scale_the_rules_and_the_probes(self):
        r = self.reviewed()
        code, out = r.cli("brief", "--kind", "review")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        fixed = ["severity:",
                 "- high: a wrong result; lost data; a leaked secret or leaked data; a blocked rollback; "
                 "a behaviour the approved design requires that is missing or wrong.",
                 "- medium: a real defect that is none of these.",
                 "- low: text, names, style, test strength, spec wording.",
                 "rules:",
                 "- Find defects. Do not approve.",
                 "- Give each finding its location (file:line), the failure it causes, the evidence and a proposed "
                 "severity.",
                 "- Start no agent.",
                 "- Run no mutation test.",
                 "- Do not attack the test harness.",
                 "- The design and the contracts are frozen: report a mismatch, do not propose a rewrite of them.",
                 *PROBES]
        at = lines.index("severity:")
        self.assertEqual(lines[at:], fixed)

    def test_review_brief_range_uses_the_default_branch_of_origin(self):
        r = self.two_nodes()
        r.add_origin(head="trunk")
        git(r.root, "push", "-q", "origin", "work~1:refs/heads/trunk")
        git(r.root, "fetch", "-q", "origin")
        base = git(r.root, "rev-parse", "--short", "work~1")
        code, out = r.cli("brief", "--kind", "review")
        self.assertEqual(code, 0, out)
        self.assertIn(f"diff: git -C {r.root} diff {base}..HEAD", out.splitlines())

    def test_review_brief_without_a_default_branch_is_refused(self):
        r = self.two_nodes()
        code, out = r.cli("brief", "--kind", "review")
        self.assertEqual(code, 1)
        self.assertIn("brief: no default branch found", out)

    def test_review_brief_without_the_optional_files(self):
        r = self.repo(decisions=None)
        git(r.root, "branch", "main")
        code, out = r.cli("brief", "--kind", "review")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertIn("decisions: none (no decisions.md)", lines)
        self.assertFalse(any(line.startswith(("review rules:", "floor:")) for line in lines), out)


class ReportTests(RunCase):
    def graph(self):
        return self.repo(
            rows=[row("N1", state="DONE", refs="abc1234; acceptance pass"),
                  row("N2", state="IN-PROGRESS"), row("N3")],
            nodes={"N2": contract(), "N3": contract()},
            sections=("## Needs operator\n\n- 2026-11-28 an old request\n\n"
                      "## Operator decisions\n\n- an old entry without a date\n\n"),
            decisions=ledger(decision("D1"), decision("D2", "cache by path", state="proposed"),
                             decision("D3", "N2 needs a schema choice", state="open"),
                             decision("D4", "old", state="replaced by D5"), decision("D5", "new", by="operator")))

    def test_report_without_gh(self):
        r = self.graph()
        self.assertEqual(r.cli("log", f"completion review: {r.head()[:10]}")[0], 0)
        with mock.patch.object(run.shutil, "which", return_value=None):
            code, out = r.cli("report")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        for line in ("states: TODO 1 · IN-PROGRESS 1 · DONE 1 · DROPPED 0",
                     "closed: N1 abc1234",
                     "decision proposed: D2 cache by path",
                     "decision open: D3 N2 needs a schema choice",
                     "decisions: approved 2 · proposed 1 · open 1 · replaced 1",
                     "work branch: work",
                     "pushed: no (no upstream and no origin branch)",
                     "pull request: no pull request"):
            self.assertIn(line, lines)
        self.assertEqual(sum(line.startswith("decision ") for line in lines), 2)
        self.assertFalse(any(line.startswith(("needs operator", "operator decision", "author's call"))
                             for line in lines), out)
        reviewed = next(line for line in lines if line.startswith("last reviewed head:"))
        self.assertIn("not HEAD", reviewed)
        self.assertIn("1 commit since, graph files only", reviewed)

    def test_report_without_a_ledger(self):
        r = self.repo(decisions=None)
        with mock.patch.object(run.shutil, "which", return_value=None):
            code, out = r.cli("report")
        self.assertEqual(code, 0, out)
        self.assertIn("decisions: none (no decisions.md)", out.splitlines())
        self.assertFalse(any(line.startswith("decision ") for line in out.splitlines()), out)

    def test_report_names_the_graph_and_has_no_link_without_github(self):
        r = self.graph()
        r.add_origin()
        with mock.patch.object(run.shutil, "which", return_value=None):
            code, out = r.cli("report")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertIn(f"graph: {GRAPH}", lines)
        self.assertIn("not run: —", lines)
        self.assertFalse(any(line.startswith(("branch link:", "backlog:")) for line in lines), out)

    def test_report_branch_link_for_a_github_origin(self):
        for url in ("https://github.com/acme/widgets.git", "https://github.com/acme/widgets",
                    "git@github.com:acme/widgets.git", "ssh://git@github.com/acme/widgets.git"):
            with self.subTest(url=url):
                r = self.graph()
                git(r.root, "remote", "add", "origin", url)
                with mock.patch.object(run.shutil, "which", return_value=None):
                    code, out = r.cli("report")
                self.assertEqual(code, 0, out)
                self.assertIn("branch link: https://github.com/acme/widgets/tree/work", out.splitlines())

    def test_report_backlog_and_log_entries(self):
        r = self.repo(
            rows=[row("N1")], nodes={"N1": contract()},
            log=[(TODAY, "Graph created."),
                 (TODAY, "N1: author's call: the cache key is the path; the spec leaves it open"),
                 (TODAY, "floor: not run (no network in the sandbox)"),
                 (TODAY, "N1: Author's call: retries stay at 2")])
        # The form that every repo accepts: the rows sit in a node table under `## Nodes`.
        backlog = [row("F1", state="TODO", capability="—").replace("Node F1", "rename `parse` (src/a.py:3)"),
                   row("F2", state="TODO", capability="—").replace("Node F2", "one more test for the empty file")]
        r.commit(r.root, {f"{GRAPH_DIR}/backlog.md": "# Backlog\n\n## Nodes\n\n" + HEADER + "\n".join(backlog) + "\n"},
                 "backlog")
        with mock.patch.object(run.shutil, "which", return_value=None):
            code, out = r.cli("report")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        for line in ("backlog: # Backlog",
                     "backlog: ## Nodes",
                     f"backlog: {backlog[0]}",
                     f"backlog: {backlog[1]}",
                     f"not run: {TODAY} floor: not run (no network in the sandbox)"):
            self.assertIn(line, lines)
        self.assertEqual(sum(line.startswith("backlog: ") for line in lines), 6)
        self.assertEqual(sum(line.startswith("not run: ") for line in lines), 1)
        self.assertFalse(any(line.startswith("author's call") for line in lines), out)

    def test_report_reviewed_head_is_head(self):
        r = self.graph()
        head = r.head()
        lines = r.text().replace("| Graph created. |", f"| Graph created. |\n| {TODAY} | completion review: {head[:12]} |")
        r.graph.write_text(lines, encoding="utf-8")  # not committed: HEAD stays the reviewed head
        with mock.patch.object(run.shutil, "which", return_value=None):
            code, out = r.cli("report")
        self.assertEqual(code, 0, out)
        self.assertIn(f"last reviewed head: {head[:12]} (HEAD)", out.splitlines())

    def test_report_ahead_count_and_pull_request(self):
        r = self.graph()
        r.add_origin()
        git(r.root, "push", "-q", "-u", "origin", "work")
        r.commit(r.root, {"a.txt": "x\n"}, "one more")
        bin_dir = r.tmp / "bin"
        bin_dir.mkdir()
        gh = bin_dir / "gh"
        gh.write_text(
            "#!/bin/sh\n"
            "echo '{\"number\": 7, \"url\": \"https://example.invalid/pr/7\", \"state\": \"OPEN\", \"isDraft\": false,"
            " \"mergeable\": \"MERGEABLE\", \"mergeStateStatus\": \"CLEAN\", \"statusCheckRollup\":"
            " [{\"conclusion\": \"SUCCESS\"}, {\"conclusion\": \"FAILURE\"}, {\"state\": \"PENDING\"}]}'\n",
            encoding="utf-8")
        gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
        with mock.patch.dict(os.environ, {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}):
            code, out = r.cli("report")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        self.assertIn("pushed: no (1 ahead of origin/work)", lines)
        self.assertIn("pull request: #7 OPEN · draft no · mergeable MERGEABLE · merge state CLEAN · "
                      "checks FAILURE 1, PENDING 1, SUCCESS 1 · https://example.invalid/pr/7", lines)
        self.assertIn("last reviewed head: none", lines)

    def test_report_no_pull_request_when_gh_fails(self):
        r = self.graph()
        bin_dir = r.tmp / "bin"
        bin_dir.mkdir()
        gh = bin_dir / "gh"
        gh.write_text("#!/bin/sh\necho 'no pull requests found' >&2\nexit 1\n", encoding="utf-8")
        gh.chmod(gh.stat().st_mode | stat.S_IXUSR)
        with mock.patch.dict(os.environ, {"PATH": f"{bin_dir}{os.pathsep}{os.environ['PATH']}"}):
            code, out = r.cli("report")
        self.assertEqual(code, 0, out)
        self.assertIn("pull request: no pull request", out.splitlines())

    def test_floor_falls_back_to_graph_verification_floor(self):
        r = self.repo(sections="## Verification floor\n\n- rust: `cargo test --workspace`\n\n")
        git(r.root, "branch", "main")
        with mock.patch.object(run.shutil, "which", return_value=None):
            code, out = r.cli("report")
        self.assertEqual(code, 0, out)
        self.assertIn("floor: rust: `cargo test --workspace`", out.splitlines())
        code, out = r.cli("brief", "--kind", "review")
        self.assertEqual(code, 0, out)
        self.assertIn("floor: rust: `cargo test --workspace`", out.splitlines())

    def test_report_handles_gh_timeout(self):
        r = self.graph()
        real, seen = subprocess.run, []

        def fake(argv, *args, **kw):
            if argv and argv[0] == "gh":
                seen.append(kw.get("timeout"))
                raise subprocess.TimeoutExpired(argv, kw.get("timeout", 0))
            return real(argv, *args, **kw)

        with mock.patch.object(run.shutil, "which", return_value="/usr/bin/gh"), \
             mock.patch.object(run.subprocess, "run", fake):
            code, out = r.cli("report")
        self.assertEqual(code, 0, out)
        self.assertEqual(seen, [run.GH_TIMEOUT])
        self.assertIn("pull request: no pull request", out.splitlines())


class CitationTests(RunCase):
    """`check` refuses a header rule that cites nothing a reader can open or date."""

    def defects(self, extra_header="", sections="", files=None):
        r = self.repo(rows=[row("N1")], nodes={"N1": contract()}, extra_header=extra_header,
                      sections=sections, files=files)
        return wg.check(wg.load(r.graph))

    def test_rule_without_a_citation_refused(self):
        for key in ("Workflows", "Hygiene", "Findings", "Ledger"):
            with self.subTest(key=key):
                defects = self.defects(f"**{key}:** blocks loop=F-1..F-99 run the cleanup after each node\n")
                self.assertTrue(any(d.startswith(f"{key}: rule without a citation: ") for d in defects), defects)

    def test_instruction_file_is_a_citation(self):
        for name in ("CLAUDE.md", "AGENTS.md", "REVIEW.md", "CONTRIBUTING.md", "CONTRIBUTING", "sub/CLAUDE.md",
                     ".github/workflows/ci.yml", ".claude/rules/commits.md", "docs/agents/profile.md"):
            with self.subTest(name=name):
                self.assertEqual(self.defects(f"**Hygiene:** `scripts/clean.sh check` — {name}\n",
                                              files={name: "# rules\n"}), [])

    def test_other_existing_file_is_not_a_citation(self):
        for name in ("README.md", "scripts/clean.sh", "docs/notes.md", "docs/CLAUDE.md.bak", "docs/agents.md"):
            with self.subTest(name=name):
                defects = self.defects(f"**Hygiene:** run the cleanup after each node — {name}\n",
                                       files={name: "# text\n"})
                self.assertTrue(any(d.startswith("Hygiene: rule without a citation") for d in defects), defects)

    def test_file_the_authority_line_names_is_a_citation(self):
        self.assertEqual(self.defects("**Hygiene:** run the cleanup after each node — spec.md §2\n"), [])
        defects = self.defects("**Hygiene:** run the cleanup after each node — other.md §2\n",
                               files={"other.md": "# other\n"})
        self.assertTrue(any(d.startswith("Hygiene: rule without a citation") for d in defects), defects)

    def test_authority_can_name_a_file_in_the_graph_directory(self):
        r = self.repo(rows=[row("N1")], nodes={"N1": contract()},
                      extra_header="**Hygiene:** run the cleanup after each node — design.md §4\n",
                      files={f"{GRAPH_DIR}/design.md": "# design\n"})
        self.assertTrue(any(d.startswith("Hygiene: rule without a citation") for d in wg.check(wg.load(r.graph))))
        r.graph.write_text(r.text().replace("**Authority:** spec.md", f"**Authority:** spec.md, `{GRAPH_DIR}/design.md`"),
                           encoding="utf-8")
        self.assertEqual(wg.check(wg.load(r.graph)), [])

    def test_instruction_file_in_the_graph_directory_is_not_a_citation(self):
        defects = self.defects(f"**Hygiene:** run the cleanup after each node — {GRAPH_DIR}/CLAUDE.md\n",
                               files={f"{GRAPH_DIR}/CLAUDE.md": "# rules\n"})
        self.assertTrue(any(d.startswith("Hygiene: rule without a citation") for d in defects), defects)

    def test_old_format_graph_gives_the_citation_defects(self):
        # A graph written before the citation format: rules dated by the operator, with no quotation.
        defects = self.defects(
            "**Workflows:** a pull request after every row (operator, 2026-11-21)\n"
            "**Hygiene:** `scripts/clean.sh check` after each node — operator, 2026-11-21\n",
            sections="## Global constraints\n\n- Never force push (operator, 2026-11-21)\n\n",
            files={"scripts/clean.sh": "#!/bin/sh\n"})
        self.assertEqual(sorted(d.split(": ", 2)[:2] for d in defects),
                         [["Global constraints", "rule without a citation"],
                          ["Hygiene", "rule without a citation"],
                          ["Workflows", "rule without a citation"]], defects)

    def test_file_under_the_graph_directory_is_not_a_citation(self):
        defects = self.defects(f"**Hygiene:** run the cleanup — {GRAPH_DIR}/nodes/N1.md, nodes/N1.md\n")
        self.assertTrue(any(d.startswith("Hygiene: rule without a citation") for d in defects), defects)

    def test_missing_file_is_not_a_citation(self):
        defects = self.defects("**Workflows:** commit rules — docs/absent.md\n")
        self.assertTrue(any(d.startswith("Workflows: rule without a citation") for d in defects), defects)

    def test_quotation_with_a_date_is_a_citation(self):
        self.assertEqual(
            self.defects('**Workflows:** commits — operator 2026-11-20: "a pull request after every row"\n'), [])

    def test_quotation_without_a_date_refused(self):
        defects = self.defects('**Workflows:** commits — operator: "a pull request after every row"\n')
        self.assertTrue(any(d.startswith("Workflows: rule without a citation") for d in defects), defects)

    def test_date_without_a_quotation_refused(self):
        defects = self.defects("**Hygiene:** scripts/none.sh check (operator order 2026-09-16)\n")
        self.assertTrue(any(d.startswith("Hygiene: rule without a citation") for d in defects), defects)

    def test_global_constraints_items(self):
        sections = ("## Global constraints\n\n"
                    "- Every skill follows the standard — spec.md §3\n"
                    "- Never write git config from a worktree\n"
                    '- No force push — operator, 2026-11-02: "do not\n  force push"\n\n')
        defects = self.defects(sections=sections)
        self.assertEqual(len(defects), 1, defects)
        self.assertTrue(defects[0].startswith("Global constraints: rule without a citation"), defects)
        self.assertIn("Never write git config from a worktree", defects[0])

    def test_session_memory_is_not_a_citation(self):
        defects = self.defects(
            '**Hygiene:** run the cleanup — session memory, 2026-11-02: "clean after each node"\n',
            sections="## Global constraints\n\n- TDD always — spec.md (Session Memory of the lead)\n\n")
        self.assertEqual(sorted(d.split(": ", 2)[:2] for d in defects),
                         [["Global constraints", "session memory is not a citation"],
                          ["Hygiene", "session memory is not a citation"]], defects)

    def test_unused_header_line_is_not_a_rule(self):
        self.assertEqual(self.defects("**Hygiene:** —\n**Next:** N1\n"), [])


if __name__ == "__main__":
    unittest.main()
