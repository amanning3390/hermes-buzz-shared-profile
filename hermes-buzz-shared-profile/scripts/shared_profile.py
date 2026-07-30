#!/usr/bin/env python3
"""Configure and verify one Hermes profile across Buzz ACP surfaces.

This script is intentionally macOS-only for its first supported release. It
uses only the Python standard library, never prints credentials, and refuses to
launch the standalone Buzz ACP bridge while the Hermes gateway is running.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import signal
import stat
import subprocess
import sys
import tempfile
import time
from collections.abc import Sequence
from pathlib import Path
from typing import Any
from urllib.parse import urlsplit

REQUIRED_CREDENTIAL_FIELDS = (
    "BUZZ_PRIVATE_KEY",
    "BUZZ_AUTH_TAG",
    "BUZZ_RELAY_URL",
)
PROFILE_PATTERN = re.compile(r"^[a-z0-9][a-z0-9_-]{0,63}$")
OWNER_PATTERN = re.compile(r"^[0-9a-fA-F]{64}$")
MAX_CREDENTIAL_BYTES = 64 * 1024


class SharedProfileError(RuntimeError):
    """A fail-closed validation or lifecycle error."""


def validate_profile(profile: str) -> str:
    """Return a safe Hermes profile name or raise."""
    canonical = profile.strip().lower()
    if not PROFILE_PATTERN.fullmatch(canonical):
        raise SharedProfileError(
            "profile must match [a-z0-9][a-z0-9_-]{0,63} after normalization"
        )
    return canonical


def resolve_executable(value: str, label: str) -> str:
    """Resolve an explicit path or PATH command without shell interpretation."""
    if os.sep in value or (os.altsep and os.altsep in value):
        candidate = Path(value).expanduser().resolve()
        resolved = (
            str(candidate)
            if candidate.is_file() and os.access(candidate, os.X_OK)
            else None
        )
    else:
        resolved = shutil.which(value)
    if not resolved:
        raise SharedProfileError(
            f"{label} is unavailable or not executable: {display_path(value)}"
        )
    return resolved


def display_path(value: str) -> str:
    """Shorten a path under the current home for shareable diagnostics."""
    path = Path(value)
    try:
        relative = path.relative_to(Path.home())
    except ValueError:
        return str(path)
    return str(Path("~") / relative)


def redact_text(value: str) -> str:
    """Redact the current home prefix from free-form diagnostics."""
    return value.replace(str(Path.home()), "~")


def load_credentials(path: Path) -> tuple[dict[str, str], str]:
    """Securely read credential structure and derive the claimed owner key."""
    candidate = path.expanduser()
    flags = os.O_RDONLY | os.O_CLOEXEC | os.O_NOFOLLOW
    try:
        descriptor = os.open(candidate, flags)
    except OSError as exc:
        raise SharedProfileError(
            "credential file cannot be opened securely (symlinks are refused)"
        ) from exc
    try:
        details = os.fstat(descriptor)
        if not stat.S_ISREG(details.st_mode):
            raise SharedProfileError("credential path must be a regular file")
        if details.st_uid != os.getuid():
            raise SharedProfileError(
                "credential file must be owned by the current user"
            )
        if stat.S_IMODE(details.st_mode) & 0o077:
            raise SharedProfileError(
                "credential file must not be accessible by group/others (use mode 600)"
            )
        if details.st_size > MAX_CREDENTIAL_BYTES:
            raise SharedProfileError("credential file exceeds the 64 KiB safety limit")
        with os.fdopen(descriptor, "r", encoding="utf-8") as stream:
            descriptor = -1
            text = stream.read(MAX_CREDENTIAL_BYTES + 1)
    except SharedProfileError:
        raise
    except UnicodeError as exc:
        raise SharedProfileError("credential file must contain valid UTF-8") from exc
    except OSError as exc:
        raise SharedProfileError("credential file cannot be read securely") from exc
    finally:
        if descriptor >= 0:
            os.close(descriptor)
    if len(text.encode("utf-8")) > MAX_CREDENTIAL_BYTES:
        raise SharedProfileError("credential file exceeds the 64 KiB safety limit")
    try:
        raw = json.loads(text)
    except json.JSONDecodeError as exc:
        raise SharedProfileError("credential file is not valid UTF-8 JSON") from exc
    if not isinstance(raw, dict):
        raise SharedProfileError("credential JSON must be an object")

    values: dict[str, str] = {}
    for field in REQUIRED_CREDENTIAL_FIELDS:
        value = raw.get(field)
        if not isinstance(value, str) or not value:
            raise SharedProfileError(
                f"credential JSON requires a non-empty string: {field}"
            )
        if "\x00" in value:
            raise SharedProfileError(
                f"credential JSON field contains a NUL byte: {field}"
            )
        values[field] = value

    try:
        auth_tag = json.loads(values["BUZZ_AUTH_TAG"])
    except json.JSONDecodeError as exc:
        raise SharedProfileError("BUZZ_AUTH_TAG must contain valid JSON") from exc
    if (
        not isinstance(auth_tag, list)
        or len(auth_tag) < 2
        or auth_tag[0] != "nip-oa"
        or not isinstance(auth_tag[1], str)
        or not OWNER_PATTERN.fullmatch(auth_tag[1])
    ):
        raise SharedProfileError(
            "BUZZ_AUTH_TAG owner must be a 64-character hexadecimal public key"
        )
    relay = urlsplit(values["BUZZ_RELAY_URL"])
    if relay.scheme != "wss" or not relay.netloc or relay.username or relay.password:
        raise SharedProfileError(
            "BUZZ_RELAY_URL must be a wss:// URL without embedded credentials"
        )
    return values, auth_tag[1].lower()


def build_harness(profile: str, hermes_command: str = "hermes") -> dict[str, Any]:
    """Build the deterministic Buzz Desktop custom-harness document."""
    profile = validate_profile(profile)
    if not hermes_command or "\x00" in hermes_command:
        raise SharedProfileError("Hermes command must be a non-empty string")
    return {
        "id": f"hermes-{profile}",
        "label": f"Hermes ({profile})",
        "command": hermes_command,
        "args": ["-p", profile, "acp"],
        "env": {"HERMES_ACP_SKIP_CONFIGURED_MCP": "1"},
    }


def write_json_atomic(path: Path, payload: object, mode: int = 0o644) -> None:
    """Create JSON atomically and refuse every existing destination."""
    destination = path.expanduser()
    destination.parent.mkdir(parents=True, exist_ok=True)
    descriptor, temporary_name = tempfile.mkstemp(
        dir=destination.parent,
        prefix=f".{destination.name}.tmp-",
    )
    temporary = Path(temporary_name)
    try:
        with os.fdopen(descriptor, "w", encoding="utf-8") as stream:
            descriptor = -1
            stream.write(json.dumps(payload, indent=2) + "\n")
            stream.flush()
            os.fchmod(stream.fileno(), mode)
            os.fsync(stream.fileno())
        try:
            os.link(temporary, destination, follow_symlinks=False)
        except FileExistsError as exc:
            raise SharedProfileError(
                f"destination already exists: {display_path(str(destination))}"
            ) from exc
    finally:
        if descriptor >= 0:
            os.close(descriptor)
        try:
            temporary.unlink()
        except FileNotFoundError:
            pass


def parse_gateway_running(output: str) -> bool:
    """Parse known Hermes gateway status forms conservatively."""
    normalized = output.lower()
    positive_markers = (
        "gateway is supervised by launchd (pid ",
        "detached fallback process is running (pid ",
        "detached gateway process is running (pid ",
    )
    if any(marker in normalized for marker in positive_markers):
        return True

    matches = re.findall(
        r"^\s*Running\s*:\s*(yes|no|true|false)\s*$",
        output,
        flags=re.IGNORECASE | re.MULTILINE,
    )
    states = {item.lower() in {"yes", "true"} for item in matches}
    if len(states) == 1:
        return states.pop()

    negative_markers = (
        "no fallback process is running",
        "gateway service is not loaded",
    )
    if any(marker in normalized for marker in negative_markers):
        return False
    raise SharedProfileError(
        "could not determine whether the Hermes gateway is running"
    )


def run_checked(
    command: Sequence[str], *, timeout: int = 30
) -> subprocess.CompletedProcess[str]:
    """Run a command without a shell and return captured output."""
    try:
        result = subprocess.run(
            list(command),
            text=True,
            capture_output=True,
            timeout=timeout,
            check=False,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        raise SharedProfileError(
            f"command failed to execute: {display_path(command[0])}"
        ) from exc
    if result.returncode != 0:
        detail = (result.stderr or result.stdout).strip().splitlines()
        suffix = f": {redact_text(detail[-1])}" if detail else ""
        raise SharedProfileError(f"command returned {result.returncode}{suffix}")
    return result


def gateway_is_running(hermes_bin: str, profile: str) -> bool:
    """Check the selected profile and the default multiplexer conservatively."""
    profiles = [profile] if profile == "default" else [profile, "default"]
    for candidate in profiles:
        result = run_checked([hermes_bin, "-p", candidate, "gateway", "status"])
        if parse_gateway_running(result.stdout + "\n" + result.stderr):
            return True
    return False


def doctor(hermes_bin: str, profile: str, harness_path: Path | None) -> dict[str, Any]:
    """Run read-only profile and ACP checks and return redacted JSON."""
    profile = validate_profile(profile)
    hermes = resolve_executable(hermes_bin, "Hermes executable")
    config = run_checked([hermes, "-p", profile, "config", "path"])
    acp = run_checked([hermes, "-p", profile, "acp", "--check"])
    result: dict[str, Any] = {
        "ok": True,
        "profile": profile,
        "hermes_bin": display_path(hermes),
        "config_path_reported": bool(config.stdout.strip()),
        "acp_check": "OK" if "OK" in acp.stdout.upper() else "completed",
    }
    if harness_path is not None:
        try:
            harness = json.loads(harness_path.expanduser().read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError) as exc:
            raise SharedProfileError(
                "harness file is unavailable or invalid JSON"
            ) from exc
        result["harness_matches"] = harness == build_harness(profile, hermes_bin)
        if not result["harness_matches"]:
            raise SharedProfileError(
                "harness does not match the selected profile contract"
            )
    return result


def _process_group_exists(group_id: int) -> bool:
    try:
        os.killpg(group_id, 0)
    except ProcessLookupError:
        return False
    except PermissionError as exc:
        raise SharedProfileError("cannot inspect the bridge process group") from exc
    return True


def _signal_process_group(group_id: int, signum: int) -> None:
    try:
        os.killpg(group_id, signum)
    except ProcessLookupError:
        return
    except PermissionError as exc:
        raise SharedProfileError("cannot signal the bridge process group") from exc


def _terminate_process_group(
    process: subprocess.Popen[bytes], grace_seconds: float = 10
) -> None:
    """Terminate the sidecar and every descendant in its dedicated session."""
    group_id = process.pid
    _signal_process_group(group_id, signal.SIGTERM)
    if process.poll() is None:
        process.terminate()

    deadline = time.monotonic() + grace_seconds
    while _process_group_exists(group_id) and time.monotonic() < deadline:
        process.poll()
        time.sleep(0.05)

    forced_kill = _process_group_exists(group_id)
    if forced_kill:
        _signal_process_group(group_id, signal.SIGKILL)
    if process.poll() is None:
        process.kill()
    try:
        process.wait(timeout=5)
    except subprocess.TimeoutExpired as exc:
        raise SharedProfileError("bridge process did not exit after SIGKILL") from exc

    if forced_kill:
        kill_deadline = time.monotonic() + 5
        while _process_group_exists(group_id) and time.monotonic() < kill_deadline:
            time.sleep(0.05)
        if _process_group_exists(group_id):
            raise SharedProfileError("bridge process group remained after SIGKILL")


def build_bridge_environment(
    *,
    credentials: dict[str, str],
    owner: str,
    hermes_bin: str,
    profile: str,
) -> dict[str, str]:
    """Build a minimal child environment without inheriting provider secrets."""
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
    safe_path = os.pathsep.join(dict.fromkeys(path_candidates))
    environment = {
        "HOME": str(Path.home()),
        "PATH": safe_path,
        "TMPDIR": tempfile.gettempdir(),
        "LANG": "C.UTF-8",
    }
    environment.update(credentials)
    environment.update(
        {
            "BUZZ_ACP_AGENT_COMMAND": hermes_bin,
            "BUZZ_ACP_AGENT_ARGS": f"-p,{profile},acp",
            "HERMES_ACP_SKIP_CONFIGURED_MCP": "1",
            "BUZZ_ACP_RESPOND_TO": "owner-only",
            "BUZZ_ACP_AGENT_OWNER": owner,
        }
    )
    return environment


def launch_bridge(
    *,
    profile: str,
    credential_file: Path,
    hermes_bin: str,
    buzz_acp_bin: str,
    dry_run: bool,
    extra_args: Sequence[str],
) -> int | dict[str, Any]:
    """Launch buzz-acp as a supervised process group after fail-closed checks."""
    profile = validate_profile(profile)
    hermes = resolve_executable(hermes_bin, "Hermes executable")
    buzz_acp = resolve_executable(buzz_acp_bin, "buzz-acp executable")
    credentials, owner = load_credentials(credential_file)

    redacted = {
        "ok": True,
        "dry_run": dry_run,
        "profile": profile,
        "hermes_bin": display_path(hermes),
        "buzz_acp_bin": display_path(buzz_acp),
        "credential_fields": sorted(credentials),
        "credential_structure_checked": bool(owner),
        "gateway_check": "skipped during dry-run" if dry_run else "required",
    }
    if dry_run:
        return redacted

    if gateway_is_running(hermes, profile):
        raise SharedProfileError(
            "Hermes gateway is running; stop it before launching standalone buzz-acp"
        )

    environment = build_bridge_environment(
        credentials=credentials,
        owner=owner,
        hermes_bin=hermes,
        profile=profile,
    )
    previous_handlers: dict[int, Any] = {}
    stop_request: dict[str, int | None] = {"signal": None}
    process: subprocess.Popen[bytes] | None = None

    def handle_signal(signum: int, _frame: Any) -> None:
        if stop_request["signal"] is None:
            stop_request["signal"] = signum

    for signum in (signal.SIGINT, signal.SIGTERM):
        previous_handlers[signum] = signal.signal(signum, handle_signal)
    try:
        try:
            process = subprocess.Popen(
                [buzz_acp, *extra_args],
                env=environment,
                start_new_session=True,
            )
        except OSError as exc:
            raise SharedProfileError("buzz-acp failed to start") from exc
        shutdown_deadline: float | None = None
        while process.poll() is None:
            if stop_request["signal"] is not None and shutdown_deadline is None:
                _signal_process_group(process.pid, signal.SIGTERM)
                shutdown_deadline = time.monotonic() + 10
            if shutdown_deadline is not None and time.monotonic() >= shutdown_deadline:
                _signal_process_group(process.pid, signal.SIGKILL)
                shutdown_deadline = None
            time.sleep(0.05)
        received = stop_request["signal"]
        return (
            128 + received
            if isinstance(received, int)
            else int(process.returncode or 0)
        )
    finally:
        if process is not None:
            _terminate_process_group(process)
        for signum, handler in previous_handlers.items():
            signal.signal(signum, handler)


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    subparsers = parser.add_subparsers(dest="command", required=True)

    harness = subparsers.add_parser(
        "render-harness", help="render a Buzz custom harness"
    )
    harness.add_argument("--profile", required=True)
    harness.add_argument("--hermes-command", default="hermes")
    harness.add_argument("--output", type=Path)

    check = subparsers.add_parser("doctor", help="run read-only profile checks")
    check.add_argument("--profile", required=True)
    check.add_argument("--hermes-bin", default="hermes")
    check.add_argument("--harness", type=Path)

    bridge = subparsers.add_parser(
        "launch-bridge", help="supervise standalone buzz-acp"
    )
    bridge.add_argument("--profile", required=True)
    bridge.add_argument("--credential-file", required=True, type=Path)
    bridge.add_argument("--hermes-bin", default="hermes")
    bridge.add_argument("--buzz-acp-bin", default="buzz-acp")
    bridge.add_argument("--dry-run", action="store_true")
    bridge.add_argument("buzz_acp_args", nargs=argparse.REMAINDER)
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    if sys.platform != "darwin":
        print("error: this release supports macOS only", file=sys.stderr)
        return 2
    try:
        if args.command == "render-harness":
            payload = build_harness(args.profile, args.hermes_command)
            if args.output:
                write_json_atomic(args.output, payload)
                print(
                    json.dumps(
                        {
                            "ok": True,
                            "output": display_path(str(args.output.expanduser())),
                        }
                    )
                )
            else:
                print(json.dumps(payload, indent=2))
            return 0
        if args.command == "doctor":
            print(
                json.dumps(
                    doctor(args.hermes_bin, args.profile, args.harness), indent=2
                )
            )
            return 0
        if args.command == "launch-bridge":
            result = launch_bridge(
                profile=args.profile,
                credential_file=args.credential_file,
                hermes_bin=args.hermes_bin,
                buzz_acp_bin=args.buzz_acp_bin,
                dry_run=args.dry_run,
                extra_args=args.buzz_acp_args,
            )
            if isinstance(result, dict):
                print(json.dumps(result, indent=2))
                return 0
            return result
        parser.error("unknown command")
    except SharedProfileError as exc:
        print(f"error: {exc}", file=sys.stderr)
        return 2
    return 2


if __name__ == "__main__":
    raise SystemExit(main())
