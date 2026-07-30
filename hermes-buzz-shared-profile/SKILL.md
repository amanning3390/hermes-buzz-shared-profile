---
name: hermes-buzz-shared-profile
description: Share one Hermes profile across Buzz and ACP surfaces.
version: 0.1.0
author: mr-r0b0t.eth (amanning3390) + Hermes Agent
license: MIT
platforms: [macos]
prerequisites:
  commands: [hermes, python3]
metadata:
  hermes:
    tags: [hermes, buzz, acp, profiles, macos, security]
    related_skills: [hermes-agent, hermes-acp-integration, buzz-community-setup]
    requires_toolsets: [terminal]
---

# Hermes Buzz Shared Profile Skill

Configure Hermes CLI, the native Buzz gateway, Buzz Desktop ACP, and standalone `buzz-acp` to select one existing writable profile explicitly. This skill does not distribute profile contents, synchronize copies, or claim that ACP and native gateway behavior are identical.

## When to Use

Use this skill when a user wants the same Hermes identity, memory, skills, settings, and session database available through several Buzz and ACP launch surfaces.

Do not use it to:

- clone or synchronize profile directories;
- publish a live profile, credentials, memory, sessions, or `state.db`;
- run native Hermes Buzz and standalone `buzz-acp` concurrently with one identity;
- promise identical tool curation or permission behavior across surfaces.

## Prerequisites

- macOS, Python 3.11 or newer, and a current `hermes` executable.
- One existing Hermes profile selected by name; `default` is valid.
- Native Buzz configured separately if that surface is required.
- Buzz Desktop or an executable `buzz-acp` sidecar for those optional surfaces.
- Standalone bridge credentials in an explicitly selected JSON file owned by the current user with mode `600`.

Never request credential values in chat. The bridge file must contain non-empty `BUZZ_PRIVATE_KEY`, `BUZZ_AUTH_TAG`, and `BUZZ_RELAY_URL` strings. `BUZZ_AUTH_TAG` must encode an owner public key in its second JSON-list element. Copy `${HERMES_SKILL_DIR}/templates/buzz-credentials.example.json` to a private location, replace its inert placeholders locally, and set mode `600`; never edit credentials inside the installed skill directory.

## How to Run

Use the bundled helper through the `terminal` tool. Replace `<profile>` and paths with values discovered on the current host:

```bash
python3 ${HERMES_SKILL_DIR}/scripts/shared_profile.py doctor \
  --profile <profile> \
  --hermes-bin hermes
```

The helper uses subprocess argument arrays, never a shell, and emits redacted JSON. Run `--help` on the script or a subcommand for the complete interface.

## Quick Reference

| Goal | Command |
|---|---|
| Read-only profile and ACP check | `python3 ${HERMES_SKILL_DIR}/scripts/shared_profile.py doctor --profile <profile>` |
| Print a Buzz harness | `python3 ${HERMES_SKILL_DIR}/scripts/shared_profile.py render-harness --profile <profile>` |
| Write a new Buzz harness | Add `--output <custom-harness-directory>/hermes-<profile>.json`; existing files are refused |
| Check bridge input structure | `python3 ${HERMES_SKILL_DIR}/scripts/shared_profile.py launch-bridge --profile <profile> --credential-file <file> --buzz-acp-bin <path> --dry-run` |
| Launch standalone bridge | Repeat without `--dry-run`, only after stopping the native gateway |
| Stop standalone bridge | Send SIGINT/SIGTERM to the helper; it terminates the bridge process group |
| Restore native transport | `hermes -p <profile> gateway start` after the bridge exits |

Canonical contracts:

```text
CLI:             hermes -p <profile> ...
Native gateway:  hermes -p <profile> gateway ...
ACP:             hermes -p <profile> acp
Buzz harness:    hermes -p <profile> acp
Standalone:      buzz-acp -> hermes -p <profile> acp
```

Skills Hub support bundle:

- [deterministic helper](scripts/shared_profile.py)
- [inert Buzz credential template](templates/buzz-credentials.example.json)
- [inert custom-harness example](templates/hermes-shared-agent.example.json)
- [architecture](references/architecture.md)
- [verification evidence](references/evidence.md)
- [parity matrix](references/parity-matrix.md)
- [provenance](references/provenance.md)
- [shared-profile contract](references/shared-profile-contract.md)
- [threat model](references/threat-model.md)

## Procedure

