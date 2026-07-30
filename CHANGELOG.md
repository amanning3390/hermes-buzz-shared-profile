# Changelog

All notable changes will be documented here. This project follows Semantic Versioning.

## [Unreleased]

Target release: `0.1.0`. Do not replace this heading with a dated release until the public GitHub installation test and CI run pass.

### Added

- Initial macOS shared-profile skill.
- Deterministic Buzz custom-harness generation.
- Read-only Hermes profile and ACP doctor.
- Fail-closed credential and gateway collision validation.
- Minimal-environment standalone bridge supervision.
- State contract, parity matrix, threat model, provenance, CI, and tests.

### Security

- Pin credential reads to one `O_NOFOLLOW` file descriptor with ownership, mode, and size checks.
- Prevent parent-environment secret inheritance and NUL-bearing environment values.
- Install signal handlers before sidecar spawn and supervise the full process group.
- Create harness files exclusively without predictable temporary names or overwrite races.

### Fixed

- Add the required Buzz harness `label` and normalize profile names to current Hermes/Buzz ID rules.
- Bind doctor validation to the requested Hermes command rather than trusting the harness document.
- Remove invalid pip caching from CI and align tests with Hermes contributor placement.
