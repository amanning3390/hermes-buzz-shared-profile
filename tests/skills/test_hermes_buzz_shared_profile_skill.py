"""Tests for the hermes-buzz-shared-profile skill package."""

from __future__ import annotations

import importlib.util
import json
import os
import re
import stat
import subprocess
import sys
import time
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
SKILL_DIR = ROOT / "hermes-buzz-shared-profile"
SKILL = SKILL_DIR / "SKILL.md"
SCRIPT = SKILL_DIR / "scripts" / "shared_profile.py"


def load_module():
    spec = importlib.util.spec_from_file_location("shared_profile", SCRIPT)
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    sys.modules[spec.name] = module
    spec.loader.exec_module(module)
    return module


def write_credentials(path: Path, *, auth_tag: object | None = None) -> None:
    if auth_tag is None:
        auth_tag = json.dumps(["nip-oa", "a" * 64])
    path.write_text(
        json.dumps(
            {
                "BUZZ_PRIVATE_KEY": "example-private-key-not-valid",
                "BUZZ_AUTH_TAG": auth_tag,
                "BUZZ_RELAY_URL": "wss://example.invalid",
            }
        ),
        encoding="utf-8",
    )
    path.chmod(stat.S_IRUSR | stat.S_IWUSR)


def test_frontmatter_meets_hardline_contributor_rules() -> None:
    content = SKILL.read_text(encoding="utf-8")
    match = re.match(r"^---\n(.*?)\n---\n(.+)$", content, re.DOTALL)
    assert match, "SKILL.md must start with valid frontmatter"
    fields = {}
    for line in match.group(1).splitlines():
        if line and not line.startswith(" ") and ":" in line:
            key, value = line.split(":", 1)
            fields[key] = value.strip().strip('"')
    assert fields["name"] == "hermes-buzz-shared-profile"
    assert len(fields["description"]) <= 60
    assert fields["description"].endswith(".")
    assert fields["author"].startswith("mr-r0b0t.eth (amanning3390)")
    assert fields["platforms"] == "[macos]"


def test_skill_uses_modern_section_order() -> None:
    content = SKILL.read_text(encoding="utf-8")
    headings = [
        "## When to Use",
        "## Prerequisites",
        "## How to Run",
        "## Quick Reference",
        "## Procedure",
        "## Pitfalls",
        "## Verification",
    ]
    offsets = [content.index(heading) for heading in headings]
    assert offsets == sorted(offsets)


def test_all_support_files_are_referenced_for_hub_install() -> None:
    content = SKILL.read_text(encoding="utf-8")
    support_files = {
        path.relative_to(SKILL_DIR).as_posix()
        for folder in ("scripts", "references", "templates")
        for path in (SKILL_DIR / folder).rglob("*")
        if path.is_file() and "__pycache__" not in path.parts
    }
    for relative in support_files:
        assert f"]({relative})" in content, (
            f"Hub install would omit support file without a direct Markdown link: {relative}"
        )


def test_package_contains_no_operator_paths_or_secret_material() -> None:
    forbidden = [
        str(Path.home()),
        "nsec" + "1",
        "BEGIN " + "PRIVATE KEY",
    ]
    operator_paths = [
        re.compile(r"/Users/[A-Za-z0-9._-]+/"),
        re.compile(r"/home/[A-Za-z0-9._-]+/"),
        re.compile(r"[A-Za-z]:\\\\Users\\\\[^\\\\]+\\\\"),
    ]
    forbidden_names = {"auth.json", "state.db", "SOUL.md"}
    forbidden_suffixes = {".db", ".sqlite", ".sqlite3", ".log", ".pem", ".key"}
    ignored_parts = {".git", ".pytest_cache", ".ruff_cache", ".venv", "__pycache__"}
    for path in ROOT.rglob("*"):
        if not path.is_file() or ignored_parts.intersection(path.parts):
            continue
        assert path.name not in forbidden_names, (
            f"forbidden state file in package: {path}"
        )
        assert path.suffix.lower() not in forbidden_suffixes, (
            f"forbidden file type: {path}"
        )
        if path.suffix not in {".md", ".py", ".json", ".yaml", ".yml", ""}:
            continue
        text = path.read_text(encoding="utf-8", errors="ignore")
        for token in forbidden:
            assert token not in text, f"operator material {token!r} in {path}"
        for pattern in operator_paths:
            assert not pattern.search(text), (
                f"operator path in {path}: {pattern.pattern}"
            )


