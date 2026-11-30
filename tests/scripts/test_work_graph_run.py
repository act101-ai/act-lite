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
from contextlib import redirect_stdout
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

    def __init__(self, rows, nodes, extra_header="", sections="", files=None, log=None):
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

    def add_origin(self):
        origin = self.tmp / "origin.git"
        git(self.tmp, "init", "-q", "--bare", "-b", "main", str(origin))
        git(self.root, "remote", "add", "origin", str(origin))
        return origin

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

    def test_red_at_start_opens_the_node(self):
        r = self.repo()
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 0, out)
        self.assertTrue((r.wt("N1") / "spec.md").is_file())
        self.assertEqual(git(r.wt("N1"), "branch", "--show-current"), "work--N1")
        node = r.row("N1")
        self.assertEqual(node.state, "IN-PROGRESS")
        self.assertEqual(node.refs, "wt .worktrees/t/N1; risk=no; attempts=0")
        self.assertEqual(r.subjects()[:2], ["work(N1): start", "init"])
        self.assertEqual(r.changed(), [GRAPH])
        self.assertEqual(git(r.root, "status", "--porcelain"), "")
        for line in ("node: N1", "branch: work--N1", "worktree: .worktrees/t/N1", "risk: no", "acceptance: red"):
            self.assertIn(line, out.splitlines())

    def test_node_checkout_holds_the_start_commit(self):
        r = self.started()
        self.assertEqual(r.head("work--N1"), r.head("work"))

    def test_green_at_base_refused_and_undone(self):
        r = self.repo(nodes={"N1": contract(acceptance="`true` → exit 0"), "N2": contract()})
        before = self.snapshot(r)
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 1)
        self.assertIn("the check grades nothing", out)
        self.assertFalse(r.wt("N1").exists())
        self.assertEqual(self.snapshot(r), before)

    def test_green_at_base_accepted_with_reason(self):
        r = self.repo(nodes={"N1": contract(acceptance="`true` → exit 0"), "N2": contract()})
        code, out = r.cli("start", "N1", "--green-at-base", "characterization test of existing code")
        self.assertEqual(code, 0, out)
        self.assertEqual(r.row("N1").state, "IN-PROGRESS")
        log = wg.load(r.graph).log
        self.assertIn((TODAY, "N1: green at base: characterization test of existing code"), log)
        self.assertIn("acceptance: green at base", out.splitlines())
        self.assertEqual(r.changed(), [GRAPH])

    def test_zero_executed_tests_is_red(self):
        r = self.repo(
            nodes={"N1": contract(acceptance="`echo '0 passed'` → pass"), "N2": contract()},
            files={"docs/agents/profile.md": "# Profile\n\n- **test-count:** `(\\d+) passed`\n"})
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 0, out)
        self.assertIn("acceptance: red", out.splitlines())
        self.assertIn("tests: 0", out.splitlines())

    def test_executed_tests_and_exit_zero_is_green(self):
        r = self.repo(
            nodes={"N1": contract(acceptance="`echo '2 passed; 3 passed'` → pass"), "N2": contract()},
            files={"docs/agents/profile.md": "- **test-count:** `(\\d+) passed`\n"})
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 1)
        self.assertIn("the check grades nothing", out)

    def test_risk_from_files(self):
        r = self.repo(
            rows=[row("N1"), row("N2"), row("N3")],
            nodes={"N1": contract(files="`src/auth/login.py`, `README.md`"),
                   "N2": contract(files="`src/ui/view.py`"),
                   "N3": contract(files="`deep/a/b/Cargo.lock`")},
            files={"docs/agents/risk-paths.txt": "# risk paths\nsrc/auth/**   **/Cargo.lock\n\n"})
        for id_, risk in (("N1", "yes"), ("N2", "no"), ("N3", "yes")):
            code, out = r.cli("start", id_)
            self.assertEqual(code, 0, out)
            self.assertIn(f"risk: {risk}", out.splitlines())
            self.assertIn(f"risk={risk};", r.row(id_).refs)

    def test_risk_list_is_the_union_with_the_default_branch(self):
        r = self.repo(nodes={"N1": contract(files="`src/auth/login.py`"), "N2": contract()},
                      files={"docs/agents/risk-paths.txt": "src/auth/**\n"})
        r.add_origin()
        git(r.root, "push", "-q", "origin", "work:main")
        git(r.root, "remote", "set-head", "origin", "main")
        r.commit(r.root, {"docs/agents/risk-paths.txt": "# emptied on the work branch\n"}, "weaken")
        code, out = r.cli("start", "N1")
        self.assertEqual(code, 0, out)
        self.assertIn("risk: yes", out.splitlines())

    def test_dry_run_changes_nothing(self):
        r = self.repo()
        before = self.snapshot(r)
        code, out = r.cli("start", "N1", "--dry-run")
        self.assertEqual(code, 0, out)
        self.assertIn("work--N1", out)
        self.assertFalse(r.wt("N1").exists())
        self.assertEqual(self.snapshot(r), before)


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
        self.assertEqual(r.row("N1").refs, "wt .worktrees/t/N1; risk=no; attempts=0")

    def test_node_branch_that_edits_graph_refused(self):
        for name in ("graph.md", "history.md", "backlog.md"):
            with self.subTest(name=name):
                r = self.started()
                r.commit(r.wt("N1"), {"done.txt": "x\n", f"{GRAPH_DIR}/{name}": "# edited by the node\n"})
                head = r.head()
                code, out = r.cli("keep", "N1")
                self.assertEqual(code, 1)
                self.assertIn(f"the node branch changes {GRAPH_DIR}/{name}", out)
                self.assertEqual(r.head(), head)
                self.assertEqual(r.row("N1").refs, "wt .worktrees/t/N1; risk=no; attempts=0")

    def test_risk_node_needs_a_review(self):
        r = self.started(nodes={"N1": contract(files="`src/auth/login.py`"), "N2": contract()},
                         files={"docs/agents/risk-paths.txt": "src/auth/**\n"})
        sha = r.commit(r.wt("N1"), {"done.txt": "x\n", "src/auth/login.py": "x = 1\n"})
        head = r.head()
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 1)
        self.assertIn("risk path: one node review is required", out)
        self.assertEqual(r.head(), head)
        self.assertEqual(r.row("N1").refs, "wt .worktrees/t/N1; risk=yes; attempts=0")
        code, out = r.cli("keep", "N1", "--review", "1 finding, fixed in the follow-up")
        self.assertEqual(code, 0, out)
        self.assertEqual(r.row("N1").refs, f"{sha}; acceptance pass; review: 1 finding, fixed in the follow-up")

    def test_risk_is_recomputed_from_the_real_diff(self):
        r = self.started(files={"docs/agents/risk-paths.txt": "src/auth/**\n"})
        self.assertIn("risk=no", r.row("N1").refs)
        r.commit(r.wt("N1"), {"done.txt": "x\n", "src/auth/session.py": "x = 1\n"})
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 1)
        self.assertIn("risk path: one node review is required", out)
        self.assertIn("src/auth/session.py", out)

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
        self.assertEqual(node.refs, "wt .worktrees/t/N1; risk=no; attempts=1")
        self.assertEqual(r.subjects()[:2], ["work(N1): attempt 1 failed", "another node landed"])
        self.assertEqual(r.changed(), [GRAPH])
        self.assertFalse((r.root / "done.txt").exists())
        self.assertTrue((r.wt("N1") / "poison.txt").is_file())  # the merged tree was the one graded
        self.assertIn("work--N1", r.branches())

    def test_merge_conflict_is_a_failed_attempt(self):
        r = self.started()
        r.commit(r.wt("N1"), {"done.txt": "node\n"})
        r.commit(r.root, {"done.txt": "work\n"}, "conflicting change")
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 1)
        self.assertIn("attempt 1 failed: merge conflict", out)
        self.assertEqual(git(r.wt("N1"), "status", "--porcelain"), "")
        self.assertIn("attempts=1", r.row("N1").refs)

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

    def test_third_failed_attempt_blocks_and_keeps_the_branch(self):
        r = self.started()
        node_tip = r.commit(r.wt("N1"), {"wrong.txt": "x\n"})
        codes = []
        for n in (1, 2):
            code, out = r.cli("keep", "N1")
            codes.append(code)
            self.assertEqual(r.row("N1").state, "IN-PROGRESS")
            self.assertEqual(r.row("N1").refs, f"wt .worktrees/t/N1; risk=no; attempts={n}")
            self.assertEqual(r.subjects()[0], f"work(N1): attempt {n} failed")
        code, out = r.cli("keep", "N1")
        self.assertEqual(codes + [code], [1, 1, 3])
        node = r.row("N1")
        self.assertEqual(node.state, "BLOCKED(3 attempts: acceptance exit 1)")
        self.assertEqual(node.refs, "wt .worktrees/t/N1; risk=no; attempts=3")
        self.assertEqual(r.subjects()[0], "work(N1): attempt 3 failed")
        self.assertEqual(r.changed(), [GRAPH])
        self.assertIn("work--N1", r.branches())
        self.assertTrue((r.wt("N1") / "wrong.txt").is_file())
        self.assertEqual(r.head("work--N1^{/impl}")[:len(node_tip)], node_tip)  # no commit was deleted
        events = [e for d, e in wg.load(r.graph).log if d == TODAY]
        self.assertTrue(any(e.startswith("N1: BLOCKED after 3 attempts: acceptance exit 1") and "work--N1" in e
                            for e in events), events)
        self.assertEqual(wg.check(wg.load(r.graph)), [])
        code, out = r.cli("keep", "N1")
        self.assertEqual(code, 1)
        self.assertIn("not IN-PROGRESS", out)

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
        pushed = r.head()
        self.assertEqual(r.cli("start", "N2")[0], 0)
        r.commit(r.wt("N2"), {"two.txt": "x\n"})
        code, out = r.cli("keep", "N2", "--no-push")
        self.assertEqual(code, 0, out)
        self.assertEqual(git(origin, "rev-parse", "work"), pushed)
        self.assertNotEqual(r.head(), pushed)


