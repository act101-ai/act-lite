"""Every PR starts CI and Skills, so their checks can be required; a first
`scope` job decides from the diff whether the work jobs run or skip."""

import os
from pathlib import Path
import stat
import subprocess
import tempfile
import textwrap
import unittest


WORKFLOWS = Path(__file__).resolve().parents[2] / ".github/workflows"
CI = WORKFLOWS / "ci.yml"
SKILLS = WORKFLOWS / "skills.yml"
BASE = "0123abc"
GATE = "needs.scope.outputs.run != 'false'"

FAKE_GIT = """#!/bin/bash
case "$1" in
  cat-file) exit 0 ;;
  diff)
    shift
    if [ "$*" != "$FAKE_DIFF_ARGS" ]; then
      echo "fake git: unexpected diff args: $*" >&2
      exit 2
    fi
    cat "$FAKE_CHANGED_FILE"
    exit 0 ;;
  *) echo "fake git: unexpected command: $*" >&2; exit 2 ;;
esac
"""


def indent_of(line):
    return len(line) - len(line.lstrip(" "))


def block_after(lines, header):
    """The lines indented under the line equal to `header` (exact match)."""
    start = lines.index(header)
    depth = indent_of(header)
    body = []
    for line in lines[start + 1:]:
        if line.strip() and indent_of(line) <= depth:
            break
        body.append(line)
    return body


def trigger(path, event):
    lines = path.read_text().splitlines()
    on = block_after(lines, "on:")
    return block_after(on, f"  {event}:")


def job(path, name):
    lines = path.read_text().splitlines()
    jobs = block_after(lines, "jobs:")
    return block_after(jobs, f"  {name}:")


def step_script(job_lines, step_id):
    """The dedented `run: |` script of the step with `id: <step_id>`."""
    id_line = next(l for l in job_lines if l.strip() == f"id: {step_id}")
    rest = job_lines[job_lines.index(id_line):]
    run = next(l for l in rest if l.strip() == "run: |")
    return textwrap.dedent("\n".join(block_after(rest, run))) + "\n"


def run_step(script, changed, diff_args, base=BASE, files=()):
    """Run a step script with a fake git; return its GITHUB_OUTPUT as a dict."""
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        fake = tmp / "bin" / "git"
        fake.parent.mkdir()
        fake.write_text(FAKE_GIT)
        fake.chmod(fake.stat().st_mode | stat.S_IEXEC)
        work = tmp / "work"
        work.mkdir()
        for name in files:
            (work / name).parent.mkdir(parents=True, exist_ok=True)
            (work / name).write_text("")
        listing = tmp / "changed"
        listing.write_text("".join(f"{name}\n" for name in changed))
        out = tmp / "github_output"
        out.write_text("")
        env = dict(os.environ)
        env.update(
            PATH=f"{fake.parent}{os.pathsep}{env.get('PATH', '')}",
            BASE=base,
            EVENT="pull_request",
            GITHUB_OUTPUT=str(out),
            FAKE_CHANGED_FILE=str(listing),
            FAKE_DIFF_ARGS=diff_args,
        )
        # GitHub runs `shell: bash` as `bash --noprofile --norc -eo pipefail {0}`.
        done = subprocess.run(
            ["bash", "--noprofile", "--norc", "-eo", "pipefail", "-c", script],
            cwd=work, env=env, capture_output=True, text=True, timeout=10,
        )
        if done.returncode != 0:
            raise AssertionError(f"step failed ({done.returncode}):\n{done.stdout}{done.stderr}")
        outputs = {}
        for line in out.read_text().splitlines():
            key, _, value = line.partition("=")
            outputs[key] = value
        return outputs


class PullRequestTriggerTests(unittest.TestCase):
    def test_pull_request_has_no_path_filter(self):
        for path in (CI, SKILLS):
            with self.subTest(workflow=path.name):
                block = trigger(path, "pull_request")
                keys = [l.strip().split(":", 1)[0] for l in block if l.strip()]
                self.assertNotIn("paths", keys)
                self.assertNotIn("paths-ignore", keys)