def test_profile_validation_rejects_comma_and_shell_syntax() -> None:
    module = load_module()
    assert module.validate_profile("shared-agent") == "shared-agent"
    assert module.validate_profile("Shared-Agent") == "shared-agent"
    assert module.validate_profile(" Shared-Agent ") == "shared-agent"
    for value in ["", "bad.profile", "bad,profile", "$(id)", "../profile"]:
        with pytest.raises(module.SharedProfileError):
            module.validate_profile(value)


def test_cli_fails_closed_outside_macos(
    monkeypatch: pytest.MonkeyPatch, capsys: pytest.CaptureFixture[str]
) -> None:
    module = load_module()
    monkeypatch.setattr(module.sys, "platform", "linux")
    assert module.main(["render-harness", "--profile", "default"]) == 2
    assert "macOS" in capsys.readouterr().err


def test_harness_pins_profile_and_acp_environment() -> None:
    module = load_module()
    harness = module.build_harness("shared-agent", "hermes")
    assert harness == {
        "id": "hermes-shared-agent",
        "label": "Hermes (shared-agent)",
        "command": "hermes",
        "args": ["-p", "shared-agent", "acp"],
        "env": {"HERMES_ACP_SKIP_CONFIGURED_MCP": "1"},
    }


def test_harness_matches_current_buzz_schema() -> None:
    module = load_module()
    harness = module.build_harness("Shared_Agent", "/Applications/Hermes Agent/hermes")
    assert re.fullmatch(r"[a-z0-9_][a-z0-9_-]*", harness["id"])
    assert harness["label"].strip()
    assert harness["command"].strip()
    assert all("," not in argument for argument in harness["args"])


def test_credentials_require_mode_600_and_valid_owner(tmp_path: Path) -> None:
    module = load_module()
    credential_file = tmp_path / "credentials.json"
    write_credentials(credential_file)
    values, owner = module.load_credentials(credential_file)
    assert set(values) == {"BUZZ_PRIVATE_KEY", "BUZZ_AUTH_TAG", "BUZZ_RELAY_URL"}
    assert owner == "a" * 64

    credential_file.chmod(0o644)
    with pytest.raises(module.SharedProfileError, match="group/other"):
        module.load_credentials(credential_file)


def test_credentials_fail_closed_on_malformed_outer_and_inner_json(
    tmp_path: Path,
) -> None:
    module = load_module()
    credential_file = tmp_path / "credentials.json"
    credential_file.write_text("[]", encoding="utf-8")
    credential_file.chmod(0o600)
    with pytest.raises(module.SharedProfileError, match="object"):
        module.load_credentials(credential_file)

    credential_file.write_text("{}", encoding="utf-8")
    credential_file.chmod(0o600)
    with pytest.raises(module.SharedProfileError, match="requires a non-empty string"):
        module.load_credentials(credential_file)

    write_credentials(credential_file, auth_tag="[]")
    with pytest.raises(module.SharedProfileError, match="owner"):
        module.load_credentials(credential_file)

    write_credentials(credential_file)
    payload = json.loads(credential_file.read_text())
    payload["BUZZ_RELAY_URL"] = "https://relay.example.invalid"
    credential_file.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(module.SharedProfileError, match="wss"):
        module.load_credentials(credential_file)

    write_credentials(credential_file)
    payload = json.loads(credential_file.read_text())
    payload["BUZZ_PRIVATE_KEY"] = "bad\u0000key"
    credential_file.write_text(json.dumps(payload), encoding="utf-8")
    with pytest.raises(module.SharedProfileError, match="NUL"):
        module.load_credentials(credential_file)

    credential_file.write_bytes(b"\xff")
    credential_file.chmod(0o600)
    with pytest.raises(module.SharedProfileError, match="UTF-8"):
        module.load_credentials(credential_file)