class BlockLogNeedTests(RunCase):
    def test_block_keeps_branch_and_worktree(self):
        r = self.started()
        code, out = r.cli("block", "N1", "--reason", "needs the staging database")
        self.assertEqual(code, 0, out)
        self.assertEqual(r.row("N1").state, "BLOCKED(needs the staging database)")
        self.assertIn((TODAY, "N1: BLOCKED: needs the staging database"), wg.load(r.graph).log)
        self.assertEqual(r.subjects()[0], "work(N1): block")
        self.assertEqual(r.changed(), [GRAPH])
        self.assertIn("work--N1", r.branches())
        self.assertTrue(r.wt("N1").is_dir())
        self.assertEqual(wg.check(wg.load(r.graph)), [])

    def test_block_needs_an_open_node(self):
        r = self.repo(rows=[row("N1", state="DONE", refs="abc1234")], nodes={})
        code, out = r.cli("block", "N1", "--reason", "x")
        self.assertEqual(code, 1)
        self.assertIn("N1 is DONE", out)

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

    def test_need_creates_the_section_before_the_log(self):
        r = self.repo()
        code, out = r.cli("need", "approve the risk path list")
        self.assertEqual(code, 0, out)
        text = r.text()
        self.assertIn(f"## Needs operator\n\n- {TODAY} approve the risk path list\n\n## Log\n", text)
        self.assertLess(text.index("## Nodes"), text.index("## Needs operator"))
        self.assertEqual(r.subjects()[0], "work: need")
        code, out = r.cli("need", "second request")
        self.assertEqual(code, 0, out)
        self.assertIn(f"- {TODAY} approve the risk path list\n- {TODAY} second request\n\n## Log\n", r.text())
        self.assertEqual(r.text().count("## Needs operator"), 1)
        self.assertEqual(wg.check(wg.load(r.graph)), [])

    def test_dry_run_changes_nothing(self):
        r = self.started()
        before = self.snapshot(r)
        for args in (("block", "N1", "--reason", "x"), ("log", "an entry"), ("need", "a request")):
            code, out = r.cli(*args, "--dry-run")
            self.assertEqual(code, 0, out)
            self.assertTrue(out.strip())
            self.assertEqual(self.snapshot(r), before)

    def test_invalid_graph_refused(self):
        r = self.repo(rows=[row("N1", "N9")], nodes={"N1": contract()})
        before = self.snapshot(r)
        for args in (("block", "N1", "--reason", "x"), ("log", "an entry"), ("need", "a request"),
                     ("keep", "N1"), ("brief", "N1", "--kind", "implement"), ("report",)):
            code, out = r.cli(*args)
            self.assertEqual(code, 1, args)
            self.assertIn("the graph is not valid", out)
        self.assertEqual(self.snapshot(r), before)


