# Architecture

```text
                           one writable Hermes profile
                     config / identity / memory / skills
                           sessions / state.db
                                    |
          +-------------------------+-------------------------+
          |                         |                         |
  1. Hermes CLI/Desktop     2. Native Hermes gateway   3. Buzz Desktop BYOH
  hermes -p P ...           hermes -p P gateway        hermes -p P acp
                                    |                         |
                                    |                     ACP protocol
                                    |                         |
                                    +-----------+-------------+
                                                |
                                          Buzz relay/network
                                                |
                                    remote owner + untrusted input

  4. Standalone bridge (mutually exclusive with surface 2 for one identity)
     buzz-acp ──ACP child──> hermes -p P acp
         |
         +──────────────────────────────> Buzz relay/network
```

## Trust boundaries

- **Hermes profile boundary:** Hermes alone owns durable state; no transport owns or synchronizes a profile copy.
- **Native gateway boundary:** the gateway is a Buzz network client and may multiplex platform adapters.
- **Buzz Desktop boundary:** Buzz Desktop owns its managed ACP child lifecycle and UI permission behavior, not Hermes memory.
- **Standalone boundary:** `buzz-acp` receives Buzz credentials in a minimal environment and launches a selected-profile ACP child.
- **Network boundary:** relay messages are untrusted; owner-only filtering is the critical authorization boundary because Buzz ACP may auto-approve host-capable ACP tools.

## Separation of concerns

- Native gateway and `buzz-acp` own transport processes, not profile copies.
- The helper validates and launches; it does not modify `config.yaml` directly.
- Credentials cross only into the standalone sidecar's minimal child environment.
- Native Hermes Buzz and standalone `buzz-acp` must not use one identity concurrently.

## Why one repository is also one skill

The public repository is the skill distribution unit. `SKILL.md` contains the agent-facing procedure, deterministic logic lives in `scripts/`, and deeper security/state material lives in `references/`. This avoids a thin pointer skill and avoids duplicating implementation between repositories.
