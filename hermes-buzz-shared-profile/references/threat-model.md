# Threat Model

## Protected assets

- Buzz private key and authentication tag
- Hermes provider credentials and OAuth tokens
- Owner identity and community membership data
- `SOUL.md`, memories, skills, sessions, and `state.db`
- Gateway and ACP command authority

## Trust boundaries

1. The local operator controls the selected Hermes profile.
2. Hermes and `buzz-acp` are separate processes with environment-mediated configuration.
3. Buzz Desktop manages ACP children but does not own Hermes durable state.
4. The Buzz relay and remote messages are untrusted network inputs.
5. Public repositories and CI are permanently non-secret environments.

## Threats and mitigations

| Threat | Mitigation |
|---|---|
| Credential disclosure in argv or logs | Read protected JSON directly; pass values only in the child environment; emit field names, never values |
| Shell injection | Use Python subprocess argument arrays; no `shell=True`, `eval`, or sourced credential files |
| Credential path swap or symlink | Open once with `O_NOFOLLOW`, validate with `fstat`, cap size, and read from that pinned descriptor |
| Permissive credential file | Require current-user ownership and reject all group/other mode bits on the opened descriptor |
| Malformed nested auth tag | Parse both JSON layers and require the expected tag type plus a 64-character hexadecimal claimed owner key; defer cryptographic validity/binding to `buzz-acp` |
| Identity collision | Fail closed unless both the selected-profile gateway and any default multiplexer are explicitly stopped before `buzz-acp` launch |
| ACP orphan after bridge exit | Start a new process group and terminate the group on SIGINT, SIGTERM, errors, and normal cleanup |
| Parent environment secret leakage | Construct a minimal child environment and pass only required Buzz fields, path/home basics, and ACP controls |
| Profile drift | Select one existing profile explicitly on every launch surface; never copy mutable state |
| Accidental publication | Repository tests reject cross-platform operator paths, forbidden state filenames/extensions, and secret-like material; `.gitignore` is defense in depth, not a publication control |
| Harness overwrite race | Create a private temporary file, then use an exclusive hard-link operation that atomically refuses every existing destination |
| Prompt injection or owner compromise through Buzz | Treat remote content as untrusted. Owner-only access is the critical host-security boundary: Buzz ACP may auto-approve requests and ACP can expose host-command tools, so authorized-owner or credential compromise can become host command execution |

## Residual risks

- Environment variables can be inspected by sufficiently privileged local processes.
- Human-readable `hermes gateway status` output may change; parsing therefore fails closed.
- Buzz Desktop can have additional Keychain and foreground-permission boundaries.
- ACP tool curation and Buzz permission semantics are not equivalent to native Hermes.
- The helper checks credential structure, not private-key validity or cryptographic binding between the key, auth tag, and owner identity; `buzz-acp` is authoritative for those checks.
- This package has real-device evidence on macOS only.

## Secret rotation

If credential exposure is suspected, stop both transports, rotate the Buzz identity and Hermes provider credentials at their sources, replace the protected local files, then rerun dry-run and lifecycle verification. Removing a leaked value from Git history does not revoke it.
