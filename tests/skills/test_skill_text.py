"""The text of the process skills: its size, what stays removed, and that it matches the tool."""

from __future__ import annotations

import re
import sys
import unittest
from pathlib import Path

SKILLS = Path(__file__).resolve().parents[2] / "plugin" / "skills"
REFS = SKILLS / "work-graph" / "references"
sys.path.insert(0, str(SKILLS / "work-graph" / "scripts"))

import work_graph as wg  # noqa: E402
import work_graph_run as run  # noqa: E402

PROCESS = ("define-work", "plan-work", "execute-work", "deliver-work", "work-graph")
BUDGET = 5000
REMOVED = ("re-plan", "reopen", "risk path", "risk-path", "follow-up", "followup", "never as an appended amendment",
           "green at base", "needs operator", "review focus", "ask the operator first", "stops and asks the operator", "attempt cap",
           "3 attempts", "block <")
REMOVED_CASE = ("BLOCKED",)  # the lower-case word stays: "a blocked rollback" is a severity
SESSION_TOOLS = (
    "Graph edits and archive operations are controller chores", "never use a node `Unit:`", "`Unit: <program>`",
    "Run a node's check alone as one command", "with at most trailing `2>&1`", "Do not pipe it through `tee` or `cat`",
    "chain it with a write", "A pipe anywhere is no match", "BIONIC_*", "RUST_*", "CARGO_*", "CLICOLOR*",
    '`; echo "exit=$?"`', "once before starting each row", "call `compact` without parameters",
    "reply text as the P7 record (`done`)")


def read(path: Path) -> str:
    return path.read_text(encoding="utf-8")


def flat(text: str) -> str:
    return " ".join(text.split())


def process_files() -> list[Path]:
    return sorted(path for name in PROCESS for path in (SKILLS / name).rglob("*.md"))


def headings(name: str) -> set[str]:
    return set(re.findall(r"(?m)^## (\d+)\. ", read(REFS / name)))


def tool_commands() -> list[str]:
    """The subcommand names of the tool, read from its two parsers."""
    names: list[str] = []
    for parser in (wg.build_parser(), run.build_parser()):
        for action in parser._actions:
            if action.dest == "command":
                names += list(action.choices)
    return names


