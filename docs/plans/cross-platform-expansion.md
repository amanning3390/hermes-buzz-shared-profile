# Plan: Expand hermes-buzz-shared-profile to Linux and Windows

## Current state

v0.1.0 is macOS-only with 10 platform-specific code paths that hard-gate on
`sys.platform != "darwin"`. Hermes itself is Tier 1 on macOS, Windows, and
Linux — so the skill's macOS-only gate is a self-imposed limitation, not an
upstream constraint.

## Platform matrix from Hermes docs

| Platform | Tier | Gateway supervisor | Process model | Key differences |
|---|---|---|---|---|
| **macOS** | 1 | launchd | POSIX (`killpg`, `setsid`, `SIGTERM`/`SIGKILL`) | Current baseline |
| **Linux** | 1 | systemd or detached process | POSIX (same as macOS) | Gateway status output differs; PATH candidates differ |
| **Windows** | 1 | Scheduled Tasks (`schtasks`) + Startup folder fallback | Win32 (`CREATE_NEW_PROCESS_GROUP`, `CTRL_BREAK_EVENT`, `TerminateProcess`) | No `killpg`/`setsid`/`SIGKILL`/`O_NOFOLLOW`/`getuid`; permission model is ACLs not chmod bits; PATH uses `%LOCALAPPDATA%` layout |

## Gap analysis: 10 code paths to make platform-conditional

### 1. CLI platform gate (`main()`, line 502)

**Current:** `if sys.platform != "darwin": exit 2`

**Plan:** Remove the hard gate. Allow `darwin`, `linux`, `win32`. Keep the
error for any other platform (e.g. `cygwin`, `aix`) with a clear message.

```python
SUPPORTED_PLATFORMS = {"darwin", "linux", "win32"}
if sys.platform not in SUPPORTED_PLATFORMS:
    print(f"error: supported platforms are macOS, Linux, and Windows; got {sys.platform}", file=sys.stderr)
    return 2
```

### 2. Process group creation (`Popen`, line 442)

**Current:** `subprocess.Popen(..., start_new_session=True)`

**Plan:** Platform-conditional creation flags.

```python
import sys
if sys.platform == "win32":
    creationflags = subprocess.CREATE_NEW_PROCESS_GROUP
    kwargs = {"creationflags": creationflags}
else:
    kwargs = {"start_new_session": True}
process = subprocess.Popen([buzz_acp, *extra_args], env=environment, **kwargs)
```

### 3. Process group signaling (`_signal_process_group`, line 311)

**Current:** `os.killpg(group_id, signum)`

**Plan:** On Windows, use `subprocess.Popen.send_signal(CTRL_BREAK_EVENT)`
or `os.kill(pid, signal.CTRL_BREAK_EVENT)`. On POSIX, keep `os.killpg`.

```python
def _signal_process_group(process: subprocess.Popen, signum: int) -> None:
    if sys.platform == "win32":
        process.send_signal(signum)
    else:
        os.killpg(process.pid, signum)
```

Note: the function signature changes from `(group_id, signum)` to
`(process, signum)` on Windows because Windows process groups are tied to
the Popen object, not a separate `getpgid` call.

### 4. Signal set (`SIGTERM`/`SIGINT`/`SIGKILL`, lines 325-336, 438)

**Current:** `signal.SIGTERM` → `signal.SIGKILL` escalation

**Plan:**
- **POSIX:** `SIGTERM` → `SIGKILL` (unchanged)
- **Windows:** `signal.CTRL_BREAK_EVENT` → `process.kill()` (which calls
  `TerminateProcess`). No `SIGKILL` exists on Windows.

```python
if sys.platform == "win32":
    GRACEFUL_SIGNAL = signal.CTRL_BREAK_EVENT
    # escalation: process.kill() (TerminateProcess)
else:
    GRACEFUL_SIGNAL = signal.SIGTERM
    # escalation: os.killpg(group_id, signal.SIGKILL)
```

For signal handler registration (`signal.signal`), Windows supports
`SIGINT` and `SIGTERM` but `SIGTERM` is effectively a no-op — use
`SIGINT` on Windows for the keyboard interrupt path.

### 5. Process group existence check (`_process_group_exists`, line 301)

**Current:** `os.killpg(group_id, 0)`

**Plan:** On Windows, use `process.poll() is None` (the Popen object
tracks liveness). On POSIX, keep `os.killpg`.

```python
def _process_group_exists(process: subprocess.Popen) -> bool:
    if sys.platform == "win32":
        return process.poll() is None
    try:
        os.killpg(process.pid, 0)
    except ProcessLookupError:
        return False
    return True
```

