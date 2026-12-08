"""Add (or remove) the hosted Appknox MCP server in an agent's MCP config.

Used by install.sh / install.ps1 and uninstall.sh / uninstall.ps1; also runs
on its own:

    python3 scripts/configure_mcp.py --client cursor [--remote URL]
    APPKNOX_ACCESS_TOKEN=<id>:<secret> python3 scripts/configure_mcp.py --client codex
    python3 scripts/configure_mcp.py --client cursor --remove

Sign-in is decided by the saved config alone: no Authorization header -> the
agent runs OAuth (Appknox login + consent in the browser) when the user signs
in; a service-account key saved as "Authorization: Bearer <id>:<secret>" ->
connected straight away. An empty header would turn OAuth off in most agents,
so the header is written only when a key is given. The key is read from the
environment, never from argv (visible in `ps` and shell history).

Existing config files are merged, never clobbered: only the ``appknox`` entry
is added, replaced or removed. Stdlib only, any Python 3.10+.
"""

from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from pathlib import Path

SERVER_KEY = "appknox"
TOKEN_ENV = "APPKNOX_ACCESS_TOKEN"
DEFAULT_REMOTE_URL = "https://mcp.appknox.com/mcp"
# Matches [mcp_servers.appknox] and any sub-table such as [mcp_servers.appknox.env]
# (left by older local-server setups), so remove/replace catch them all.
_CODEX_BLOCK_PREFIX = f"[mcp_servers.{SERVER_KEY}"

CLIENTS = ("claude", "codex", "copilot", "cursor", "gemini", "vscode", "windsurf")

# Agents whose config file can't hold a remote server.
_MANUAL = {
    "claude-desktop": (
        "Claude Desktop adds remote servers in the app, not in its config file:\n"
        "  Settings → Connectors → Add custom connector → the server URL\n"
        "  (signs in with your Appknox account; service-account keys aren't "
        "supported there)."
    ),
}


def _claude_desktop_path(home: Path) -> Path:
    if sys.platform == "darwin":
        return (
            home
            / "Library"
            / "Application Support"
            / "Claude"
            / "claude_desktop_config.json"
        )
    if sys.platform.startswith("win"):
        return (
            Path(os.environ.get("APPDATA", home))
            / "Claude"
            / "claude_desktop_config.json"
        )
    return home / ".config" / "Claude" / "claude_desktop_config.json"


def _copilot_home(home: Path) -> Path:
    """GitHub Copilot CLI's config dir, honoring $COPILOT_HOME."""
    override = os.environ.get("COPILOT_HOME")
    return Path(override) if override else home / ".copilot"


def _target(client: str, home: Path, cwd: Path) -> tuple[str, Path]:
    """(top-level key | "codex", config path) for a file-configured agent."""
    table = {
        "cursor": ("mcpServers", home / ".cursor" / "mcp.json"),
        "windsurf": ("mcpServers", home / ".codeium" / "windsurf" / "mcp_config.json"),
        "copilot": ("mcpServers", _copilot_home(home) / "mcp-config.json"),
        "gemini": ("mcpServers", home / ".gemini" / "settings.json"),
        "vscode": ("servers", cwd / ".vscode" / "mcp.json"),
        "codex": ("codex", home / ".codex" / "config.toml"),
    }
    if client not in table:
        raise SystemExit(f"✗ Unknown client '{client}'. Choose: {', '.join(CLIENTS)}")
    return table[client]


def check_service_account_key(token: str) -> str:
    """Return ``token`` stripped, or exit if it isn't ``<key_id>:<secret>``.

    It is written verbatim into config files (JSON/TOML strings and a
    header), so anything that could break out of those is refused.
    """
    token = token.strip()
    key_id, sep, secret = token.partition(":")
    if not (key_id and sep and secret) or any(
        c.isspace() or c in "\"'\\" for c in token
    ):
        raise SystemExit(
            "✗ The service-account key must look like <Access Key ID>:<Secret>."
        )
    return token


