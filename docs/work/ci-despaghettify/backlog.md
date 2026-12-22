# Findings

- [x] Portable product checks separated from historical handoff checks in `8db809a`; final composed behavior fixtures pass in `635c9eb`. Historical checks remain explicit and fail when evidence is missing.
- [x] Final skills pin `21f922ba0fdaddacea6f12e1cdbd5dcdd47cd34e` is shared by both compositions; drift checks cover managed entries, links and executable modes (`635c9eb`, private act `2d7fa477e`).
- [ ] Independent direct remote installation and published update propagation remain unverified; local mirror install and local two-version update/rollback passed. Historical temporary evidence must be retained through delivery.
- [ ] Remote shadow activation remains disabled pending tool identity, candidate isolation and protected-base verification. Actual paired-run parity and costs are unknown; no existing check retirement is authorized.