### 6. Credential file open flags (`O_NOFOLLOW`, line 87)

**Current:** `os.O_NOFOLLOW` in the open flags

**Plan:** `O_NOFOLLOW` is POSIX-only. On Windows, check for symlinks
before opening via `os.path.islink()`, then open normally. Windows
doesn't have the same symlink-attack surface (requires developer mode
or admin to create symlinks), but the check is still good practice.

```python
if sys.platform == "win32":
    if os.path.islink(candidate):
        raise SharedProfileError("credential file must not be a symlink")
    flags = os.O_RDONLY | os.O_CLOEXEC
else:
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
```

### 7. File ownership check (`os.getuid()`, line 98)

**Current:** `details.st_uid != os.getuid()`

**Plan:** `os.getuid()` does not exist on Windows. On Windows, skip the
Unix ownership check (the ACL model is different) and rely on the
permission-bit check (which will be a no-op on Windows — see below).
Document this as a platform-specific limitation in the threat model.

```python
if sys.platform != "win32":
    if details.st_uid != os.getuid():
        raise SharedProfileError("credential file must be owned by the current user")
```

### 8. File permission bits (`stat.S_IMODE & 0o077`, line 102)

**Current:** Reject if any group/other permission bits are set

**Plan:** On Windows, `st_mode` permission bits are always `0o666`
regardless of actual ACLs. The check is meaningless. Skip it on Windows
and document that Windows credential file protection relies on ACLs,
not Unix permission bits. Optionally, add a Windows ACL check using
`win32security` (would add a dependency — prefer to document the gap
and let the operator set ACLs manually for v0.2.0).

```python
if sys.platform != "win32":
    if stat.S_IMODE(details.st_mode) & 0o077:
        raise SharedProfileError("credential file must not be accessible by group/others (use mode 600)")
```

### 9. Gateway status parser (`parse_gateway_running`, line 209)

**Current:** Parses launchd-specific markers:
- `"gateway is supervised by launchd (pid "`
- `"detached fallback process is running (pid "`
- `"detached gateway process is running (pid "`

**Plan:** Add platform-specific marker sets. From the Hermes Windows
docs, `hermes gateway status` on Windows shows:
- schtasks registration state
- Startup folder shortcut state
- running PID

On Linux, the gateway may be supervised by systemd or a detached process.

New markers to add:
```python
# Linux/systemd
"gateway is supervised by systemd (pid ",
"gateway service is active (pid ",

# Windows
"gateway is running (pid ",  # schtasks or startup
"HermesGateway",  # schtasks task name in status output
```

Keep the fail-closed behavior: unknown output → error, not guess.

### 10. PATH candidates (`build_bridge_environment`, line 360)

**Current:** macOS-specific PATH:
```python
"/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin", "/usr/sbin", "/sbin"
```

**Plan:** Platform-conditional PATH candidates.

```python
if sys.platform == "win32":
    path_candidates = (
        str(Path(hermes_bin).parent),
        str(Path.home() / ".local" / "bin"),
        str(Path(os.environ.get("LOCALAPPDATA", "")) / "hermes" / "hermes-agent" / "venv" / "Scripts"),
        str(Path(os.environ.get("SystemRoot", r"C:\\Windows")) / "System32"),
        str(Path(os.environ.get("SystemRoot", r"C:\\Windows")) / "System32" / "Wbem"),
    )
elif sys.platform == "linux":
    path_candidates = (
        str(Path(hermes_bin).parent),
        str(Path.home() / ".local" / "bin"),
        str(Path.home() / ".cargo" / "bin"),
        "/usr/local/bin",
        "/usr/bin",
        "/bin",
        "/usr/sbin",
        "/sbin",
        "/snap/bin",
    )
else:  # darwin
    path_candidates = (
        str(Path(hermes_bin).parent),
        str(Path.home() / ".local" / "bin"),
        str(Path.home() / ".cargo" / "bin"),
        "/opt/homebrew/bin",
        "/usr/local/bin",
        "/usr/bin",
        "/bin",
        "/usr/sbin",
        "/sbin",
    )
```

## Additional changes

### Frontmatter

```yaml
platforms: [macos, linux, windows]
```

### CI matrix

```yaml
strategy:
  fail-fast: false
  matrix:
    os: [macos-14, ubuntu-latest, windows-latest]
    python-version: ["3.11", "3.13"]
```

### Tests

- Remove `@pytest.mark.skipif(sys.platform != "darwin")` from
  `test_launcher_terminates_fake_sidecar_process_group` — make it
  platform-conditional with platform-specific fake sidecar scripts.
