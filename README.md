# Hermes Buzz Shared Profile

A macOS Hermes skill and stdlib helper for selecting one durable Hermes profile across CLI, the native Buzz gateway, Buzz Desktop ACP, and standalone `buzz-acp`.

## Why

Copying profile directories splits identity, memory, skills, settings, sessions, and databases. This package instead enforces an explicit `-p <profile>` contract, generates current Buzz custom-harness JSON, performs read-only ACP checks, and fails closed around credential files and same-identity transport collisions. It does not claim native/ACP behavioral parity or validate Buzz credentials cryptographically.

## Compatibility

- macOS only for `0.1.0`.
- Python 3.11 or newer; runtime code uses only the standard library.
- Tested with Hermes Agent `v0.19.0`; review source commit and evidence are in `references/evidence.md`.
- Current custom-harness schema was checked against `block/buzz` commit `7012d86d52fd188b27c7beedeaa132d9c1f61fa8` (`buzz-desktop` package `0.5.2`). No containing release tag was found, so this project does **not** claim a minimum released Buzz version. Verify the installed build's schema before writing app-support files.

Modern Buzz builds may already discover a Hermes preset. Use a custom harness only when the built-in preset is unavailable or when an explicit profile and `HERMES_ACP_SKIP_CONFIGURED_MCP=1` must be pinned. Do not create a decorative duplicate of an equivalent preset.

## Install

After publication, inspect before installing:

```bash
hermes skills inspect amanning3390/hermes-buzz-shared-profile/hermes-buzz-shared-profile
hermes skills install amanning3390/hermes-buzz-shared-profile/hermes-buzz-shared-profile
```

The repository can also be indexed as a tap:

```bash
hermes skills tap add amanning3390/hermes-buzz-shared-profile
```

Then ask a fresh Hermes session to use `hermes-buzz-shared-profile` for a read-only check. The skill entry point is `hermes-buzz-shared-profile/SKILL.md`.

## First run from a clone

Replace `default` only after discovering the intended profile:

```bash
hermes profile list
hermes -p default config path
python3 hermes-buzz-shared-profile/scripts/shared_profile.py doctor \
  --profile default \
  --hermes-bin hermes
python3 hermes-buzz-shared-profile/scripts/shared_profile.py render-harness \
  --profile default
```

The helper prints harness JSON unless `--output` is supplied. Output creation is exclusive: it refuses to overwrite any file. Move an old harness to a private backup before generating its replacement.

For standalone `buzz-acp`, copy the inert credential template outside the repository, replace values locally, set mode `600`, and run `launch-bridge --dry-run` first. That checks file/JSON/URL structure only; `buzz-acp` remains authoritative for private-key validity and cryptographic binding. Never stop the production native gateway merely to test packaging.

## Verification and qualified claims

```bash
python3 -m pytest tests/skills/test_hermes_buzz_shared_profile_skill.py -q
python3 -m py_compile hermes-buzz-shared-profile/scripts/shared_profile.py
```

See:

- `hermes-buzz-shared-profile/references/evidence.md` for dated commands, versions, and evidence boundaries;
- `parity-matrix.md` for PASS/LIMITED/BLOCKED/NOT RUN/PROHIBITED status;
- `threat-model.md` for owner-only and host-command risks;
- `shared-profile-contract.md` for backup and rollback order.

A doctor result or unit test is not a live Buzz message round trip. Foreground Buzz Desktop, public owner messaging, forced polling fallback, physical reboot, Linux, and Windows remain separate gates until exercised.

## Update, uninstall, and rollback

```bash
hermes skills update hermes-buzz-shared-profile
hermes skills uninstall hermes-buzz-shared-profile
```

Uninstalling the skill does not remove generated Buzz harnesses or alter a Hermes profile. Rollback is manual and explicit:

1. stop standalone `buzz-acp` and prove no ACP child remains;
2. remove the generated harness and restore the preserved prior harness, if any;
3. restart `hermes -p <profile> gateway` only after standalone shutdown;
4. restore a Hermes backup only if profile state itself was changed, and never overwrite newer state without another safety copy.

## Troubleshooting

- **Unknown gateway output:** stop; the parser intentionally fails closed. Check the installed Hermes version rather than bypassing the guard.
- **Existing harness destination:** preserve or remove it explicitly; the helper never overwrites.
- **Credential file rejected:** require a regular, current-user-owned, non-symlink file with no group/other permissions.
- **Harness absent in Buzz:** confirm the installed Buzz build supports the reviewed custom-harness schema and that `id`, `label`, `command`, `args`, and `env` were retained.
- **Permission prompt differences:** Buzz ACP may auto-approve requests. Owner-only authorization is a host-security boundary, not equivalent to native Hermes approvals.

## Security

Do not open public issues containing credentials, profile archives, `state.db`, memory, sessions, relay identities, app-support files, or local paths. Use GitHub private Security Advisories as described in `SECURITY.md`.

## License

MIT