class SkillTextTests(unittest.TestCase):
    def test_budget(self):
        counts = {path.relative_to(SKILLS).as_posix(): len(read(path).split()) for path in process_files()}
        total = sum(counts.values())
        listing = "\n".join(f"{count:6d}  {name}" for name, count in counts.items())
        self.assertLessEqual(total, BUDGET, f"\n{listing}\n{total:6d}  total (the budget is {BUDGET} words)")

    def test_removed_text_stays_removed(self):
        for path in process_files():
            text = flat(read(path)).lower()
            for phrase in REMOVED:
                with self.subTest(file=path.relative_to(SKILLS).as_posix(), phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_the_blocked_state_stays_removed(self):
        for path in process_files():
            text = flat(read(path))
            for phrase in REMOVED_CASE:
                with self.subTest(file=path.relative_to(SKILLS).as_posix(), phrase=phrase):
                    self.assertNotIn(phrase, text)

    def test_a_defect_in_a_unit_is_never_deferred(self):
        text = flat(read(SKILLS / "diagnose-defect" / "SKILL.md"))
        self.assertIn("fixed in the unit, on the unit's branch, even outside the unit's files", text)
        self.assertIn("never deferred to a new unit", text.replace("It is never", "never"))

    def test_citations_resolve(self):
        targets = {"common": headings("process-common.md"), "format": headings("graph-format.md")}
        for path in sorted(SKILLS.rglob("*.md")):
            for kind, number in re.findall(r"\b(common|format) §(\d+)", read(path)):
                with self.subTest(file=path.relative_to(SKILLS).as_posix(), citation=f"{kind} §{number}"):
                    self.assertIn(number, targets[kind])

    def test_commands_match_the_tool(self):
        spans = [span.split() for span in re.findall(r"`([^`\n]+)`", read(REFS / "process-common.md"))]
        commands = tool_commands()
        self.assertGreaterEqual(len(commands), 11, commands)
        for name in commands:
            with self.subTest(command=name):
                self.assertTrue(any(name in span for span in spans), f"`{name}` is not named in process-common.md")
        for gone in ("reopen", "need"):
            with self.subTest(removed=gone):
                self.assertNotIn(gone, commands)
                self.assertFalse(any(gone in span for span in spans), f"process-common.md names `{gone}`")

    def test_session_tools(self):
        text = flat(read(REFS / "session-tools.md"))
        for phrase in SESSION_TOOLS:
            with self.subTest(phrase=phrase):
                self.assertIn(flat(phrase), text)

    def test_the_gates_are_stated(self):
        common = read(REFS / "process-common.md")
        for gate in ("Gate 1", "Gate 2"):
            with self.subTest(gate=gate):
                self.assertIn(gate, common)
        for name in PROCESS[:4]:
            with self.subTest(skill=name):
                self.assertIn("decisions.md", read(SKILLS / name / "SKILL.md"))

    def test_define_and_plan_end_with_a_prompt_for_a_clean_session(self):
        for name, prompt, goes_into in (("define-work", "plan the work in <design path> on branch <branch>", "plan-work"),
                                        ("plan-work", "run the work graph in <graph path> on branch <branch>",
                                         "execute-work")):
            with self.subTest(skill=name):
                text = read(SKILLS / name / "SKILL.md")
                self.assertIn(f"``` {prompt} ```", flat(text))
                self.assertIn("Never offer to", flat(text))
                self.assertIn(f"continue into {goes_into}", flat(text))
                self.assertNotIn(f"continue with {goes_into}", flat(text))
                self.assertIn("operator's procedure", flat(text))
        for path in process_files():
            with self.subTest(file=path.relative_to(SKILLS).as_posix()):
                self.assertNotIn("Any session can continue", read(path))

    def test_deliver_work_closes_the_program(self):
        text = flat(read(SKILLS / "deliver-work" / "SKILL.md"))
        for phrase in ("**Close the program,**", "`work_graph.py close <graph> --sweep --approval \"<words>\"`", "quote exactly what the operator wrote", "Never invent them", "commit its changes",
                       "leaves no `graph.md`, `history.md` or `nodes/` behind", "carries each node that is not `DONE` or `DROPPED`",
                       "The PR body lists them as carried to the backlog", '"Ledger" section', "ledger summary of `close`",
                       "each other program of the repository", "keeps a program that a still-open program's files name"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)
        self.assertNotIn("is not finished: say so and stop", text)
        self.assertLess(text.index("**Review,**"), text.index("**Close the program,**"))
        self.assertLess(text.index("**Close the program,**"), text.index("**Open the PR**"))

    def test_failures_go_to_triage(self):
        text = flat(read(SKILLS / "execute-work" / "SKILL.md"))
        for phrase in ("fresh triage subagent (`judgment`)", "mechanical", "implementation", "judgment and a design problem",
                       "`root cause:`", "`proposed solution:`", "with no limit on attempts"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)

    def test_drop_resume_and_standalone_ledger_are_documented(self):
        common = flat(read(REFS / "process-common.md"))
        self.assertIn("`drop <id> --reason", common)
        self.assertIn("`start <id> [--resume]`", common)
        self.assertIn("`decisions.md`", flat(read(SKILLS / "define-work" / "SKILL.md")))
        self.assertIn("work_graph.py decide <decisions.md>", flat(read(SKILLS / "deliver-work" / "SKILL.md")))
        self.assertIn("start <id> --resume", flat(read(SKILLS / "execute-work" / "SKILL.md")))

    def test_take_it_from_here_runs_the_line_to_the_final_pr(self):
        raw = read(SKILLS / "take-it-from-here" / "SKILL.md")
        text = flat(raw)
        self.assertRegex(raw, r"(?m)\A---\nname: take-it-from-here\ndescription: \S.*\n---\n")
        stages = [text.index(f"| {name} |") for name in PROCESS[:4]]
        self.assertEqual(stages, sorted(stages))
        for command in re.findall(r"`(decide|approve|log|check|status|report)\b", raw):
            with self.subTest(command=command):
                self.assertIn(command, tool_commands())
        for phrase in ("Ask the operator nothing before Gate 2", "**No interview** (define-work step 3)",
                       "**No hand-over prompt and no gate at the design**", "--by author`",
                       'This replaces "A request to run a graph never approves unseen rows" (common §6)',
                       "When a row is `proposed`, run `approve all --words",
                       "quote exactly the operator's words that started this skill",
                       "they are not the operator's review", "An `open` row stays `open`",
                       "accept every decision, or review them by id", '`log "Gate 2: <ids> accepted: <words>"`',
                       "--replaces D<n> --by operator --words", "Small work has no ledger",
                       "Cut a stack base branch at the default branch head", "its PR targets that branch",
                       "up through every branch above it", "run one Gate 2 for all programs",
                       "Open one final PR from the top of the stack to the default branch", "Never merge a PR",
                       "Stop only at Gate 2, at the final PR",
                       "A stage that is partly done is finished, not restarted"):
            with self.subTest(phrase=phrase):
                self.assertIn(phrase, text)


if __name__ == "__main__":
    unittest.main()
