"""Tests for scripts/configure_mcp.py (adds/removes the hosted server in agent configs)."""

import importlib.util
import json
import subprocess
import sys
from pathlib import Path

import pytest

_PATH = Path(__file__).resolve().parent.parent / "scripts" / "configure_mcp.py"
_spec = importlib.util.spec_from_file_location("configure_mcp", _PATH)
assert _spec and _spec.loader
configure_mcp = importlib.util.module_from_spec(_spec)
sys.modules["configure_mcp"] = configure_mcp
_spec.loader.exec_module(configure_mcp)

URL = "https://mcp.example.com/mcp"
TOKEN = "KEYID:secret"


@pytest.fixture
def home(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> Path:
    monkeypatch.setattr(Path, "home", lambda: tmp_path)
    monkeypatch.delenv("COPILOT_HOME", raising=False)
    return tmp_path


@pytest.mark.parametrize(
    ("client", "rel", "top", "expected"),
    [
        ("cursor", ".cursor/mcp.json", "mcpServers", {"type": "http", "url": URL}),
        (
            "windsurf",
            ".codeium/windsurf/mcp_config.json",
            "mcpServers",
            {"serverUrl": URL},
        ),
        ("gemini", ".gemini/settings.json", "mcpServers", {"httpUrl": URL}),
        (
            "copilot",
            ".copilot/mcp-config.json",
            "mcpServers",
            {"type": "http", "url": URL, "tools": ["*"]},
        ),
        ("vscode", "proj/.vscode/mcp.json", "servers", {"type": "http", "url": URL}),
    ],
)
def test_oauth_writes_url_without_auth_header(
    home: Path, client: str, rel: str, top: str, expected: dict
) -> None:
    """No key -> no Authorization header, so the agent offers OAuth sign-in
    (an empty header would turn OAuth off)."""
    (home / "proj").mkdir()
    path = configure_mcp.configure(client, URL, None, cwd=home / "proj")
    assert path == home / rel
    assert json.loads(path.read_text())[top]["appknox"] == expected


@pytest.mark.parametrize("client", ["cursor", "windsurf", "gemini", "copilot"])
def test_service_account_saves_bearer_header(home: Path, client: str) -> None:
    path = configure_mcp.configure(client, URL, TOKEN)
    entry = json.loads(path.read_text())["mcpServers"]["appknox"]
    assert entry["headers"] == {"Authorization": f"Bearer {TOKEN}"}


def test_replaces_an_old_entry_and_keeps_other_servers(home: Path) -> None:
    path = home / ".cursor" / "mcp.json"
    path.parent.mkdir()
    path.write_text(
        json.dumps(
            {
                "mcpServers": {
                    "appknox": {"command": "uv", "args": ["run", "appknox-mcp"]},
                    "other": {"command": "x"},
                }
            }
        )
    )
    configure_mcp.configure("cursor", URL, None)
    servers = json.loads(path.read_text())["mcpServers"]
    assert servers["appknox"] == {"type": "http", "url": URL}
    assert servers["other"] == {"command": "x"}


def test_rejects_invalid_json(home: Path) -> None:
    path = home / ".cursor" / "mcp.json"
    path.parent.mkdir()
    path.write_text("{not json")
    with pytest.raises(SystemExit, match="not valid JSON"):
        configure_mcp.configure("cursor", URL, None)


def test_codex_toml(home: Path) -> None:
    path = home / ".codex" / "config.toml"
    path.parent.mkdir()
    # An older local-server block, with its .env sub-table, is replaced.
    path.write_text(
        'model = "o3"\n\n[mcp_servers.appknox]\ncommand = "old"\n\n'
        '[mcp_servers.appknox.env]\nAPPKNOX_ACCESS_TOKEN = "x"\n'
    )
    configure_mcp.configure("codex", URL, TOKEN)
    text = path.read_text()
    assert text.startswith('model = "o3"\n')
    assert 'command = "old"' not in text and "appknox.env" not in text
    assert f'url = "{URL}"' in text
    assert f'http_headers = {{ Authorization = "Bearer {TOKEN}" }}' in text
    configure_mcp.configure("codex", URL, None)
    assert "http_headers" not in path.read_text()
    assert path.read_text().count("[mcp_servers.appknox]") == 1


def test_claude_uses_user_scope_http_with_optional_header(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[list[str]] = []

    def fake_run(args: list[str], **_: object) -> subprocess.CompletedProcess:
        calls.append(args)
        return subprocess.CompletedProcess(args, 0, "", "")

    monkeypatch.setattr(configure_mcp.subprocess, "run", fake_run)
    configure_mcp.configure("claude", URL, None)
    configure_mcp.configure("claude", URL, TOKEN)
    adds = [c for c in calls if c[:3] == ["claude", "mcp", "add"]]
    assert adds[0] == [
        "claude", "mcp", "add", "--scope", "user", "--transport", "http",
        "--", "appknox", URL,
    ]  # fmt: skip
    assert adds[1][-5:] == [
        "--header", f"Authorization: Bearer {TOKEN}", "--", "appknox", URL,
    ]  # fmt: skip


def test_claude_add_failure_exits(monkeypatch: pytest.MonkeyPatch) -> None:
    def fake_run(args: list[str], **_: object) -> subprocess.CompletedProcess:
        code = 1 if args[:3] == ["claude", "mcp", "add"] else 0
        return subprocess.CompletedProcess(args, code, "", "boom")

    monkeypatch.setattr(configure_mcp.subprocess, "run", fake_run)
    with pytest.raises(SystemExit, match="boom"):
        configure_mcp.configure("claude", URL, None)


@pytest.mark.parametrize(
    "bad", ["no-colon", ":secret", "key:", "key:sec ret", 'key:se"cret', "k:s\nx"]
)
def test_rejects_malformed_service_account_key(home: Path, bad: str) -> None:
    with pytest.raises(SystemExit, match="Access Key ID"):
        configure_mcp.configure("cursor", URL, bad)
    assert not (home / ".cursor" / "mcp.json").exists()


def test_requires_https(home: Path) -> None:
    with pytest.raises(SystemExit, match="https://"):
        configure_mcp.configure("cursor", "http://mcp.example.com/mcp")


def test_claude_desktop_points_to_connectors(home: Path) -> None:
    with pytest.raises(SystemExit, match="Connectors"):
        configure_mcp.configure("claude-desktop", URL)


def test_unknown_client(home: Path) -> None:
    with pytest.raises(SystemExit, match="Unknown client"):
        configure_mcp.configure("emacs", URL)


def test_copilot_honors_copilot_home(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("COPILOT_HOME", str(home / "custom"))
    path = configure_mcp.configure("copilot", URL)
    assert path == home / "custom" / "mcp-config.json"


@pytest.mark.parametrize("client", ["cursor", "gemini", "vscode", "codex"])
def test_remove_deletes_only_appknox(home: Path, client: str) -> None:
    path = configure_mcp.configure(client, URL, TOKEN, cwd=home)
    if client == "codex":
        path.write_text('model = "o3"\n\n' + path.read_text())
    else:
        data = json.loads(path.read_text())
        next(iter(data.values()))["other"] = {"command": "x"}
        path.write_text(json.dumps(data))
    configure_mcp.remove(client, cwd=home)
    text = path.read_text()
    assert "appknox" not in text
    assert ("o3" if client == "codex" else "other") in text


def test_remove_missing_file_is_noop(home: Path) -> None:
    configure_mcp.remove("cursor")
    assert not (home / ".cursor" / "mcp.json").exists()


def test_remove_claude_desktop_cleans_old_local_entry(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(configure_mcp.sys, "platform", "linux")
    path = home / ".config" / "Claude" / "claude_desktop_config.json"
    path.parent.mkdir(parents=True)
    path.write_text(json.dumps({"mcpServers": {"appknox": {"command": "uv"}}}))
    assert configure_mcp.remove("claude-desktop") == path
    assert json.loads(path.read_text()) == {"mcpServers": {}}


def test_sign_in_hint() -> None:
    assert "APPKNOX_ACCESS_TOKEN" in configure_mcp.sign_in_hint("cursor", TOKEN)
    assert "Authenticate" in configure_mcp.sign_in_hint("claude", None)
    assert "codex mcp login" in configure_mcp.sign_in_hint("codex", None)


def test_main_reads_key_from_env_not_argv(
    home: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setenv("APPKNOX_ACCESS_TOKEN", TOKEN)
    configure_mcp.main(["--client", "cursor", "--remote", URL])
    entry = json.loads((home / ".cursor" / "mcp.json").read_text())["mcpServers"]
    assert entry["appknox"]["headers"]["Authorization"] == f"Bearer {TOKEN}"