1. **Discover before changing anything.** Use `terminal` to run `hermes profile list`, `hermes -p <profile> config path`, `hermes -p <profile> gateway status`, and executable discovery. Do not infer paths from another machine.

2. **Protect existing state.** Create a restricted backup with `hermes -p <profile> backup -o <private-path>` and verify the resulting archive before editing launch configuration. Keep backups outside any public repository.

3. **Choose one canonical profile.** Prefer an existing profile with the intended identity. Do not copy `SOUL.md`, memories, skills, sessions, or databases into a second profile to simulate sharing.

4. **Run the read-only doctor.** The command must confirm explicit profile resolution and `acp --check`. Treat missing executables, non-zero commands, and ambiguous output as blockers.

5. **Generate the Buzz Desktop harness.** Use `render-harness`; do not hand-edit JSON. The generated contract is:

   ```json
   {
     "id": "hermes-<profile>",
     "label": "Hermes (<profile>)",
     "command": "hermes",
     "args": ["-p", "<profile>", "acp"],
     "env": {"HERMES_ACP_SKIP_CONFIGURED_MCP": "1"}
   }
   ```

   The inert schema example is `${HERMES_SKILL_DIR}/templates/hermes-shared-agent.example.json`. Write only to the custom-harness directory discovered for the installed Buzz build. The helper refuses every existing destination; move the old file to a private backup before generating a replacement.

6. **Check standalone credential structure.** Run `launch-bridge --dry-run`. It opens the file without following symlinks, verifies descriptor ownership and mode, parses both JSON layers, checks the claimed owner-key shape and `wss://` relay URL, resolves executables, and prints only field names. `buzz-acp` remains authoritative for private-key validity and cryptographic binding.

7. **Perform a transport handoff, never a collision.** Stop the native gateway, confirm it is stopped, then launch the standalone bridge without `--dry-run`. The launcher independently refuses a running or ambiguous gateway state.

8. **Verify shutdown.** Stop the helper and confirm neither `buzz-acp` nor its child `hermes -p <profile> acp` remains. Restart the native gateway only after the standalone process group is gone.

9. **Report qualified parity.** Distinguish shared durable state from surface behavior. Record blocked manual gates as blocked rather than passed.

## Pitfalls

- **A shared profile is not a synchronized profile.** There must be one writable home and one canonical `state.db` on a local filesystem.
- **Explicit profile selection is mandatory.** Bare `hermes acp` can silently select a different profile in another launch context.
- **Two transports can impersonate one identity.** Native Buzz and standalone `buzz-acp` must not overlap.
- **ACP and native tools differ intentionally.** ACP exposes a curated interface, while native Hermes may expose broader tools and different approvals.
- **Buzz permission semantics are not Hermes approval parity.** Document the boundary instead of claiming equivalence.
- **Owner-only is the host-security boundary.** Buzz ACP may auto-approve ACP permission requests, and ACP can expose host-command tools. Compromise of the authorized owner identity or bridge credentials can therefore become host command execution.
- **Configured MCP startup can duplicate or stall clients.** Keep `HERMES_ACP_SKIP_CONFIGURED_MCP=1` in Buzz-managed ACP harnesses.
- **Profile files are sensitive.** Never publish `.env`, `auth.json`, `state.db`, memories, sessions, logs, backups, app-support records, or identity material.
- **Gateway status parsing fails closed.** If the installed Hermes version emits an unknown status format, inspect source/docs and update the parser rather than bypassing the guard.
- **This release is macOS-gated.** Do not represent Linux or Windows lifecycle support as tested.

Load `references/architecture.md` for the component boundary, `references/shared-profile-contract.md` for state ownership, `references/threat-model.md` for security assumptions, `references/parity-matrix.md` and `references/evidence.md` for acceptance claims, and `references/provenance.md` before making upstream or historical claims.

## Verification

A configuration is accepted only when this read-only command returns JSON with `"ok": true`:

```bash
python3 ${HERMES_SKILL_DIR}/scripts/shared_profile.py doctor \
  --profile <profile> \
  --hermes-bin hermes \
  --harness <generated-harness.json>
```

For standalone bridge use, also require a successful redacted dry run, a real ACP initialization through the selected profile, graceful bridge shutdown with no orphan, and restoration of the native gateway. A public-message round trip, reboot persistence, and foreground Buzz Desktop launch remain separate manual gates until actually exercised.
