"""Tests for the work-graph companion's bundled work_graph.py (core)."""

from __future__ import annotations

import datetime
import io
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from contextlib import redirect_stdout
from pathlib import Path
from unittest.mock import patch

SCRIPTS = Path(__file__).resolve().parents[2] / "plugin" / "skills" / "work-graph" / "scripts"
sys.path.insert(0, str(SCRIPTS))

import work_graph as wg  # noqa: E402

HEADER = "| ID | Node | Depends | State | Capability | Refs |\n|----|------|---------|-------|------------|------|\n"
TIER_HEADER = "| ID | Node | Depends | State | Tier | Refs |\n|----|------|---------|-------|-------|------|\n"
LOG_HEADER = "| Date | Event |\n|------|-------|\n"


def row(id_, depends="—", state="TODO", capability="implementation", node=None, refs="—"):
    return f"| {id_} | {node or 'Node ' + id_} | {depends} | {state} | {capability} | {refs} |"


def contract(files="—", consumes="—", produces="—", acceptance="`make test` → pass", omit=()):
    fields = {
        "Spec": "spec.md §1",
        "Files": files,
        "Consumes": consumes,
        "Produces": produces,
        "Acceptance": acceptance,
    }
    body = "".join(f"**{k}:** {v}\n" for k, v in fields.items() if k not in omit)
    return f"# node\n\n{body}\n## Plan\n"


class GraphDir:
    """A temporary graph directory built from rows, contracts and history."""

    def __init__(self, rows, nodes=None, history=None, log=None, run="parallel=3", extra_header="", header=HEADER):
        self._tmp = tempfile.TemporaryDirectory()
        self.root = Path(self._tmp.name)
        log = log if log is not None else [("2026-10-21", "Graph created.")]
        text = (
            "# Test Work Graph\n\n<!-- work-graph -->\n\n"
            "**Goal:** test.\n**Authority:** spec.md\n"
            f"**Run:** {run} · worktrees=.worktrees/test/ · disk-per-node=—\n{extra_header}\n"
            "## Nodes\n\n" + header + "\n".join(rows) + "\n\n## Log\n\n" + LOG_HEADER
            + "\n".join(f"| {d} | {e} |" for d, e in log) + "\n"
        )
        self.graph = self.root / "graph.md"
        self.graph.write_text(text, encoding="utf-8")
        (self.root / "nodes").mkdir()
        for id_, body in (nodes or {}).items():
            (self.root / "nodes" / f"{id_}.md").write_text(body, encoding="utf-8")
        if history is not None:
            (self.root / "history.md").write_text(
                "# Test Work Graph — History\n\n## Nodes\n\n" + header + "\n".join(history)
                + "\n\n## Log\n\n" + LOG_HEADER, encoding="utf-8")

    def check(self):
        return wg.check(wg.load(self.graph))

    def close(self):
        self._tmp.cleanup()


class ExtensionDiscoveryTests(unittest.TestCase):
    def test_discovery(self):
        with tempfile.TemporaryDirectory() as tmp:
            plugin = Path(tmp) / "plugin"
            scripts = plugin / "skills" / "work-graph" / "scripts"
            scripts.mkdir(parents=True)
            legacy = scripts / "work_graph_full.py"
            installed = plugin / "extensions" / "work_graph_full.py"
            installed.parent.mkdir()
            with patch.object(wg, "__file__", str(scripts / "work_graph.py")), patch.dict(sys.modules):
                self.assertIsNone(wg.load_full())
                installed.write_text('source = "installed"\n', encoding="utf-8")
                self.assertEqual(wg.load_full().source, "installed")
                legacy.write_text('source = "legacy"\n', encoding="utf-8")
                self.assertEqual(wg.load_full().source, "legacy")
                installed.unlink()
                self.assertEqual(wg.load_full().source, "legacy")


class CoreCase(unittest.TestCase):
    def make(self, *args, **kwargs):
        g = GraphDir(*args, **kwargs)
        self.addCleanup(g.close)
        return g

    def assertDefect(self, g, fragment):
        defects = g.check()
        self.assertTrue(any(fragment in d for d in defects), f"{fragment!r} not in {defects}")