class BriefTests(RunCase):
    def two_nodes(self):
        r = self.repo(
            rows=[row("N1", state="DONE", refs="abc1234"), row("N2", "N1")],
            nodes={"N1": contract(produces="`parse(path)`"),
                   "N2": contract(files="`src/b.py`", consumes="`parse` (N1)")},
            files={"REVIEW.md": "# Review rules\n",
                   "docs/agents/profile.md": "- **keep-check:** `cargo check --workspace`\n"})
        self.assertEqual(r.cli("start", "N2")[0], 0)
        return r

    def test_implement_brief_is_pointers(self):
        r = self.two_nodes()
        code, out = r.cli("brief", "N2", "--kind", "implement")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        for line in (f"node: {GRAPH_DIR}/nodes/N2.md",
                     f"graph: {GRAPH} (read the header)",
                     f"consumes from N1: {GRAPH_DIR}/nodes/N1.md",
                     f"checkout: {r.wt('N2')}",
                     "branch: work--N2",
                     "review rules: REVIEW.md",
                     f"acceptance: {RED}",
                     "keep-check: `cargo check --workspace`"):
            self.assertIn(line, lines)
        self.assertNotIn("## Plan", out)  # pointers, not pasted content
        self.assertNotIn("Find defects", out)

    def test_review_brief_has_the_fixed_lines(self):
        r = self.two_nodes()
        code, out = r.cli("brief", "N2", "--kind", "review")
        self.assertEqual(code, 0, out)
        for line in ("- Find defects. Do not approve.",
                     "- Each finding has a file and a line, the failure it causes, and evidence.",
                     "- Start no agent.",
                     "- Run no mutation test unless the contract asks for one."):
            self.assertIn(line, out.splitlines())
        self.assertIn(f"node: {GRAPH_DIR}/nodes/N2.md", out.splitlines())

    def test_followup_brief(self):
        r = self.two_nodes()
        since = git(r.wt("N2"), "rev-parse", "--short", "HEAD")
        findings = r.tmp / "findings.md"
        findings.write_text("1. src/b.py:3 off by one\n2. src/b.py:9 no test\n", encoding="utf-8")
        code, out = r.cli("brief", "N2", "--kind", "followup", "--since", since, "--findings", str(findings))
        self.assertEqual(code, 0, out)
        self.assertIn("1. src/b.py:3 off by one\n2. src/b.py:9 no test\n", out)
        for line in (f"diff: git -C {r.wt('N2')} diff {since}..HEAD",
                     "- Report each finding as closed or not closed.",
                     "- A new finding is valid only in code the remediation added.",
                     "- Start no agent."):
            self.assertIn(line, out.splitlines())

    def test_followup_needs_since_and_findings(self):
        r = self.two_nodes()
        code, out = r.cli("brief", "N2", "--kind", "followup")
        self.assertEqual(code, 1)
        self.assertIn("followup needs --since <sha> and --findings <file>", out)

    def test_brief_of_a_node_that_is_not_started(self):
        r = self.repo()
        code, out = r.cli("brief", "N1", "--kind", "implement")
        self.assertEqual(code, 0, out)
        self.assertIn("checkout: not started (run start N1)", out.splitlines())
        self.assertFalse(any(line.startswith("review rules:") or line.startswith("keep-check:")
                             for line in out.splitlines()))