def json_entry(client: str, url: str, token: str | None) -> dict:
    """The server entry for a JSON-config agent (each spells it differently)."""
    url_key = {"windsurf": "serverUrl", "gemini": "httpUrl"}.get(client, "url")
    entry: dict = {url_key: url}
    if client in ("vscode", "copilot", "cursor"):
        entry = {"type": "http", **entry}
    if client == "copilot":
        # Without a tools allowlist Copilot CLI exposes none of the tools.
        entry["tools"] = ["*"]
    if token:
        entry["headers"] = {"Authorization": f"Bearer {token}"}
    return entry


def _write_json(path: Path, top_key: str, entry: dict) -> None:
    """Merge ``entry`` under ``top_key`` into the JSON file, keeping other servers."""
    data: dict = {}
    if path.exists():
        try:
            data = json.loads(path.read_text() or "{}")
        except json.JSONDecodeError as exc:
            raise SystemExit(
                f"✗ {path} is not valid JSON ({exc}); fix or remove it first."
            )
    data.setdefault(top_key, {})[SERVER_KEY] = entry
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, indent=2) + "\n")
    print(f"✓ Wrote {SERVER_KEY} server to {path}")


def _remove_json(path: Path, top_key: str) -> None:
    """Remove the ``appknox`` entry from a JSON config, leaving others intact."""
    if not path.exists():
        print(f"• {path} does not exist — nothing to remove.")
        return
    try:
        data = json.loads(path.read_text() or "{}")
    except json.JSONDecodeError as exc:
        raise SystemExit(
            f"✗ {path} is not valid JSON ({exc}); fix or remove it manually."
        )
    servers = data.get(top_key, {})
    if SERVER_KEY not in servers:
        print(f"• No '{SERVER_KEY}' server in {path} — nothing to remove.")
        return
    del servers[SERVER_KEY]
    path.write_text(json.dumps(data, indent=2) + "\n")
    print(f"✓ Removed {SERVER_KEY} server from {path}")


def _remove_codex_toml(path: Path) -> None:
    """Strip the ``[mcp_servers.appknox]`` table (and sub-tables) from Codex's TOML."""
    if not path.exists():
        print(f"• {path} does not exist — nothing to remove.")
        return
    kept, removed, skipping = [], False, False
    for line in path.read_text().splitlines():
        stripped = line.strip()
        if stripped.startswith("["):
            # A new table header ends any block we were skipping.
            skipping = stripped.startswith(_CODEX_BLOCK_PREFIX)
            removed = removed or skipping
        if not skipping:
            kept.append(line)
    if not removed:
        print(f"• No '{SERVER_KEY}' block in {path} — nothing to remove.")
        return
    text = "\n".join(kept).rstrip("\n")
    path.write_text(text + "\n" if text else "")
    print(f"✓ Removed {SERVER_KEY} server from {path}")


def codex_block(url: str, token: str | None) -> str:
    """The ``[mcp_servers.appknox]`` table; json.dumps gives valid TOML strings."""
    block = f"{_CODEX_BLOCK_PREFIX}]\nurl = {json.dumps(url)}\n"
    if token:
        block += (
            f"http_headers = {{ Authorization = {json.dumps(f'Bearer {token}')} }}\n"
        )
    return block


def _write_codex(path: Path, url: str, token: str | None) -> None:
    if path.exists() and _CODEX_BLOCK_PREFIX in path.read_text():
        _remove_codex_toml(path)
    existing = (path.read_text() if path.exists() else "").rstrip("\n")
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text((existing + "\n\n" if existing else "") + codex_block(url, token))
    print(f"✓ Wrote {SERVER_KEY} server to {path}")


def _claude_mcp_remove() -> None:
    """Best effort: a no-op if the entry doesn't exist."""
    subprocess.run(
        ["claude", "mcp", "remove", SERVER_KEY, "--scope", "user"],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL,
        check=False,
    )