class ScopeJobTests(unittest.TestCase):
    CASES = [
        ("docs only", ["docs/a.md"], "false", "false"),
        ("skills only", ["plugin/skills/x/SKILL.md", "tests/skills/test_skill_text.py"], "false", "true"),
        ("mixed", ["docs/a.md", "plugin/skills/x/SKILL.md", "crates/act-lite-core/src/lib.rs"], "true", "true"),
        ("skills workflow", [".github/workflows/skills.yml"], "true", "true"),
        ("ci workflow", [".github/workflows/ci.yml"], "true", "false"),
        ("empty diff", [], "true", "true"),
        # Over a pipe buffer (64 KiB): `grep -q` that exits at the first match must not
        # turn the writer's SIGPIPE into run=false under pipefail.
        ("large diff", ["crates/act-lite-core/src/lib.rs", "plugin/skills/x/SKILL.md"]
         + [f"docs/page-{i:05}.md" for i in range(5000)], "true", "true"),
    ]

    def scripts(self):
        return {
            "ci": step_script(job(CI, "scope"), "diff"),
            "skills": step_script(job(SKILLS, "scope"), "diff"),
        }

    def test_scope_run_output_per_change(self):
        scripts = self.scripts()
        for label, changed, want_ci, want_skills in self.CASES:
            for workflow, want in (("ci", want_ci), ("skills", want_skills)):
                with self.subTest(case=label, workflow=workflow):
                    got = run_step(scripts[workflow], changed, f"--name-only {BASE}...HEAD")
                    self.assertEqual(got.get("run"), want)

    def test_no_base_counts_as_touched(self):
        for workflow, script in self.scripts().items():
            with self.subTest(workflow=workflow):
                got = run_step(script, ["docs/a.md"], f"--name-only {BASE}...HEAD", base="")
                self.assertEqual(got.get("run"), "true")


class JobGateTests(unittest.TestCase):
    def assert_gated(self, lines, needs):
        text = "\n".join(lines)
        self.assertIn(f"    needs: {needs}\n", text + "\n")
        gate = [l for l in lines if l.startswith("    if: ")]
        self.assertEqual(len(gate), 1, text)
        self.assertIn(GATE, gate[0])

    def test_ci_jobs_need_scope(self):
        floor = job(CI, "floor")
        self.assert_gated(floor, "scope")
        self.assertIn(
            "    name: ${{ github.event_name == 'workflow_dispatch' && format('floor ({0})', inputs.os) || 'floor' }}",
            floor,
        )
        for name in ("plugin-launcher-windows", "installer-windows"):
            with self.subTest(job=name):
                self.assert_gated(job(CI, name), "[scope, floor]")

    def test_skills_job_needs_scope(self):
        skills = job(SKILLS, "skills")
        self.assertIn("    name: skill tests", skills)
        self.assert_gated(skills, "scope")


class FloorScopeTests(unittest.TestCase):
    DIFF_ARGS = f"--name-only {BASE} HEAD"

    def script(self):
        return step_script(job(CI, "floor"), "scope")

    def test_workflow_change_is_not_a_rust_change(self):
        rule = [l for l in self.script().splitlines() if "then crates=all" in l]
        self.assertEqual(len(rule), 1)
        self.assertNotIn(r"\.github/", rule[0])

    def test_python_selection(self):
        script = self.script()
        cases = [
            (
                "ci workflow and its test",
                [".github/workflows/ci.yml", "tests/scripts/test_workflow_gates.py"],
                ["tests/scripts/test_workflow_gates.py"],
                "test_workflow_gates.py",
            ),
            ("plugin launcher", ["plugin/bin/act-lite-mcp"], [], "all"),
            ("docs only", ["docs/a.md"], [], ""),
        ]
        for label, changed, files, want in cases:
            with self.subTest(case=label):
                got = run_step(script, changed, self.DIFF_ARGS, files=files)
                self.assertEqual(got.get("python"), want)
                if label == "ci workflow and its test":
                    self.assertEqual(got.get("pkgs"), "")


if __name__ == "__main__":
    unittest.main()