def test_credentials_refuse_symlinks_and_pin_the_open_file(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = load_module()
    credential_file = tmp_path / "credentials.json"
    write_credentials(credential_file)
    link = tmp_path / "credentials-link.json"
    link.symlink_to(credential_file)
    with pytest.raises(module.SharedProfileError, match="symlink|open"):
        module.load_credentials(link)

    replacement = tmp_path / "replacement.json"
    write_credentials(replacement, auth_tag=json.dumps(["nip-oa", "b" * 64]))
    original_fstat = module.os.fstat
    swapped = False

    def swap_after_open(fd: int):
        nonlocal swapped
        details = original_fstat(fd)
        if not swapped:
            replacement.replace(credential_file)
            swapped = True
        return details

    monkeypatch.setattr(module.os, "fstat", swap_after_open)
    _, owner = module.load_credentials(credential_file)
    assert swapped is True
    assert owner == "a" * 64


def test_atomic_writer_refuses_existing_destination(tmp_path: Path) -> None:
    module = load_module()
    destination = tmp_path / "harness.json"
    destination.write_text("preserve me", encoding="utf-8")
    with pytest.raises(module.SharedProfileError, match="already exists"):
        module.write_json_atomic(destination, {"id": "replacement"})
    assert destination.read_text(encoding="utf-8") == "preserve me"


def test_gateway_status_parser_is_fail_closed() -> None:
    module = load_module()
    assert module.parse_gateway_running("Running: yes") is True
    assert module.parse_gateway_running("Running: no") is False
    assert (
        module.parse_gateway_running("✓ Gateway is supervised by launchd (PID 12345)")
        is True
    )
    assert module.parse_gateway_running("✗ Gateway service is not loaded") is False
    with pytest.raises(module.SharedProfileError, match="determine"):
        module.parse_gateway_running("service state unavailable")


def test_command_errors_redact_home_paths(monkeypatch: pytest.MonkeyPatch) -> None:
    module = load_module()

    def fake_run(*args: object, **kwargs: object):
        del args, kwargs
        return subprocess.CompletedProcess(
            ["hermes"],
            1,
            stdout="",
            stderr=f"failed under {Path.home()}/private/profile",
        )

    monkeypatch.setattr(module.subprocess, "run", fake_run)
    with pytest.raises(module.SharedProfileError) as captured:
        module.run_checked([str(Path.home() / "bin" / "hermes")])
    assert str(Path.home()) not in str(captured.value)
    assert "~/private/profile" in str(captured.value)


def test_named_profile_checks_default_gateway_multiplexer(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = load_module()
    calls: list[str] = []

    def fake_run(command: list[str], *, timeout: int = 30):
        del timeout
        candidate = command[2]
        calls.append(candidate)
        output = "Running: yes" if candidate == "default" else "Running: no"
        return subprocess.CompletedProcess(command, 0, stdout=output, stderr="")

    monkeypatch.setattr(module, "run_checked", fake_run)
    assert module.gateway_is_running("hermes", "shared-agent") is True
    assert calls == ["shared-agent", "default"]


def test_doctor_binds_harness_to_requested_hermes_command(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    module = load_module()
    harness = tmp_path / "harness.json"
    harness.write_text(
        json.dumps(module.build_harness("shared-agent", "unexpected-hermes")),
        encoding="utf-8",
    )

    def fake_run(command: list[str], *, timeout: int = 30):
        del timeout
        output = "OK" if "acp" in command else "/tmp/config.yaml"
        return subprocess.CompletedProcess(command, 0, stdout=output, stderr="")

    monkeypatch.setattr(module, "run_checked", fake_run)
    with pytest.raises(module.SharedProfileError, match="does not match"):
        module.doctor(sys.executable, "shared-agent", harness)


def test_bridge_environment_does_not_inherit_unrelated_secrets(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = load_module()
    monkeypatch.setenv("PATH", "/tmp/untrusted-bin:/usr/bin")
    monkeypatch.setenv("HOME", "/tmp/example-home")
    monkeypatch.setenv("OPENAI_API_KEY", "must-not-cross-boundary")
    environment = module.build_bridge_environment(
        credentials={
            "BUZZ_PRIVATE_KEY": "private",
            "BUZZ_AUTH_TAG": "tag",
            "BUZZ_RELAY_URL": "wss://example.invalid",
        },
        owner="a" * 64,
        hermes_bin="/opt/example-hermes/bin/hermes",
        profile="shared-agent",
    )
    assert "/tmp/untrusted-bin" not in environment["PATH"].split(os.pathsep)
    assert "/opt/example-hermes/bin" in environment["PATH"].split(os.pathsep)
    assert "/usr/bin" in environment["PATH"].split(os.pathsep)
    assert environment["HOME"] == "/tmp/example-home"
    assert "OPENAI_API_KEY" not in environment
    assert environment["BUZZ_ACP_AGENT_ARGS"] == "-p,shared-agent,acp"


def test_display_path_redacts_home_prefix() -> None:
    module = load_module()
    value = module.display_path(str(Path.home() / ".hermes" / "bin" / "hermes"))
    assert value == "~/.hermes/bin/hermes"
    assert str(Path.home()) not in value


def test_process_group_cleanup_fails_if_group_survives_sigkill(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    module = load_module()

    class FakeProcess:
        pid = 424242

        def poll(self):
            return 0

        def terminate(self):
            return None

        def kill(self):
            return None

        def wait(self, timeout: int):
            del timeout
            return 0

    ticks = iter((0.0, 10.0, 20.0, 30.0, 40.0))
    monkeypatch.setattr(module.time, "monotonic", lambda: next(ticks))
    monkeypatch.setattr(module.time, "sleep", lambda seconds: None)
    monkeypatch.setattr(module, "_process_group_exists", lambda group_id: True)
    monkeypatch.setattr(module, "_signal_process_group", lambda group_id, signum: None)

    with pytest.raises(module.SharedProfileError, match="process group remained"):
        module._terminate_process_group(FakeProcess(), grace_seconds=0)


def test_signal_handlers_are_installed_before_sidecar_spawn(
    monkeypatch: pytest.MonkeyPatch, tmp_path: Path
) -> None:
    module = load_module()
    registrations: list[int] = []

    class FakeProcess:
        pid = 424242
        returncode = 0

        def poll(self):
            return 0

    def fake_signal(signum: int, handler: object):
        del handler
        registrations.append(signum)
        return module.signal.SIG_DFL

    def fake_popen(*args: object, **kwargs: object):
        del args, kwargs
        assert registrations == [module.signal.SIGINT, module.signal.SIGTERM]
        return FakeProcess()

    monkeypatch.setattr(module.signal, "signal", fake_signal)
    monkeypatch.setattr(module.subprocess, "Popen", fake_popen)
    monkeypatch.setattr(
        module, "resolve_executable", lambda value, label: f"/tmp/{value}"
    )
    monkeypatch.setattr(
        module,
        "load_credentials",
        lambda path: (
            {
                "BUZZ_PRIVATE_KEY": "private",
                "BUZZ_AUTH_TAG": "tag",
                "BUZZ_RELAY_URL": "wss://example.invalid",
            },
            "a" * 64,
        ),
    )
    monkeypatch.setattr(module, "gateway_is_running", lambda hermes, profile: False)
    monkeypatch.setattr(module, "_terminate_process_group", lambda process: None)

    assert (
        module.launch_bridge(
            profile="shared-agent",
            credential_file=tmp_path / "unused.json",
            hermes_bin="hermes",
            buzz_acp_bin="buzz-acp",
            dry_run=False,
            extra_args=[],
        )
        == 0
    )


@pytest.mark.skipif(sys.platform != "darwin", reason="skill is macOS-gated")
def test_launcher_terminates_fake_sidecar_process_group(tmp_path: Path) -> None:
    credential_file = tmp_path / "credentials.json"
    write_credentials(credential_file)

    fake_hermes = tmp_path / "hermes"
    fake_hermes.write_text("#!/bin/sh\nprintf 'Running: no\\n'\n", encoding="utf-8")
    fake_hermes.chmod(0o700)

    state_file = tmp_path / "pids.txt"
    fake_sidecar = tmp_path / "buzz-acp"
    fake_sidecar.write_text(
        "#!/usr/bin/env python3\n"
        "import os, pathlib, subprocess, sys, time\n"
        "child = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(300)'])\n"
        "pathlib.Path(sys.argv[1]).write_text(f'{os.getpid()} {child.pid}')\n"
        "while True: time.sleep(1)\n",
        encoding="utf-8",
    )
    fake_sidecar.chmod(0o700)

    launcher = subprocess.Popen(
        [
            sys.executable,
            str(SCRIPT),
            "launch-bridge",
            "--profile",
            "shared-agent",
            "--credential-file",
            str(credential_file),
            "--hermes-bin",
            str(fake_hermes),
            "--buzz-acp-bin",
            str(fake_sidecar),
            str(state_file),
        ],
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )
    try:
        deadline = time.monotonic() + 8
        while not state_file.exists() and time.monotonic() < deadline:
            time.sleep(0.05)
        assert state_file.exists(), launcher.stderr.read().decode()
        sidecar_pid, child_pid = map(int, state_file.read_text().split())
        launcher.terminate()
        returncode = launcher.wait(timeout=12)
        stderr = launcher.stderr.read().decode()
        assert returncode == 143, stderr

        def process_exists(pid: int) -> bool:
            result = subprocess.run(
                ["/bin/ps", "-p", str(pid), "-o", "stat="],
                text=True,
                capture_output=True,
                check=False,
            )
            return bool(result.stdout.strip())

        deadline = time.monotonic() + 5
        while (
            process_exists(sidecar_pid) or process_exists(child_pid)
        ) and time.monotonic() < deadline:
            time.sleep(0.05)
        assert not process_exists(sidecar_pid)
        assert not process_exists(child_pid)
    finally:
        if launcher.poll() is None:
            launcher.kill()
            launcher.wait(timeout=5)


def test_dry_run_redacts_credentials(tmp_path: Path) -> None:
    credential_file = tmp_path / "credentials.json"
    write_credentials(credential_file)
    result = subprocess.run(
        [
            sys.executable,
            str(SCRIPT),
            "launch-bridge",
            "--profile",
            "shared-agent",
            "--credential-file",
            str(credential_file),
            "--hermes-bin",
            sys.executable,
            "--buzz-acp-bin",
            sys.executable,
            "--dry-run",
        ],
        text=True,
        capture_output=True,
        check=False,
    )
    assert result.returncode == 0, result.stderr
    payload = json.loads(result.stdout)
    assert payload["credential_fields"] == [
        "BUZZ_AUTH_TAG",
        "BUZZ_PRIVATE_KEY",
        "BUZZ_RELAY_URL",
    ]
    assert payload["credential_structure_checked"] is True
    assert "owner_validated" not in payload
    assert "example-private-key-not-valid" not in result.stdout
    assert "a" * 64 not in result.stdout