class CheckTests(CoreCase):
    def valid(self):
        return self.make(
            [row("N1"), row("N2", "N1"), row("N3", "N1")],
            nodes={
                "N1": contract(files="`src/a.rs`", produces="`parse_config(path) -> Config`"),
                "N2": contract(files="`src/b.rs`", consumes="`parse_config` (N1)", produces="`validate(cfg)`"),
                "N3": contract(files="`src/c.rs`", consumes="`parse_config` (N1)"),
            },
        )

    def test_valid_graph_passes(self):
        g = self.valid()
        self.assertEqual(g.check(), [])
        with redirect_stdout(io.StringIO()):
            self.assertEqual(wg.main(["check", str(g.graph)]), 0)

    def test_cycle_refused(self):
        g = self.make([row("N1", "N2"), row("N2", "N1")], nodes={"N1": contract(), "N2": contract()})
        defects = g.check()
        self.assertTrue(any("cycle" in d and "N1" in d and "N2" in d for d in defects), defects)
        with redirect_stdout(io.StringIO()):
            self.assertEqual(wg.main(["check", str(g.graph)]), 1)

    def test_unknown_edge_refused(self):
        g = self.make([row("N2", "N9")], nodes={"N2": contract()})
        self.assertDefect(g, "N2 depends on unknown node N9")

    def test_missing_contract_field_refused(self):
        g = self.make([row("N2")], nodes={"N2": contract(omit=("Acceptance",))})
        self.assertDefect(g, "N2: contract missing Acceptance")

    def test_acceptance_needs_command_and_expected(self):
        g = self.make([row("N2")], nodes={"N2": contract(acceptance="tests pass")})
        self.assertDefect(g, "N2: Acceptance needs a `command` and → expected output")

    def test_missing_node_file_refused(self):
        g = self.make([row("N3")])
        self.assertDefect(g, "N3: no contract file nodes/N3.md")

    def test_unresolved_consumes_refused(self):
        g = self.make(
            [row("N1"), row("N2", "N1")],
            nodes={"N1": contract(produces="`load(path)`"), "N2": contract(consumes="`parse_config` (N1)")},
        )
        self.assertDefect(g, "N2 consumes parse_config from N1, which does not produce it")

    def test_consumes_from_non_ancestor_refused(self):
        g = self.make(
            [row("N1"), row("N2"), row("N3", "N1")],
            nodes={
                "N1": contract(),
                "N2": contract(produces="`helper()`"),
                "N3": contract(consumes="`helper` (N2)"),
            },
        )
        self.assertDefect(g, "N3 consumes from N2 but does not depend on it")

    def test_transitive_ancestor_accepted(self):
        g = self.make(
            [row("N1"), row("N2", "N1"), row("N3", "N2")],
            nodes={
                "N1": contract(produces="`base()`"),
                "N2": contract(),
                "N3": contract(consumes="`base` (N1)"),
            },
        )
        self.assertEqual(g.check(), [])

    def test_files_overlap_without_path_refused(self):
        g = self.make(
            [row("N2"), row("N3")],
            nodes={"N2": contract(files="`src/a.rs`"), "N3": contract(files="`src/a.rs`, `src/z.rs`")},
        )
        self.assertDefect(g, "N2 and N3 both change src/a.rs")

    def test_files_overlap_with_path_accepted(self):
        g = self.make(
            [row("N2"), row("N3", "N2")],
            nodes={"N2": contract(files="`src/a.rs`"), "N3": contract(files="`src/a.rs`")},
        )
        self.assertEqual(g.check(), [])

    def test_directory_entry_overlaps_files_under_it(self):
        g = self.make(
            [row("N2"), row("N3")],
            nodes={"N2": contract(files="`src/ops/`"), "N3": contract(files="`src/ops/a.rs`")},
        )
        self.assertDefect(g, "N2 and N3 both change src/ops/a.rs")


    def test_directory_entry_does_not_overlap_a_sibling_prefix(self):
        g = self.make(
            [row("N2"), row("N3")],
            nodes={"N2": contract(files="`src/ops/`"), "N3": contract(files="`src/opsx/a.rs`")},
        )
        self.assertEqual(g.check(), [])


    def test_duplicate_id_across_files_refused(self):
        g = self.make([row("N1")], nodes={"N1": contract()}, history=[row("N1", state="DONE")])
        self.assertDefect(g, "duplicate id N1")

    def test_history_open_state_refused(self):
        g = self.make([row("N1")], nodes={"N1": contract()}, history=[row("N0", state="TODO")])
        self.assertDefect(g, "history: N0 is TODO; history holds only DONE or DROPPED")

    def test_bad_state_and_capability_refused(self):
        g = self.make([row("N1", state="WIP", capability="gpt")], nodes={"N1": contract()})
        self.assertDefect(g, "N1: state WIP")
        self.assertDefect(g, "N1: capability gpt is not lookup, mechanical, implementation or judgment")

    def test_model_name_capability_refused_and_judgment_accepted(self):
        bad = self.make([row("N1", capability="opus")], nodes={"N1": contract()})
        self.assertDefect(bad, "N1: capability opus is not lookup, mechanical, implementation or judgment")
        good = self.make([row("N1", capability="judgment")], nodes={"N1": contract()})
        self.assertEqual(good.check(), [])

    def test_capability_graph_validates(self):
        values = ("lookup", "mechanical", "implementation", "judgment")
        g = self.make([row(f"N{i}", capability=v) for i, v in enumerate(values, 1)],
                      nodes={f"N{i}": contract() for i in range(1, 5)})
        self.assertEqual(g.check(), [])
        self.assertEqual([r.capability for r in wg.load(g.graph).rows], list(values))

    def test_tier_graph_validates_with_values_mapped(self):
        g = self.make([row("N1", capability="simple"), row("N2", capability="normal"),
                       row("N3", capability="demanding")],
                      nodes={f"N{i}": contract() for i in range(1, 4)},
                      history=[row("N0", state="DONE", capability="normal")], header=TIER_HEADER)
        self.assertEqual(g.check(), [])
        graph = wg.load(g.graph)
        self.assertEqual([r.capability for r in graph.rows], ["mechanical", "implementation", "judgment"])
        self.assertEqual([r.capability for r in graph.history], ["implementation"])

    def test_tier_graph_unknown_value_refused(self):
        g = self.make([row("N1", capability="opus")], nodes={"N1": contract()}, header=TIER_HEADER)
        self.assertDefect(g, "N1: capability opus is not lookup, mechanical, implementation or judgment")

    def test_tier_value_in_capability_graph_refused(self):
        g = self.make([row("N1", capability="normal")], nodes={"N1": contract()})
        self.assertDefect(g, "N1: capability normal is not lookup, mechanical, implementation or judgment")

    def test_dropped_state_accepted(self):
        g = self.make([row("N2", state="DROPPED(premise gone)")], nodes={})
        self.assertEqual(g.check(), [])

    def test_blocked_state_refused_with_guidance(self):
        g = self.make([row("N1", state="BLOCKED(needs schema)")], nodes={"N1": contract()})
        self.assertDefect(g, "N1: state BLOCKED(needs schema) is not a state: a node is never blocked. "
                             "Hand-edit the row: State IN-PROGRESS when its Refs hold a `wt`, else TODO. Set its open "
                             "BLOCKED row in decisions.md to `replaced by D<n>` (a new decision row). Then continue the "
                             "node through triage (brief <id> --kind triage)")

    def test_row_cap_refused(self):
        long = row("N1", node="x" * 600)
        g = self.make([long], nodes={"N1": contract()})
        self.assertDefect(g, "N1: row exceeds 600 characters")

    def test_log_entry_cap_refused(self):
        g = self.make([row("N1")], nodes={"N1": contract()}, log=[("2026-10-21", "y" * 301)])
        self.assertDefect(g, "Log entry 2026-10-21 exceeds 300 characters")

    def test_closed_cap_refused(self):
        rows = [row(f"N{i}", state="DONE") for i in range(1, 27)]
        g = self.make(rows)
        self.assertDefect(g, "26 closed rows; cap is 25")

    def test_log_window_refused(self):
        g = self.make([row("N1")], nodes={"N1": contract()},
                      log=[("2026-10-01", "old"), ("2026-10-21", "new")])
        self.assertDefect(g, "Log entry 2026-10-01 is older than 14 days")

    def test_dependency_done_in_history_counts(self):
        g = self.make([row("N2", "N1")], nodes={"N2": contract()}, history=[row("N1", state="DONE")])
        self.assertEqual(g.check(), [])

    def test_crlf_and_trailing_space_tolerated(self):
        g = self.valid()
        text = g.graph.read_text(encoding="utf-8")
        g.graph.write_bytes(text.replace("|\n", "|  \n").replace("\n", "\r\n").encode())
        self.assertEqual(g.check(), [])

    def test_pipe_inside_backticks_not_split(self):
        g = self.make([row("N1", node="Parse `a | b` input")], nodes={"N1": contract()})
        self.assertEqual(g.check(), [])
        self.assertEqual(wg.load(g.graph).rows[0].node, "Parse `a | b` input")

    def test_conflict_marker_refused(self):
        g = self.valid()
        lines = g.graph.read_text(encoding="utf-8").splitlines()
        lines.insert(5, "<<<<<<< HEAD")
        g.graph.write_text("\n".join(lines) + "\n", encoding="utf-8")
        self.assertDefect(g, "graph.md:6: conflict marker")


class ScheduleTests(CoreCase):
    def test_ready_respects_dependencies(self):
        g = self.make(
            [row("N1", state="DONE"), row("N2", "N1"), row("N3", "N2")],
            nodes={"N2": contract(), "N3": contract()},
        )
        self.assertEqual(wg.schedule(wg.load(g.graph)), [("N2", "ready")])

    def test_in_progress_first_and_counts_toward_parallel(self):
        g = self.make(
            [row("N2"), row("N3"), row("N4", state="IN-PROGRESS")],
            nodes={"N2": contract(), "N3": contract(), "N4": contract()},
            run="parallel=2",
        )
        self.assertEqual(wg.schedule(wg.load(g.graph)), [("N4", "IN-PROGRESS"), ("N2", "ready")])

    def test_parallel_off_is_one(self):
        g = self.make([row("N2"), row("N3")], nodes={"N2": contract(), "N3": contract()}, run="parallel=off")
        self.assertEqual(wg.schedule(wg.load(g.graph)), [("N2", "ready")])

    def test_files_overlap_not_scheduled_together(self):
        g = self.make(
            [row("N2", state="IN-PROGRESS"), row("N3"), row("N4")],
            nodes={
                "N2": contract(files="`src/a.rs`"),
                "N3": contract(files="`src/a.rs`"),
                "N4": contract(files="`src/b.rs`"),
            },
        )
        self.assertEqual(wg.schedule(wg.load(g.graph)), [("N2", "IN-PROGRESS"), ("N4", "ready")])

    def test_directory_overlap_not_scheduled_together(self):
        g = self.make(
            [row("N2", state="IN-PROGRESS"), row("N3"), row("N4")],
            nodes={
                "N2": contract(files="`src/ops/`"),
                "N3": contract(files="`src/ops/a.rs`"),
                "N4": contract(files="`src/b.rs`"),
            },
        )
        self.assertEqual(wg.schedule(wg.load(g.graph)), [("N2", "IN-PROGRESS"), ("N4", "ready")])


    def test_ready_command_prints_schedule(self):
        g = self.make([row("N1", state="DONE"), row("N2", "N1")], nodes={"N2": contract()})
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(wg.main(["ready", str(g.graph)]), 0)
        self.assertEqual(out.getvalue().strip(), "N2 ready")

    def test_status_counts(self):
        g = self.make(
            [row("N1", state="DONE"), row("N3", state="DONE"), row("N2", "N1")],
            nodes={"N2": contract()},
            history=[row("N0", state="DONE")],
        )
        text = wg.status(wg.load(g.graph))
        self.assertIn("TODO 1", text)
        self.assertIn("DONE 2", text)
        self.assertIn("ready: N2", text)
        self.assertIn("history: 1", text)