def _claude_mcp_add(url: str, token: str | None) -> None:
    """``claude mcp add --scope user --transport http`` (all projects)."""
    args = ["claude", "mcp", "add", "--scope", "user", "--transport", "http"]
    if token:
        args += ["--header", f"Authorization: Bearer {token}"]
    args += ["--", SERVER_KEY, url]
    _claude_mcp_remove()
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        raise SystemExit(
            f"✗ claude mcp add failed: {result.stderr.strip() or result.stdout.strip()}"
        )
    print(f"✓ Registered {SERVER_KEY} with Claude Code (user scope, all your projects)")


def configure(
    client: str,
    url: str = DEFAULT_REMOTE_URL,
    token: str | None = None,
    *,
    cwd: Path | None = None,
) -> Path:
    """Point ``client`` at the hosted server. Returns the config path written.

    ``token`` (``<key_id>:<secret>``) signs in as that service account with no
    browser; without it the agent signs in with an Appknox account (OAuth).
    """
    if client in _MANUAL:
        raise SystemExit("✗ " + _MANUAL[client])
    if not url.startswith("https://"):
        raise SystemExit("✗ The server URL must start with https://")
    token = check_service_account_key(token) if token else None
    if client == "claude":
        _claude_mcp_add(url, token)
        return Path.home() / ".claude.json"
    top_key, path = _target(client, Path.home(), cwd or Path.cwd())
    if top_key == "codex":
        _write_codex(path, url, token)
    else:
        _write_json(path, top_key, json_entry(client, url, token))
    return path


def remove(client: str, *, cwd: Path | None = None) -> Path:
    """Remove the appknox entry for ``client``. Returns the config path touched.

    Also cleans Claude Desktop's config file, where older local-server setups
    put the entry.
    """
    if client == "claude":
        _claude_mcp_remove()
        return Path.home() / ".claude.json"
    if client == "claude-desktop":
        path = _claude_desktop_path(Path.home())
        _remove_json(path, "mcpServers")
        return path
    top_key, path = _target(client, Path.home(), cwd or Path.cwd())
    if top_key == "codex":
        _remove_codex_toml(path)
    else:
        _remove_json(path, top_key)
    return path


def sign_in_hint(client: str, token: str | None) -> str:
    """What the user does next in ``client`` to finish connecting."""
    if token:
        return (
            f"Signs in with the service-account key from {TOKEN_ENV}; "
            "no further step needed."
        )
    return {
        "claude": "In Claude Code run /mcp → appknox → Authenticate.",
        "codex": "Run: codex mcp login appknox",
        "gemini": "In Gemini CLI run /mcp auth appknox.",
    }.get(
        client,
        "Open the agent's MCP settings and sign in to 'appknox' (browser login).",
    )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(
        description="Add or remove the hosted Appknox MCP server in an agent's config."
    )
    parser.add_argument("--client", required=True, help=", ".join(CLIENTS))
    parser.add_argument(
        "--remote",
        default=DEFAULT_REMOTE_URL,
        metavar="URL",
        help=f"Server URL (default {DEFAULT_REMOTE_URL}; dedicated instances: "
        "https://<host>/mcp). Signs in with the service-account key in "
        f"{TOKEN_ENV} if set, else with an Appknox account.",
    )
    parser.add_argument("--cwd", default=".", help="Dir for per-project configs.")
    parser.add_argument(
        "--remove", action="store_true", help="Remove the appknox server entry."
    )
    args = parser.parse_args(argv)
    cwd = Path(args.cwd).resolve()
    if args.remove:
        remove(args.client, cwd=cwd)
        return
    token = os.environ.get(TOKEN_ENV) or None
    configure(args.client, args.remote, token, cwd=cwd)
    print(f"→ {sign_in_hint(args.client, token)}")


if __name__ == "__main__":
    main()