- Add Windows fake sidecar test (PowerShell or Python-based).
- Add Linux gateway status parser tests.
- Add Windows gateway status parser tests.
- Update `test_cli_fails_closed_outside_macos` →
  `test_cli_fails_closed_on_unsupported_platform` (test with
  `sys.platform = "aix"` or similar).
- Update `test_bridge_environment_does_not_inherit_unrelated_secrets`
  with platform-conditional PATH assertions.
- Add tests for `O_NOFOLLOW` conditional and ownership check
  conditional.

### Documentation

- SKILL.md: update Prerequisites, Pitfalls, and platform claims.
- README.md: update Compatibility section.
- references/threat-model.md: add Windows ACL gap as residual risk.
- references/parity-matrix.md: update Linux/Windows rows from
  BLOCKED to PASS (after real-device evidence) or LIMITED.
- references/evidence.md: add Linux and Windows evidence records.
- CHANGELOG.md: add `[0.2.0]` section.
- PROGRESS.md: update status.

### Threat model additions

- **Windows ACL gap:** Unix permission bits are not enforced on
  Windows. Credential file protection relies on NTFS ACLs, which the
  helper cannot check without `win32security` (a dependency). For
  v0.2.0, document this as a residual risk and recommend manual ACL
  verification. For a future v0.3.0, consider an optional
  `win32security`-based ACL check gated on `sys.platform == "win32"`.
- **Windows process group limitations:** `CTRL_BREAK_EVENT` only
  works within the same console process group. If `buzz-acp` is
  launched with `CREATE_NEW_PROCESS_GROUP`, it won't receive
  `CTRL_C_EVENT` from the parent console. `CTRL_BREAK_EVENT` is the
  correct signal, but it requires the child to handle it. If the
  child doesn't handle `CTRL_BREAK_EVENT`, escalation to
  `TerminateProcess` is the only option — which is less graceful than
  POSIX `SIGTERM`.
- **Windows symlink attacks:** Creating symlinks on Windows requires
  Developer Mode or admin privileges, reducing the attack surface
  compared to POSIX. The `os.path.islink()` pre-check is still
  valuable but less critical.

## Implementation order

1. **Platform detection helpers** — add `IS_WINDOWS`, `IS_POSIX`
   constants and a `platform_name()` function.
2. **Process group abstraction** — create a `ProcessGroup` class or
   set of functions that wraps the platform-conditional signaling.
3. **Credential open abstraction** — conditional `O_NOFOLLOW` and
   ownership/permission checks.
4. **Gateway status parser** — add Linux and Windows markers.
5. **PATH candidates** — platform-conditional lists.
6. **CLI gate** — expand `SUPPORTED_PLATFORMS`.
7. **Tests** — platform-conditional tests, new parser tests, new
   environment tests.
8. **CI** — add `ubuntu-latest` and `windows-latest` to the matrix.
9. **Documentation** — update all platform claims.
10. **Tag v0.2.0** — only after CI passes on all three platforms.

## What we cannot verify without real devices

- **Linux gateway status output:** we're inferring from Hermes docs
  that systemd markers exist. We need a real Linux Hermes install to
  capture the exact `hermes -p <profile> gateway status` output.
- **Windows gateway status output:** same — we need a real Windows
  Hermes install to capture exact output.
- **Windows process group behavior:** `CTRL_BREAK_EVENT` handling
  depends on `buzz-acp`'s signal handlers. We need a real Windows
  `buzz-acp` to verify graceful shutdown.
- **Windows credential file ACLs:** we need a real Windows filesystem
  to verify the `islink` check and document the ACL gap.

## Recommendation

**Phase 1 (v0.2.0):** Linux support. Linux is POSIX-compatible with
macOS, so the changes are minimal — gateway status markers and PATH
candidates. CI can run on `ubuntu-latest` with no additional
dependencies. This is a low-risk, high-value expansion.

**Phase 2 (v0.3.0):** Windows support. Windows requires the most
abstraction work (process groups, signals, credential checks, PATH).
CI on `windows-latest` will catch regressions, but real-device
verification of gateway status output and process group behavior is
essential before claiming PASS.

**Phase 3 (future):** Optional `win32security`-based ACL check for
Windows credential files, if the dependency is justified.

## Version targets

- **v0.2.0:** macOS + Linux
- **v0.3.0:** macOS + Linux + Windows
- Each release follows the same validation gates: tests, validators,
  Skills Guard, secret scan, CI, inspect, install, behavioral probe.