class LedgerRowsTests(CoreCase):
    """A custom ledger exports normalized JSON rows."""

    def ledger(self, rows, nodes):
        g = self.make([], nodes=nodes)
        path = g.root / "rows.json"
        path.write_text(json.dumps(rows), encoding="utf-8")
        return g, path

    @staticmethod
    def jrow(id_, depends=(), state="TODO", capability="implementation", key="capability"):
        return {"id": id_, "node": f"Node {id_}", "depends": list(depends), "state": state, key: capability, "refs": ""}

    def run_main(self, args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main(args)
        return code, out.getvalue()

    def test_rows_json_valid_graph_passes(self):
        g, rows = self.ledger(
            [self.jrow("N1"), self.jrow("N2", ["N1"]), self.jrow("N3", ["N1"])],
            {"N1": contract(produces="`base()`"), "N2": contract(consumes="`base` (N1)"), "N3": contract()},
        )
        code, out = self.run_main(["check", str(g.graph), "--rows", str(rows)])
        self.assertEqual(code, 0, out)

    def test_rows_json_capability_loads(self):
        g, rows = self.ledger([self.jrow("N1", capability="lookup"), self.jrow("N2", ["N1"], capability="judgment")],
                              {"N1": contract(), "N2": contract()})
        code, out = self.run_main(["check", str(g.graph), "--rows", str(rows)])
        self.assertEqual(code, 0, out)
        graph = wg.load(g.graph, rows=json.loads(rows.read_text(encoding="utf-8")))
        self.assertEqual([r.capability for r in graph.rows], ["lookup", "judgment"])

    def test_rows_json_legacy_tier_loads_mapped(self):
        g, rows = self.ledger([self.jrow("N1", capability="simple", key="tier"),
                               self.jrow("N2", ["N1"], capability="demanding", key="tier")],
                              {"N1": contract(), "N2": contract()})
        code, out = self.run_main(["check", str(g.graph), "--rows", str(rows)])
        self.assertEqual(code, 0, out)
        graph = wg.load(g.graph, rows=json.loads(rows.read_text(encoding="utf-8")))
        self.assertEqual([r.capability for r in graph.rows], ["mechanical", "judgment"])

    def test_rows_json_missing_capability_refused(self):
        g, rows = self.ledger([{"id": "N1", "depends": [], "state": "TODO"}], {"N1": contract()})
        code, out = self.run_main(["check", str(g.graph), "--rows", str(rows)])
        self.assertEqual(code, 1)
        self.assertIn("row 1: missing capability", out)

    def test_rows_json_cycle_refused(self):
        g, rows = self.ledger([self.jrow("N1", ["N2"]), self.jrow("N2", ["N1"])], {"N1": contract(), "N2": contract()})
        code, out = self.run_main(["check", str(g.graph), "--rows", str(rows)])
        self.assertEqual(code, 1)
        self.assertIn("cycle", out)

    def test_rows_json_accepts_ledger_ids(self):
        g, rows = self.ledger(
            [self.jrow("bd-a1b2"), self.jrow("bd-c3d4", ["bd-a1b2"])],
            {"bd-a1b2": contract(), "bd-c3d4": contract()},
        )
        code, out = self.run_main(["check", str(g.graph), "--rows", str(rows)])
        self.assertEqual(code, 0, out)

    def test_rows_json_ready(self):
        g, rows = self.ledger(
            [self.jrow("N1", state="DONE"), self.jrow("N2", ["N1"]), self.jrow("N3", ["N2"])],
            {"N2": contract(), "N3": contract()},
        )
        code, out = self.run_main(["ready", str(g.graph), "--rows", str(rows)])
        self.assertEqual((code, out.strip()), (0, "N2 ready"))

    def test_rows_json_malformed_refused(self):
        bad = self.jrow("N1")
        del bad["state"]
        g, rows = self.ledger([bad], {"N1": contract()})
        code, out = self.run_main(["check", str(g.graph), "--rows", str(rows)])
        self.assertEqual(code, 1)
        self.assertIn("row 1: missing state", out)

    def test_rows_json_skips_markdown_row_cap(self):
        long = self.jrow("N1")
        long["node"] = "x" * 700
        g, rows = self.ledger([long], {"N1": contract()})
        code, out = self.run_main(["check", str(g.graph), "--rows", str(rows)])
        self.assertEqual(code, 0, out)



class ArchiveTests(CoreCase):
    def closed_graph(self, n_done=27, log=None):
        rows = [row(f"N{i}", state="DONE") for i in range(1, n_done + 1)] + [row("N99")]
        return self.make(rows, nodes={"N99": contract()}, log=log)

    def test_archive_moves_oldest_closed_beyond_cap(self):
        g = self.closed_graph()
        moves = wg.archive(wg.load(g.graph))
        self.assertEqual(len([m for m in moves if "N1 " in m or "N2 " in m]), 2, moves)
        after = wg.load(g.graph)
        self.assertEqual([r.id for r in after.history], ["N1", "N2"])
        self.assertEqual(sum(1 for r in after.rows if r.closed), 25)
        self.assertIn(row("N1", state="DONE"), (g.root / "history.md").read_text(encoding="utf-8"))
        self.assertEqual(after.rows[-1].id, "N99")

    def test_archive_appends_to_existing_history(self):
        g = self.make(
            [row(f"N{i}", state="DONE") for i in range(1, 27)],
            history=[row("N0", state="DONE")],
        )
        wg.archive(wg.load(g.graph))
        self.assertEqual([r.id for r in wg.load(g.graph).history], ["N0", "N1"])

    def test_archive_moves_old_log_entries(self):
        g = self.closed_graph(n_done=1, log=[("2026-09-01", "old"), ("2026-10-21", "new")])
        wg.archive(wg.load(g.graph))
        after = wg.load(g.graph)
        self.assertEqual(after.log, [("2026-10-21", "new")])
        self.assertIn("| 2026-09-01 | old |", (g.root / "history.md").read_text(encoding="utf-8"))

    def test_archive_is_idempotent(self):
        g = self.closed_graph(log=[("2026-09-01", "old"), ("2026-10-21", "new")])
        wg.archive(wg.load(g.graph))
        before = {p.name: p.read_bytes() for p in g.root.glob("*.md")}
        self.assertEqual(wg.archive(wg.load(g.graph)), [])
        self.assertEqual({p.name: p.read_bytes() for p in g.root.glob("*.md")}, before)

    def test_archive_dry_run_writes_nothing(self):
        g = self.closed_graph()
        before = g.graph.read_bytes()
        moves = wg.archive(wg.load(g.graph), dry_run=True)
        self.assertTrue(moves)
        self.assertEqual(g.graph.read_bytes(), before)
        self.assertFalse((g.root / "history.md").exists())

    def test_archive_then_check_passes(self):
        g = self.closed_graph(log=[("2026-09-01", "old"), ("2026-10-21", "new")])
        self.assertTrue(g.check())
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(wg.main(["archive", str(g.graph)]), 0)
        self.assertEqual(g.check(), [])

    def test_archive_tier_graph_keeps_its_header(self):
        rows = [row(f"N{i}", state="DONE", capability="normal") for i in range(1, 28)] + [row("N99", capability="simple")]
        g = self.make(rows, nodes={"N99": contract()}, header=TIER_HEADER)
        wg.archive(wg.load(g.graph))
        history = (g.root / "history.md").read_text(encoding="utf-8")
        self.assertIn(TIER_HEADER.splitlines()[0], history)
        self.assertIn(row("N1", state="DONE", capability="normal"), history)
        self.assertEqual(g.check(), [])
        self.assertEqual([r.id for r in wg.load(g.graph).history], ["N1", "N2"])


    def test_archive_tier_graph_into_capability_history_maps_values(self):
        rows = ([row("N1", state="DONE", capability="simple"), row("N2", state="DONE", capability="demanding")]
                + [row(f"N{i}", state="DONE", capability="normal") for i in range(3, 28)]
                + [row("N99", capability="simple")])
        g = self.make(rows, nodes={"N99": contract()}, header=TIER_HEADER)
        (g.root / "history.md").write_text(
            "# Test Work Graph — History\n\n## Nodes\n\n" + HEADER + row("N0", state="DONE")
            + "\n\n## Log\n\n" + LOG_HEADER, encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out):
            self.assertEqual(wg.main(["archive", str(g.graph)]), 0)
            self.assertEqual(wg.main(["check", str(g.graph)]), 0, out.getvalue())
        history = (g.root / "history.md").read_text(encoding="utf-8")
        self.assertIn(row("N1", state="DONE", capability="mechanical"), history)
        self.assertIn(row("N2", state="DONE", capability="judgment"), history)
        self.assertEqual([r.capability for r in wg.load(g.graph).history], ["implementation", "mechanical", "judgment"])


class TemplateTests(unittest.TestCase):
    """The shipped templates, filled in, pass check: template and script agree."""

    @staticmethod
    def block(name):
        text = (SCRIPTS.parent / "references" / name).read_text(encoding="utf-8")
        return text.split("```markdown\n", 1)[1].split("\n```", 1)[0]

    def test_graph_and_node_templates_pass_check(self):
        import re
        with tempfile.TemporaryDirectory() as tmp:
            # A repo with files to cite: a rule cites the spec that the Authority
            # line names, or an instruction file, or a row of decisions.md, or
            # a quotation with its date (the citation check).
            repo = Path(tmp)
            (repo / ".git").mkdir()
            (repo / "spec.md").write_text("# spec\n", encoding="utf-8")
            (repo / "CLAUDE.md").write_text("# rules\n", encoding="utf-8")
            root = repo / "docs" / "work" / "x"
            root.mkdir(parents=True)
            graph = self.block("graph-template.md")
            optional = ("**Next:**", "**Findings:**", "**Ledger:**", "**Workflows:**", "**Hygiene:**")
            graph = "\n".join(line for line in graph.splitlines() if not line.startswith(optional))
            graph = graph.replace("<YYYY-MM-DD>", "2026-10-21")
            for slot in ("<spec paths>", "<spec path>"):
                graph = graph.replace(slot, "spec.md")
            for slot in ("<instruction file path>", "<instruction file>"):
                graph = graph.replace(slot, "CLAUDE.md")
            graph = graph.replace("<rule the operator stated>", '"x"')
            graph = graph.replace("<citation>", "D1")  # a row of the ledger below
            (root / "design.md").write_text("# design\n", encoding="utf-8")
            graph = re.sub(r"<[^<>]+>", "x", graph)
            (root / "graph.md").write_text(graph + "\n", encoding="utf-8")
            (root / "decisions.md").write_text(
                "# Decisions\n\n| ID | Date | Decision | By | Reason | State |\n"
                "|----|------|----------|----|--------|-------|\n"
                "| D1 | 2026-10-21 | x | operator | — | approved 2026-10-21 \"x\" |\n", encoding="utf-8")
            node = self.block("node-template.md").replace("`<name>` (<id of the node that produces it>)", "—")
            node = re.sub(r"<[^<>]+>", "x", node)
            (root / "nodes").mkdir()
            (root / "nodes" / "N1.md").write_text(node + "\n", encoding="utf-8")
            self.assertIn(HEADER.splitlines()[0], graph)
            loaded = wg.load(root / "graph.md")
            self.assertEqual([r.id for r in loaded.rows], ["N1"])
            self.assertEqual(wg.check(loaded), [])


class ReviewFixTests(CoreCase):
    """Findings from the adversarial review (R*, L*), each pinned by a test."""

    def run_main(self, args):
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main(args)
        return code, out.getvalue()

    def test_r2_missing_graph_file_refused(self):
        code, out = self.run_main(["check", "/nonexistent/graph.md"])
        self.assertEqual(code, 1)
        self.assertIn("not found", out)

    def test_r2_missing_node_table_refused(self):
        g = self.make([row("N1")], nodes={"N1": contract()})
        g.graph.write_text(g.graph.read_text(encoding="utf-8").replace("## Nodes", "## Nodes table"), encoding="utf-8")
        self.assertDefect(g, "graph.md: no node table")

    def test_r2_wrong_node_table_header_refused(self):
        g = self.make([row("N1")], nodes={"N1": contract()})
        text = g.graph.read_text(encoding="utf-8").replace("| Refs |\n", "| Refs | Notes |\n", 1)
        g.graph.write_text(text, encoding="utf-8")
        self.assertDefect(g, "graph.md: no node table")

    def test_r3_run_separators_and_values(self):
        for run in ("parallel=1; worktrees=.w/", "parallel=1, worktrees=.w/", "parallel=1 · worktrees=.w/",
                    "parallel = 1 · worktrees = .w/"):
            g = self.make([row("N1"), row("N2")], nodes={"N1": contract(), "N2": contract()}, run=run)
            self.assertEqual(wg.load(g.graph).parallel(), 1, run)

    def test_r3_bad_parallel_value_refused(self):
        g = self.make([row("N1")], nodes={"N1": contract()}, run="parallel=two")
        self.assertDefect(g, "Run: parallel=two is not a whole number or off")

    def test_r7_conflict_marker_in_node_file_refused(self):
        g = self.make([row("N1")], nodes={"N1": "<<<<<<< HEAD\n" + contract() + ">>>>>>> b\n"})
        self.assertDefect(g, "nodes/N1.md:1: conflict marker")

    def test_r9_consumes_item_without_id_refused(self):
        g = self.make(
            [row("N1"), row("N2", "N1")],
            nodes={"N1": contract(produces="`load(p)`"), "N2": contract(consumes="`load` (N1), `missing_fn`")},
        )
        self.assertDefect(g, "N2: Consumes item `missing_fn` names no producer (ID)")

    def test_r10_qualified_name_mismatch_refused(self):
        g = self.make(
            [row("N1"), row("N2", "N1")],
            nodes={"N1": contract(produces="`config::load(path) -> Config`"), "N2": contract(consumes="`config::parse` (N1)")},
        )
        self.assertDefect(g, "N2 consumes config::parse from N1, which does not produce it")

    def test_r10_method_name_mismatch_refused(self):
        g = self.make(
            [row("N1"), row("N2", "N1")],
            nodes={"N1": contract(produces="`Config.load()`"), "N2": contract(consumes="`Config.validate` (N1)")},
        )
        self.assertDefect(g, "N2 consumes Config.validate from N1, which does not produce it")

    def test_r10_keyword_signature_and_last_segment_accepted(self):
        g = self.make(
            [row("N1"), row("N2", "N1"), row("N3", "N1")],
            nodes={
                "N1": contract(produces="`fn load(path: &Path) -> Config`, `config::parse(s)`, `MAX: usize`"),
                "N2": contract(consumes="`load` (N1), `config::parse` (N1)"),
                "N3": contract(consumes="`parse` (N1), `MAX` (N1)"),
            },
        )
        self.assertEqual(g.check(), [])

    def test_r15_history_without_log_section(self):
        g = self.make([row(f"N{i}", state="DONE") for i in range(1, 27)])
        (g.root / "history.md").write_text("# H\n\n## Nodes\n\n" + HEADER, encoding="utf-8")
        wg.archive(wg.load(g.graph))
        self.assertEqual([r.id for r in wg.load(g.graph).history], ["N1"])

    def test_r15_old_log_into_history_without_log_section(self):
        g = self.make([row("N1")], nodes={"N1": contract()}, log=[("2026-09-01", "old"), ("2026-10-21", "new")])
        (g.root / "history.md").write_text("# H\n\n## Nodes\n\n" + HEADER, encoding="utf-8")
        wg.archive(wg.load(g.graph))
        self.assertIn("| 2026-09-01 | old |", (g.root / "history.md").read_text(encoding="utf-8"))
        self.assertEqual(g.check(), [])

    def test_r16_archive_keeps_untouched_lines_and_line_endings(self):
        g = self.make([row(f"N{i}", state="DONE") for i in range(1, 27)] + [row("N99")], nodes={"N99": contract()})
        text = g.graph.read_text(encoding="utf-8").replace("**Goal:** test.", "**Goal:** test.  ")
        g.graph.write_bytes(text.replace("\n", "\r\n").encode())
        wg.archive(wg.load(g.graph))
        raw = g.graph.read_bytes()
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
        self.assertIn(b"**Goal:** test.  \r\n", raw)

    def test_r17_status_ready_set_is_not_the_schedule(self):
        rows = [row(f"N{i}") for i in range(1, 5)]
        g = self.make(rows, nodes={f"N{i}": contract() for i in range(1, 5)}, run="parallel=1")
        text = wg.status(wg.load(g.graph))
        self.assertIn("ready: N1, N2, N3, N4", text)
        self.assertIn("schedule: N1", text)

    def test_r18_double_backtick_span(self):
        self.assertEqual(len(wg.split_cells("| N1 | Parse ``a`b`` spans | — | TODO | normal | — |")), 6)

    def test_r21_status_reports_stuck_nodes(self):
        g = self.make([row("N1", state="DROPPED(gone)"), row("N2", "N1"), row("N3")],
                      nodes={"N2": contract(), "N3": contract()})
        text = wg.status(wg.load(g.graph))
        self.assertIn("stuck: N2 (depends on DROPPED N1)", text)

    def test_l2_archive_with_rows_moves_only_log(self):
        g = self.make([], log=[("2026-09-01", "old"), ("2026-10-21", "new")])
        rows = g.root / "rows.json"
        rows.write_text(json.dumps([{"id": "N1", "depends": [], "state": "TODO", "capability": "implementation"}]), encoding="utf-8")
        (g.root / "nodes" / "N1.md").write_text(contract(), encoding="utf-8")
        code, out = self.run_main(["check", str(g.graph), "--rows", str(rows)])
        self.assertEqual(code, 1)
        code, out = self.run_main(["archive", str(g.graph), "--rows", str(rows)])
        self.assertEqual(code, 0, out)
        self.assertIn("Log 2026-09-01", out)
        code, out = self.run_main(["check", str(g.graph), "--rows", str(rows)])
        self.assertEqual(code, 0, out)

    def test_l7_core_has_no_open_cap(self):
        rows = [row(f"N{i}") for i in range(1, 31)]
        g = self.make(rows, nodes={f"N{i}": contract() for i in range(1, 31)})
        saved, wg.EXT = wg.EXT, None
        try:
            self.assertEqual(g.check(), [])
        finally:
            wg.EXT = saved


LEDGER_HEAD = ("# Decisions\n\n| ID | Date | Decision | By | Reason | State |\n"
               "|----|------|----------|----|--------|-------|\n")


class DecisionsCheckTests(CoreCase):
    """`check` validates decisions.md when it exists; a graph without it is valid."""

    def ledger(self, *rows, head=LEDGER_HEAD, extra_header=""):
        g = self.make([row("N1")], nodes={"N1": contract()}, extra_header=extra_header)
        (g.root / "decisions.md").write_text(head + "".join(line + "\n" for line in rows), encoding="utf-8")
        return g

    def test_graph_without_a_ledger_is_valid(self):
        g = self.make([row("N1")], nodes={"N1": contract()})
        self.assertEqual(g.check(), [])

    def test_valid_ledger_passes(self):
        g = self.ledger(
            "| D1 | 2026-11-29 | The design and the graph as pushed | author | — | approved 2026-11-29 \"go\" |",
            "| D2 | 2026-11-29 | Cache by path | author | the spec leaves it open | replaced by D4 |",
            "| D3 | 2026-11-29 | N1 needs a schema choice | author | the operator decides | open |",
            "| D4 | 2026-11-29 | Cache by content hash | operator | faster | proposed |")
        self.assertEqual(g.check(), [])
        self.assertEqual([d.id for d in wg.decisions(wg.load(g.graph))], ["D1", "D2", "D3", "D4"])

    def test_empty_ledger_passes(self):
        self.assertEqual(self.ledger().check(), [])

    def test_wrong_table_header_refused(self):
        g = self.ledger(head="# Decisions\n\n| ID | Decision | State |\n|----|----------|-------|\n")
        self.assertDefect(g, "decisions.md: no table with the header | ID | Date | Decision | By | Reason | State |")

    def test_each_row_defect_is_one_line(self):
        g = self.ledger(
            "| D1 | 2026-11-29 | a | author | — | proposed |",
            "| D1 | 2026-11-29 | b | author | — | proposed |",
            "| X2 | 2026-11-29 | c | author | — | proposed |",
            "| D3 | 2026-11-29 | d | lead | — | proposed |",
            "| D4 | 2026-11-29 | e | author | — | maybe |",
            "| D5 | 2026-11-29 | f | author | — | approved |",
            "| D6 | 2026-11-29 | g | author | — | replaced by D9 |",
            "| D7 | 2026-11-29 | h | author |")
        defects = g.check()
        for fragment in ("decisions.md: duplicate id D1",
                         "decisions.md: id X2 is not of the form D<n>",
                         "decisions.md: D3: By lead is not operator or author",
                         "decisions.md: D4: State maybe is not",
                         "decisions.md: D5: State approved is not",
                         "decisions.md: D6: replaced by D9 names no row",
                         "decisions.md: malformed row: | D7 |"):
            self.assertEqual(sum(fragment in d for d in defects), 1, f"{fragment!r} in {defects}")
        self.assertEqual(len(defects), 7, defects)

    def test_ledger_row_id_is_a_citation(self):
        approved = '| D1 | 2026-11-29 | a pull request after every row | operator | — | approved 2026-11-29 "yes" |'
        replaced = '| D2 | 2026-11-29 | old rule | author | — | replaced by D3 |'
        proposed = '| D3 | 2026-11-29 | new rule | author | — | proposed |'
        opened = '| D4 | 2026-11-29 | open rule | author | — | open |'
        self.assertEqual(self.ledger(approved, extra_header="**Workflows:** a pull request after every row — D1\n").check(), [])
        self.assertEqual(self.ledger(approved, replaced, proposed, extra_header="**Workflows:** new rule — D3\n").check(), [])
        g = self.ledger(approved, replaced, proposed, extra_header="**Workflows:** old rule — D2\n")
        self.assertDefect(g, "Workflows: rule without a citation")  # replaced row is not an active citation
        g = self.ledger(approved, opened, extra_header="**Workflows:** open rule — D4\n")
        self.assertDefect(g, "Workflows: rule without a citation")  # open row is not a citation
        g = self.make([row("N1")], nodes={"N1": contract()}, extra_header="**Workflows:** commit rules — D1\n")
        self.assertDefect(g, "Workflows: rule without a citation")  # no decisions.md: D1 names nothing

    def test_standalone_check_on_decisions_md(self):
        g = self.ledger('| D1 | 2026-11-29 | The design and the graph as pushed | author | — | proposed |')
        decisions = g.root / "decisions.md"
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main(["check", str(decisions)])
        self.assertEqual(code, 0, out.getvalue())
        self.assertIn(": ok", out.getvalue())
        decisions.write_text("# Decisions\n\n| ID | Date | Decision | By | Reason | State |\n|----|------|----------|----|--------|-------|\n"
                             "| D1 | 2026-11-29 | x | lead | — | bad |\n", encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main(["check", str(decisions)])
        self.assertEqual(code, 1)
        self.assertIn("By lead is not operator or author", out.getvalue())
        decisions.write_text("<<<<<<< HEAD\n", encoding="utf-8")
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main(["check", str(decisions)])
        self.assertEqual(code, 1)
        self.assertIn("conflict marker", out.getvalue())
        decisions.unlink()
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main(["check", str(decisions)])
        self.assertEqual(code, 1)
        self.assertIn("not found", out.getvalue())

    def test_conflict_marker_in_the_ledger_refused(self):
        g = self.ledger("<<<<<<< HEAD")
        self.assertDefect(g, "decisions.md:5: conflict marker")


class HeaderFieldTests(CoreCase):
    """The header needs no Review focus, Operator decisions or Needs operator; old ones are free text."""

    def test_graph_without_the_removed_fields_passes(self):
        g = self.make([row("N1")], nodes={"N1": contract()})
        text = g.graph.read_text(encoding="utf-8")
        for name in ("Review focus", "Operator decisions", "Needs operator", "## Plan"):
            self.assertNotIn(name, text)
        self.assertEqual(g.check(), [])

    def test_old_sections_are_free_text(self):
        old = ("## Operator decisions\n\n- no date and no quotation\n\n## Review focus\n\n1. x\n\n"
               "## Needs operator\n\n- 2026-11-28 approve the list\n\n")
        g = self.make([row("N1", state="IN-PROGRESS", refs="wt .worktrees/test/N1; risk=yes; attempts=1")],
                      nodes={"N1": contract()}, extra_header="\n" + old)
        self.assertEqual(g.check(), [])
        self.assertEqual(wg.load(g.graph).rows[0].refs, "wt .worktrees/test/N1; risk=yes; attempts=1")


class HelpTests(unittest.TestCase):
    COMMANDS = ("check", "ready", "status", "archive", "close", "start", "keep", "drop", "log", "decide", "approve",
                "brief", "report")

    def help(self, *args):
        out = io.StringIO()
        with redirect_stdout(out), self.assertRaises(SystemExit) as raised:
            wg.main([*args, "--help"])
        self.assertEqual(raised.exception.code, 0)
        return out.getvalue()

    def test_help_lists_each_command_and_nothing_removed(self):
        text = self.help()
        for name in self.COMMANDS:
            self.assertRegex(text, rf"(?m)^\s+{name}\b")
        for gone in ("reopen", "need ", "--green-at-base", "--review", "followup", "risk"):
            self.assertNotIn(gone, text)
            self.assertNotIn(gone, wg.__doc__)

    def test_each_run_command_has_its_help(self):
        for name in self.COMMANDS[5:]:
            with self.subTest(command=name):
                self.assertIn("graph", self.help(name))


class CloseTests(CoreCase):
    def done_graph(self, history=None, extra=()):
        g = self.make([row("A1", state="DONE"), row("A2", state="DROPPED(see D3)")], nodes={"A1": contract()},
                      history=history)
        for name, text in (("decisions.md", "# d\n"), ("design.md", "# design\n"), *extra):
            (g.root / name).write_text(text, encoding="utf-8")
        return g

    def run_close_raw(self, g, *flags):
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main(["close", str(g.graph), *flags])
        return code, out.getvalue().splitlines()

    def run_close(self, g, *flags):
        """The exit code and the lines without the ledger summary."""
        code, lines = self.run_close_raw(g, *flags)
        return code, [ln for ln in lines if not ln.startswith("ledger: ")]

    def test_close_deletes_the_graph_files_and_keeps_the_rest(self):
        g = self.done_graph(history=[row("A0", state="DONE")], extra=[("notes.md", "keep\n")])
        code, lines = self.run_close(g)
        self.assertEqual(code, 0)
        self.assertEqual(len(lines), 3)
        for name in ("graph.md", "history.md", "nodes"):
            self.assertFalse((g.root / name).exists(), name)
        for name in ("decisions.md", "design.md", "notes.md"):
            self.assertTrue((g.root / name).exists(), name)

    def unfinished_graph(self, backlog=None):
        nodes = {"A2": contract(files="`a.py`", acceptance="`make a` → pass"), "A3": contract()}
        g = self.make([row("A1", state="DONE"), row("A2", depends="A1", state="IN-PROGRESS"),
                       row("A3", state="BLOCKED(x)")], nodes=nodes, history=[row("A0", state="TODO")])
        (g.root / "decisions.md").write_text(
            "# Decisions\n\n| ID | Date | Decision | By | Reason | State |\n|----|------|----------|----|--------|-------|\n"
            '| D1 | 2026-10-21 | The design and the graph as pushed | author | — | approved 2026-10-21 "ok" |\n',
            encoding="utf-8")
        if backlog is not None:
            (g.root / "backlog.md").write_text(backlog, encoding="utf-8")
        return g

    def test_close_carries_unfinished_nodes_to_the_backlog(self):
        g = self.unfinished_graph()
        code, lines = self.run_close(g)
        self.assertEqual(code, 0, lines)
        backlog = (g.root / "backlog.md").read_text(encoding="utf-8").splitlines()
        items = [ln for ln in backlog if ln.startswith("- ")]
        self.assertEqual([i.split()[1] for i in items], ["A2", "A3", "A0"])
        a2 = next(i for i in items if " A2 " in i)
        for text in ("Node A2", "state: IN-PROGRESS", "depends: A1", "Files: `a.py`", "Acceptance: `make a` → pass"):
            self.assertIn(text, a2)
        self.assertIn("state: BLOCKED(x)", next(i for i in items if " A3 " in i))
        self.assertEqual(len(wg.open_backlog_lines(g.root / "backlog.md")), 3)
        for name in ("graph.md", "history.md", "nodes"):
            self.assertFalse((g.root / name).exists(), name)

    def decision_row(self, g):
        text = (g.root / "decisions.md").read_text(encoding="utf-8")
        self.assertEqual(wg.decision_defects(wg.Graph(
            path=g.graph, docs={"decisions.md": text.splitlines()}, newlines={}, settings={}, rows=[], history=[], log=[])), [])
        rows = [ln for ln in text.splitlines() if ln.startswith("| D2 ")]
        self.assertEqual(len(rows), 1)
        self.assertIn("A2, A3, A0", rows[0])
        return rows[0]

    def test_close_with_approval_records_an_approved_operator_row(self):
        g = self.unfinished_graph()
        self.assertEqual(self.run_close(g, "--approval", "ship it")[0], 0)
        row_ = self.decision_row(g)
        self.assertIn("| operator |", row_)
        self.assertRegex(row_, r'approved \d{4}-\d{2}-\d{2} "ship it" \|$')

    def test_close_without_approval_records_a_proposed_author_row(self):
        g = self.unfinished_graph()
        self.assertEqual(self.run_close(g)[0], 0)
        row_ = self.decision_row(g)
        self.assertIn("| author |", row_)
        self.assertTrue(row_.endswith("| proposed |"))
        self.assertIn("graph-format.md", row_)
        self.assertNotIn("operator", row_.replace("no operator words were given", ""))

    def test_close_refuses_empty_approval_and_approval_outside_close(self):
        g = self.unfinished_graph()
        self.assertEqual(self.run_close(g, "--approval", " ")[0], 1)
        self.assertTrue(g.graph.exists())
        self.assertEqual(wg.main(["status", str(g.graph), "--approval", "x"]), 1)

    def test_close_appends_to_an_existing_backlog(self):
        g = self.unfinished_graph(backlog="# Backlog\n\n- old finding\n")
        self.run_close(g)
        lines = (g.root / "backlog.md").read_text(encoding="utf-8").splitlines()
        self.assertEqual(lines[:3], ["# Backlog", "", "- old finding"])
        self.assertEqual(len(lines), 6)

    def test_close_with_unfinished_nodes_dry_run_changes_nothing(self):
        g = self.unfinished_graph()
        code, lines = self.run_close(g, "--dry-run")
        self.assertEqual(code, 0)
        self.assertTrue(any("would add A2" in ln for ln in lines))
        self.assertFalse((g.root / "backlog.md").exists())
        self.assertNotIn("D2", (g.root / "decisions.md").read_text(encoding="utf-8"))
        self.assertTrue(g.graph.exists() and (g.root / "nodes").exists())

    @patch.object(wg, "size_symbol", return_value=None)
    def test_close_prints_the_ledger_summary_first(self, _symbol):
        g = self.make([row("A1", state="DONE", node="Node A1 (3 🥟)"), row("A2", state="DONE", node="Node A2 (5 🥟)"),
                       row("A3", state="DROPPED(see D3)"), row("A4", state="TODO", node="Node A4 (8 🥟)")],
                      history=[row("A0", state="DONE", node="Node A0 (2 🥟)")])
        (g.root / "backlog.md").write_text("- one\n- ~~two~~\n", encoding="utf-8")
        (g.root / "decisions.md").write_text(
            "# Decisions\n\n| ID | Date | Decision | By | Reason | State |\n|----|------|----------|----|--------|-------|\n"
            '| D1 | 2026-10-21 | a | author | — | approved 2026-10-21 "ok" |\n'
            '| D2 | 2026-10-21 | b | author | — | open |\n| D3 | 2026-10-21 | c | author | — | replaced by D4 |\n'
            '| D4 | 2026-10-21 | d | author | — | proposed |\n', encoding="utf-8")
        for flags in (("--dry-run",), ()):
            code, lines = self.run_close_raw(g, *flags)
            self.assertEqual(code, 0, lines)
            self.assertEqual(lines[:3], [
                "ledger: nodes DONE 3 (10) · DROPPED 1 · carried to backlog 1 (8)",
                "ledger: decisions approved 1 · proposed 2 · open 1 · replaced 1",
                "ledger: backlog open lines before 1 · after 2"])

    def test_close_summary_without_sizes_or_decisions(self):
        g = self.make([row("A1", state="DONE")])
        code, lines = self.run_close_raw(g)
        self.assertEqual(lines[:3], ["ledger: nodes DONE 1 · DROPPED 0 · carried to backlog 0",
                                     "ledger: decisions none",
                                     "ledger: backlog open lines before 0 · after 0"])

    def test_close_without_unfinished_nodes_adds_no_decision(self):
        g = self.done_graph()
        self.run_close(g)
        self.assertEqual((g.root / "decisions.md").read_text(encoding="utf-8"), "# d\n")

    def test_close_refuses_a_conflict_marker_and_a_malformed_graph(self):
        g = self.done_graph()
        g.graph.write_text(g.graph.read_text() + "\n<<<<<<< HEAD\n", encoding="utf-8")
        self.assertEqual(self.run_close(g)[0], 1)
        self.assertTrue((g.root / "nodes").exists())
        g = self.make([row("A1", state="DONE"), "| A2 | broken |"])
        self.assertEqual(self.run_close(g)[0], 1)
        self.assertTrue(g.graph.exists())

    def test_close_deletes_a_backlog_without_open_lines(self):
        g = self.done_graph(extra=[("backlog.md", "# Backlog\n\n- ~~old finding~~\n- [x] fixed\n")])
        code, lines = self.run_close(g)
        self.assertEqual((code, len(lines)), (0, 3))
        self.assertFalse((g.root / "backlog.md").exists())

    def test_close_keeps_a_backlog_with_an_open_line(self):
        g = self.done_graph(extra=[("backlog.md", "# Backlog\n\n- ~~old~~\n- open finding\n")])
        self.assertEqual(self.run_close(g)[0], 0)
        self.assertTrue((g.root / "backlog.md").exists())

    def test_close_dry_run_deletes_nothing(self):
        g = self.done_graph()
        code, lines = self.run_close(g, "--dry-run")
        self.assertEqual((code, len(lines)), (0, 2))
        self.assertTrue(g.graph.exists() and (g.root / "nodes").exists())

    def test_close_twice_says_already_closed(self):
        g = self.done_graph()
        self.run_close(g)
        code, lines = self.run_close(g)
        self.assertEqual(code, 0)
        self.assertEqual(len(lines), 1)
        self.assertIn("already closed", lines[0])

    def test_close_preserves_seams_and_premises_in_backlog(self):
        node_text = contract() + "**Seams:** `cli::run`\n**Premises:** server up: no → fail\n"
        g = self.make([row("A1", state="TODO")], nodes={"A1": node_text})
        code, lines = self.run_close(g)
        self.assertEqual(code, 0, lines)
        backlog = (g.root / "backlog.md").read_text(encoding="utf-8")
        self.assertIn("Seams: `cli::run`.", backlog)
        self.assertIn("Premises: server up: no → fail.", backlog)

    def test_close_with_malformed_decisions_exits_cleanly(self):
        g = self.make([row("A1", state="TODO")], nodes={"A1": contract()})
        (g.root / "decisions.md").write_text("# Decisions without a table\n", encoding="utf-8")
        code, lines = self.run_close(g)
        self.assertEqual(code, 1)
        self.assertTrue(any("no table with the header" in ln for ln in lines), lines)
        self.assertTrue(g.graph.exists())

    def test_status_hides_planned_when_zero_and_shows_when_nonzero(self):
        g = self.make([row("N1")], nodes={"N1": contract()})
        self.assertNotIn("PLANNED", wg.status(wg.load(g.graph)))
        g2 = self.make([row("N1", state="PLANNED")], nodes={"N1": contract()})
        self.assertIn("PLANNED 1", wg.status(wg.load(g2.graph)))

    def test_ancestors_with_cycle_is_complete(self):
        g = self.make([row("A1", "A2"), row("A2", "A1"), row("A3", "A2")],
                      nodes={"A1": contract(), "A2": contract(), "A3": contract()})
        anc = wg.ancestors(wg.load(g.graph))
        self.assertEqual(anc["A1"], {"A2"})
        self.assertEqual(anc["A2"], {"A1"})
        self.assertEqual(anc["A3"], {"A1", "A2"})


class SweepTests(CoreCase):
    """close --sweep: the other finished programs of the repository close in the same run."""

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)

    def program(self, name, rows, extra=None, history=None):
        g = self.make(rows, nodes={"A1": contract()}, history=history)
        target = self.repo / "docs" / "work" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(g.root, target)
        for fname, text in (extra or {}).items():
            (target / fname).write_text(text, encoding="utf-8")
        return target

    def run_sweep(self, target, *flags):
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main(["close", str(target / "graph.md"), "--sweep", *flags])
        return code, out.getvalue().splitlines()

    def test_sweep_closes_other_finished_programs(self):
        delivered = self.program("hub", [row("A1", state="DONE")])
        finished = self.program("art-pipeline", [row("A1", state="DONE"), row("A2", state="DROPPED(see D2)")])
        still_open = self.program("other", [row("A1", state="TODO")])
        code, lines = self.run_sweep(delivered)
        self.assertEqual(code, 0, lines)
        for target in (delivered, finished):
            self.assertFalse((target / "graph.md").exists(), target)
            self.assertFalse((target / "nodes").exists(), target)
        self.assertTrue((still_open / "graph.md").exists())
        self.assertTrue(any(ln.startswith("art-pipeline: ledger: nodes DONE 1 · DROPPED 1") for ln in lines), lines)
        self.assertFalse(any(ln.startswith("other:") for ln in lines))

    def test_sweep_keeps_a_program_that_an_open_program_references(self):
        delivered = self.program("hub", [row("A1", state="DONE")])
        art = self.program("art-pipeline", [row("A1", state="DONE")])
        reader = self.program("reader", [row("A1", state="TODO")],
                              extra={"notes.md": "Premise: read docs/work/art-pipeline/nodes/A1.md first.\n"})
        code, lines = self.run_sweep(delivered)
        self.assertEqual(code, 0, lines)
        self.assertTrue((art / "graph.md").exists() and (art / "nodes").exists())
        self.assertFalse((delivered / "graph.md").exists())
        kept = [ln for ln in lines if ln.startswith("art-pipeline: kept")]
        self.assertEqual(len(kept), 1)
        self.assertIn(str(reader / "notes.md"), kept[0])

    def test_sweep_ignores_a_reference_from_a_finished_program_and_the_delivered_one(self):
        delivered = self.program("hub", [row("A1", state="DONE")],
                                 extra={"design.md": "reads art-pipeline/graph.md\n"})
        art = self.program("art-pipeline", [row("A1", state="DONE")])
        self.program("done-reader", [row("A1", state="DONE")], extra={"d.md": "art-pipeline/history.md\n"})
        self.assertEqual(self.run_sweep(delivered)[0], 0)
        self.assertFalse((art / "graph.md").exists())

    def test_sweep_dry_run_and_marker_and_second_run(self):
        delivered = self.program("hub", [row("A1", state="DONE")])
        art = self.program("art-pipeline", [row("A1", state="DONE")])
        plain = self.repo / "docs" / "work" / "plain"
        plain.mkdir()
        (plain / "graph.md").write_text("# not a work graph\n", encoding="utf-8")
        code, lines = self.run_sweep(delivered, "--dry-run")
        self.assertEqual(code, 0)
        self.assertTrue(any("art-pipeline: would delete" in ln for ln in lines))
        self.assertTrue((art / "graph.md").exists() and (delivered / "graph.md").exists())
        self.run_sweep(delivered)
        self.assertTrue((plain / "graph.md").exists())
        code, lines = self.run_sweep(delivered)
        self.assertEqual(code, 0)
        self.assertTrue(any("already closed" in ln for ln in lines))

    def test_sweep_needs_close(self):
        g = self.make([row("A1", state="DONE")])
        self.assertEqual(wg.main(["status", str(g.graph), "--sweep"]), 1)

    def test_sweep_does_not_false_match_substring_program_name(self):
        delivered = self.program("hub", [row("A1", state="DONE")])
        auth = self.program("auth", [row("A1", state="DONE")])
        self.program("reader", [row("A1", state="TODO")], extra={"notes.md": "reads docs/work/oauth/graph.md\n"})
        code, lines = self.run_sweep(delivered)
        self.assertEqual(code, 0, lines)
        self.assertFalse((auth / "graph.md").exists())

    def test_sweep_finds_sibling_programs_outside_docs(self):
        g1 = self.make([row("A1", state="DONE")])
        g2 = self.make([row("A1", state="DONE")])
        base = self.repo / ".work"
        delivered = base / "hub"
        sibling = base / "other"
        shutil.copytree(g1.root, delivered)
        shutil.copytree(g2.root, sibling)
        code, lines = self.run_sweep(delivered)
        self.assertEqual(code, 0, lines)
        self.assertFalse((delivered / "graph.md").exists())
        self.assertFalse((sibling / "graph.md").exists())


class HandoffTests(CoreCase):
    """close hands the open lines of the program backlog to the product backlog."""

    PROFILE = "- **backlog:** `docs/sdlc/backlog.md`\n"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.repo = Path(tmp.name)
        subprocess.run(["git", "init", "-q", str(self.repo)], check=True)
        self.today = datetime.date.today().isoformat()

    def profile(self, text):
        path = self.repo / "docs" / "agents" / "profile.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text, encoding="utf-8")

    def program(self, name, rows, backlog=None, kind="sdlc"):
        g = self.make(rows, nodes={"A1": contract()})
        target = self.repo / "docs" / kind / name
        target.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(g.root, target)
        if backlog is not None:
            (target / "backlog.md").write_text(backlog, encoding="utf-8")
        return target

    def close(self, target, *flags):
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main(["close", str(target / "graph.md"), *flags])
        return code, out.getvalue().splitlines()

    def product(self):
        path = self.repo / "docs" / "sdlc" / "backlog.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        return path

    def test_carry_node_and_open_line_then_delete_program_backlog(self):
        self.profile(self.PROFILE)
        target = self.program("prog", [row("A1", state="TODO")], "# Backlog\n\n- open one\n- ~~struck~~\n")
        code, lines = self.close(target)
        self.assertEqual(code, 0, lines)
        text = self.product().read_text(encoding="utf-8")
        self.assertIn(f"## prog — {self.today}", text)
        self.assertIn("- open one", text)
        self.assertIn("- A1 Node A1 (state: TODO;", text)
        self.assertFalse((target / "backlog.md").exists())
        self.assertFalse((target / "graph.md").exists())
        self.assertIn(f"moved 2 open lines to {self.product()}", lines)
        self.assertIn(f"dropped 1 closed lines with {target / 'backlog.md'}", lines)
        self.assertEqual(lines[3], f"ledger: product backlog {self.product()} · moved 2 · skipped 0")

    def test_empty_case_creates_no_product_backlog(self):
        self.profile(self.PROFILE)
        target = self.program("prog", [row("A1", state="DONE")], "# Backlog\n\n- ~~struck~~\n- [x] checked\n")
        code, lines = self.close(target)
        self.assertEqual(code, 0, lines)
        self.assertFalse(self.product().exists())
        self.assertFalse(any("moved" in ln for ln in lines), lines)
        self.assertFalse((target / "backlog.md").exists())
        self.assertEqual(len([ln for ln in lines if ln.startswith("ledger:")]), 3)

    def test_no_product_backlog_keeps_open_lines(self):
        target = self.program("prog", [row("A1", state="DONE")], "# Backlog\n\n- open one\n")
        code, lines = self.close(target)
        self.assertEqual(code, 0, lines)
        self.assertTrue((target / "backlog.md").is_file())
        self.assertFalse(any("moved" in ln for ln in lines), lines)

    def test_none_turns_the_handoff_off(self):
        self.profile("- **backlog:** `none`\n")
        target = self.program("prog", [row("A1", state="DONE")], "# Backlog\n\n- open one\n")
        code, lines = self.close(target)
        self.assertEqual(code, 0, lines)
        self.assertTrue((target / "backlog.md").is_file())
        self.assertFalse(any("moved" in ln for ln in lines), lines)

    def test_dedupe_against_product_and_batch(self):
        self.profile(self.PROFILE)
        self.product().write_text("# Backlog\n\n- already here\n- ~~gone~~\n", encoding="utf-8")
        target = self.program("prog", [row("A1", state="DONE")], "- already here\n- new\n- new\n- ~~gone~~\n")
        code, lines = self.close(target)
        self.assertEqual(code, 0, lines)
        text = self.product().read_text(encoding="utf-8")
        self.assertEqual(text.count("already here"), 1)
        self.assertEqual(text.count("- new"), 1)
        self.assertIn(f"moved 1 open lines to {self.product()}", lines)
        self.assertIn(f"skipped 2 lines already in {self.product()}", lines)

    def test_all_duplicates_still_report_and_delete(self):
        self.profile(self.PROFILE)
        self.product().write_text("# Backlog\n\n- same\n", encoding="utf-8")
        target = self.program("prog", [row("A1", state="DONE")], "- same\n")
        code, lines = self.close(target)
        self.assertEqual(code, 0, lines)
        self.assertNotIn("## prog", self.product().read_text(encoding="utf-8"))
        self.assertIn(f"moved 0 open lines to {self.product()}", lines)
        self.assertFalse((target / "backlog.md").exists())

    def test_default_is_the_backlog_beside_the_program(self):
        self.product().parent.mkdir(parents=True, exist_ok=True)
        self.product().write_text("# Backlog\n", encoding="utf-8")
        target = self.program("prog", [row("A1", state="DONE")], "- open one\n")
        code, lines = self.close(target)
        self.assertEqual(code, 0, lines)
        self.assertIn("- open one", self.product().read_text(encoding="utf-8"))
        self.assertFalse((target / "backlog.md").exists())

    def test_same_heading_is_reused(self):
        self.profile(self.PROFILE)
        heading = f"## prog — {self.today}"
        self.product().write_text(f"# Backlog\n\n{heading}\n- first\n", encoding="utf-8")
        target = self.program("prog", [row("A1", state="DONE")], "- second\n")
        self.close(target)
        text = self.product().read_text(encoding="utf-8")
        self.assertEqual(text.count(heading), 1)
        self.assertTrue(text.endswith("- first\n- second\n"), text)

    def test_dry_run_writes_nothing(self):
        self.profile(self.PROFILE)
        target = self.program("prog", [row("A1", state="TODO")], "- open one\n- ~~struck~~\n")
        code, lines = self.close(target, "--dry-run")
        self.assertEqual(code, 0, lines)
        self.assertFalse(self.product().exists())
        self.assertTrue((target / "backlog.md").is_file() and (target / "graph.md").is_file())
        self.assertTrue(any(ln.startswith("would move 2 open lines") for ln in lines), lines)
        self.assertIn(f"ledger: product backlog {self.product()} · moved 2 · skipped 0", lines)
        self.assertTrue(any(ln.startswith("would drop 1 closed lines") for ln in lines), lines)

    def test_sweep_hands_off_every_closed_program(self):
        self.profile(self.PROFILE)
        hub = self.program("hub", [row("A1", state="DONE")], "- hub item\n")
        other = self.program("other", [row("A1", state="DONE")], "- other item\n")
        out = io.StringIO()
        with redirect_stdout(out):
            code = wg.main(["close", str(hub / "graph.md"), "--sweep"])
        self.assertEqual(code, 0, out.getvalue())
        text = self.product().read_text(encoding="utf-8")
        self.assertIn("- hub item", text)
        self.assertIn("- other item", text)
        self.assertFalse((hub / "backlog.md").exists() or (other / "backlog.md").exists())


if __name__ == "__main__":
    unittest.main()
