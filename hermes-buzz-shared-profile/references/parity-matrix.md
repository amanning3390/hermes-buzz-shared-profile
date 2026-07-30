# Parity Matrix

Use these labels: **PASS**, **LIMITED**, **BLOCKED**, **NOT RUN**, and **PROHIBITED**. Never translate a configuration write, source inspection, or unit test into a live round-trip claim. Evidence IDs resolve in `references/evidence.md`.

| Capability | Status | Evidence | Qualification |
|---|---|---|---|
| Explicit profile resolution | PASS | E-UNIT-001, E-LIVE-DOCTOR-001 | Every generated launch carries `-p <profile>` |
| Shared identity, memory, skills, settings | PASS | E-LIVE-DOCTOR-001 | One profile home, not synchronized copies |
| ACP persistence into canonical `state.db` | PASS | Private integration evidence; see evidence boundary | Verified before packaging; no private database or host path is published |
| Buzz Desktop harness schema generation | PASS | ENV-BUZZ-SCHEMA, E-BUZZ-SCHEMA-001, E-UNIT-001 | Current upstream schema tests plus package contract tests; not a foreground desktop launch |
| Credential structure checks and redaction | PASS | E-UNIT-001 | Ownership/mode, pinned descriptor, two JSON layers, owner shape, and relay URL; not cryptographic key validation |
| Native gateway and standalone bridge overlap | PROHIBITED | E-LIVE-COLLISION-001 | Same identity must not be active twice |
| Standalone process-group cleanup | PASS | E-FAKE-LIFECYCLE-001 | Hermetic sidecar/descendant lifecycle proof; earlier live bridge test remains private evidence |
| Native and ACP tool inventory equality | LIMITED | Design boundary | ACP is intentionally curated |
| Hermes approvals and Buzz permissions equality | LIMITED | Threat model | Buzz ACP may auto-approve; owner-only is the critical host-security boundary |
| Live conversation continuity across processes | LIMITED | Shared-profile contract | Durable state is shared; live process context is not |
| Foreground Buzz Desktop launch with current schema | BLOCKED | None | GUI/Keychain access can require an operator |
| Owner-authored public Buzz round trip | NOT RUN | None | Must send and observe a real message |
| Polling fallback | NOT RUN | None | WebSocket success does not prove fallback |
| Reboot persistence | NOT RUN | None | Service configuration is not physical reboot evidence |
| Linux and Windows lifecycle support | BLOCKED | None | Skill is gated to macOS |

Acceptance requires status, evidence ID, date, component version or commit, and scope to be recorded together. A blocked external gate does not invalidate the profile contract, but it must remain visible.
