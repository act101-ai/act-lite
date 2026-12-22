# Findings

- [ ] Delivery blocker: clean CI runners discover the handoff tests but lack access to the pinned private skills checkouts (`.github/workflows/skills.yml`, `tests/skills/test_ci_handoff_n11.py`, `tests/skills/test_ci_handoff_n12.py`). Provide verifiable evidence without exposing credentials or skipping missing evidence before delivery.
- [ ] Historical handoff checks require exact checkout revisions; preserve those revisions and manage the delivery pin explicitly so the retained plugin copies cannot drift unmanaged (`tests/skills/test_ci_handoff_n12.py`).
