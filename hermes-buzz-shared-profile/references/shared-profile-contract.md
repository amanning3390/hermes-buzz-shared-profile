# Shared Profile Contract

## Invariant

One Hermes profile directory is the sole writable owner of identity, settings, memory, skills, sessions, and `state.db`. Every launch surface selects that profile explicitly; no synchronization layer copies mutable state.

## Durable state

| State | Canonical owner | Shared? |
|---|---|---|
| `config.yaml` | Selected Hermes profile | Yes |
| `.env` and `auth.json` | Selected Hermes profile | Yes, never published |
| `SOUL.md`, memories, skills | Selected Hermes profile | Yes |
| `state.db` and session routing | Selected Hermes profile | Yes |
| Buzz ACP process and live streams | Launching surface | No |
| Tool approvals and surface permissions | Launching surface | Qualified |

The canonical profile must remain on one local filesystem. Do not place a live SQLite database on network storage or run competing writers from copied profile homes.

## Launch contracts

```text
hermes -p <profile> ...
hermes -p <profile> gateway ...
hermes -p <profile> acp
buzz-acp -> hermes -p <profile> acp
```

Buzz Desktop harnesses additionally set `HERMES_ACP_SKIP_CONFIGURED_MCP=1` so the host, rather than each ACP child, owns configured MCP startup.

## Lifecycle rule

Native Hermes Buzz and standalone `buzz-acp` must never use the same Buzz identity concurrently. Handoff order:

1. Stop native gateway.
2. Prove it is stopped.
3. Start standalone bridge.
4. Exercise ACP.
5. Stop bridge and its full process group.
6. Prove no ACP child remains.
7. Restart native gateway.

Unknown gateway state is a failure, not permission to continue.

## Backup and rollback

Before installation, create a private backup with `hermes -p <profile> backup -o <private-path>`. Verify that the archive opens and that any extracted SQLite database passes an integrity check in a temporary restore location.

Rollback removes generated harnesses and launchers, restores preserved app-support records if they were changed, and restores the Hermes backup only when profile state itself was modified. Never overwrite a newer profile without a separate safety copy.
