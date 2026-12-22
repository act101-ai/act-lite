# Handoff verification

The JSON records are historical evidence. Do not edit them to match a new machine or a later release. The portable test checks their bytes and JSON syntax; it does not prove that their recorded commands ran.

Ordinary skills CI discovers `tests/skills/test_ci_handoff_portable.py`. It checks the records and the composed product in this checkout, without the historical checkouts or credentials. The final composition must add `scripts/skills-pin.json` and the pinned skill trees before this test can pass. The test checks the skill list, skill headers, and command entry points; it does not establish byte-for-byte equality with the source repository or replace the composition check. Final integration must also bring the product's own behavioral tests into ordinary CI.

To repeat the historical local acceptance checks, run from the repository root:

```sh
python3 -m unittest discover -s tests/historical-handoff -p 'test_ci_handoff_*.py' -v
```

These checks require the exact local checkouts, Git objects, temporary artifacts, installed tools, and other inputs recorded in the JSON and tests. Missing inputs are failures, not skips. They verify the historical state, not the final composed product, and can require access to private local resources. Do not run them as ordinary CI.
