# Verification Evidence

Evidence is dated **2026-07-30 UTC** and applies to the pre-publication `0.1.0` release candidate. Re-run every command against the tagged commit before publication and replace local-only entries with public CI/run URLs.

## Environment

| ID | Component | Evidence |
|---|---|---|
| ENV-HERMES | Hermes Agent | Live doctor used Hermes Agent `v0.19.0`; clean source review used commit `4d9541b9c35ea49b54ccee40283b2a0147c0cee1` |
| ENV-BUZZ-SCHEMA | Buzz Desktop harness schema | Reviewed `block/buzz` source commit `7012d86d52fd188b27c7beedeaa132d9c1f61fa8` (`buzz-desktop` package `0.5.2`); no containing release tag was found, so no released minimum is claimed |
| ENV-PYTHON | Python | Local validation used Python `3.12.7`; CI targets Python `3.11` and `3.13` on `macos-14` |

## Evidence records

| ID | Command or method | Result | Scope |
|---|---|---|---|
| E-UNIT-001 | `python -m pytest tests/skills/test_hermes_buzz_shared_profile_skill.py -q` | Final count recorded in `PROGRESS.md` | Hermetic package, schema, security, and fake-process lifecycle checks |
| E-COMPILE-001 | `python -m py_compile hermes-buzz-shared-profile/scripts/shared_profile.py` | PASS | Python syntax |
| E-BUZZ-SCHEMA-001 | `just _ensure-sidecar-stubs`, then `cargo test custom_harnesses --lib` from `desktop/src-tauri` at `ENV-BUZZ-SCHEMA` | 42 passed, 0 failed | Upstream Buzz custom-harness parser, validation, persistence, and registry tests; not a foreground desktop launch |
| E-GUARD-001 | Hermes `_validate_frontmatter`, `_validate_content_size`, and community `scan_skill` | Final verdict recorded in `PROGRESS.md` | Frontmatter, size, and static safety |
| E-LIVE-DOCTOR-001 | `doctor --profile default --hermes-bin hermes` | PASS, redacted output | Live read-only profile resolution and `acp --check`; not a message round trip |
| E-LIVE-COLLISION-001 | Non-dry `launch-bridge` while native gateway was active | Refused before sidecar launch | Live fail-closed collision guard |
| E-FAKE-LIFECYCLE-001 | macOS fake sidecar + descendant lifecycle test | PASS | Process-group shutdown without live Buzz credentials |
| E-BEHAVIOR-001 | Fresh Hermes session loaded the skill and was asked for its ACP/collision contracts | PASS | Skill instruction retrieval, not transport execution |

## Evidence boundary

- Earlier integration work exercised ACP persistence and standalone Buzz lifecycle using private local configuration; no secret-bearing transcript or host path is published here.
- Current Buzz schema compatibility is source-validated and unit-tested, not claimed as a foreground desktop launch.
- No owner-authored public Buzz message, forced polling fallback, physical reboot, Linux lifecycle, or Windows lifecycle is represented as passed.
- A merged commit is not treated as a released minimum. Until public releases containing the reviewed seams are identified, users must verify their installed Hermes and Buzz builds directly.