class ReportTests(RunCase):
    def graph(self):
        return self.repo(
            rows=[row("N1", state="DONE", refs="abc1234; acceptance pass"),
                  row("N2", state="BLOCKED(3 attempts: acceptance exit 1)"), row("N3")],
            nodes={"N2": contract(), "N3": contract()},
            sections=("## Needs operator\n\n- 2026-11-28 approve the risk path list\n\n"
                      "## Operator decisions\n\n- 2026-11-27 \"no discard\" (operator)\n\n"))

    def test_report_without_gh(self):
        r = self.graph()
        self.assertEqual(r.cli("log", f"completion review: {r.head()[:10]}")[0], 0)
        with mock.patch.object(run.shutil, "which", return_value=None):
            code, out = r.cli("report")
        self.assertEqual(code, 0, out)
        lines = out.splitlines()
        for line in ("states: TODO 1 · PLANNED 0 · IN-PROGRESS 0 · BLOCKED 1 · DONE 1 · DROPPED 0",
                     "closed: N1 abc1234",
                     "blocked: N2 3 attempts: acceptance exit 1",
                     "needs operator: 2026-11-28 approve the risk path list",
                     "operator decision: 2026-11-27 \"no discard\" (operator)",
                     "work branch: work",
                     "pushed: no (no upstream and no origin branch)",
                     "pull request: no pull request"):
            self.assertIn(line, lines)
        reviewed = next(line for line in lines if line.startswith("last reviewed head:"))
        self.assertIn("not HEAD", reviewed)
        self.assertIn("1 commit since, graph files only", reviewed)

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

    def test_existing_file_outside_the_graph_is_a_citation(self):
        self.assertEqual(self.defects("**Hygiene:** `scripts/clean.sh check` — CLAUDE.md\n",
                                      files={"CLAUDE.md": "# rules\n"}), [])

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

    def test_operator_decisions_need_a_date_and_a_quotation(self):
        sections = ('## Operator decisions\n\n- 2026-11-27 "no discard; three attempts"\n'
                    '- "node review by risk path"\n- 2026-11-28 state machine in the tool\n\n')
        defects = self.defects(sections=sections)
        self.assertEqual(len(defects), 2, defects)
        self.assertTrue(all(d.startswith("Operator decisions: entry without a date and a quotation") for d in defects))

    def test_unused_header_line_is_not_a_rule(self):
        self.assertEqual(self.defects("**Hygiene:** —\n**Next:** N1\n"), [])


if __name__ == "__main__":
    unittest.main()
