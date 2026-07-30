# Provenance

Reviewed on 2026-07-30 UTC.

## Authoritative guidance

- [Hermes contribution guide](https://github.com/NousResearch/hermes-agent/blob/main/CONTRIBUTING.md)
- [Creating Skills](https://hermes-agent.nousresearch.com/docs/developer-guide/creating-skills)
- [Optional Skills Catalog](https://hermes-agent.nousresearch.com/docs/reference/optional-skills-catalog)

The placement decision follows the guidance that broadly useful capabilities belong in bundled skills, official-but-non-universal capabilities may be optional skills, and specialized community integrations belong in the Skills Hub.

## Capability lineage

- [NousResearch/hermes-agent#70404](https://github.com/NousResearch/hermes-agent/pull/70404) — merged cross-provider ACP model choices at `615a0d91419ce0e2058a0ae5f2250d7b5555c78e`.
- [NousResearch/hermes-agent#70405](https://github.com/NousResearch/hermes-agent/pull/70405) — merged host-controlled configured-MCP isolation at `939670cc4e83eb948a2c4a2b666a1356a0de4e29`.
- [block/buzz#2773](https://github.com/block/buzz/pull/2773) — merged generic bring-your-own-harness runtime at `95fdf978800982389b120c66ff5e766d785419c7`.
- [block/buzz#3420](https://github.com/block/buzz/pull/3420) — merged per-runtime environment defaults and Hermes MCP isolation at `6300a6b1d03e32c473c7b6568df663c8927565cf`.
- [block/buzz#2655](https://github.com/block/buzz/pull/2655) — open release-aware packaged-sidecar resolution at review time.

This repository does not vendor code from those projects. It composes their public interfaces and records which behavior is upstream, pending, or surface-specific. The current harness schema was reviewed at Buzz source commit `7012d86d52fd188b27c7beedeaa132d9c1f61fa8`; no containing release tag was found. Merge commits and source checkouts are not represented as released minimum versions.

## Evidence boundary

The initial integration audit exercised a real Hermes profile, native Buzz gateway, ACP persistence, Buzz custom harnesses, and standalone bridge lifecycle on macOS. Machine-specific paths, identities, credentials, databases, backups, logs, app-support records, and session identifiers were excluded from this package.
