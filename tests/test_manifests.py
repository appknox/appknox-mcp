"""The manifests, skill copies and docs stay consistent with each other."""

import json
import re
import subprocess
import sys
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parent.parent
URL = "https://mcp.appknox.com/mcp"
SKILL = ROOT / "skills" / "appknox-knoxiq" / "SKILL.md"


def _json(rel: str) -> dict:
    return json.loads((ROOT / rel).read_text())


@pytest.mark.parametrize("script", ["sync_version.py", "sync_skill.py"])
def test_generated_files_are_in_sync(script: str) -> None:
    result = subprocess.run(
        [sys.executable, str(ROOT / "scripts" / script), "--check"],
        capture_output=True,
        text=True,
    )
    assert result.returncode == 0, result.stdout + result.stderr


def test_version_is_semver() -> None:
    assert re.fullmatch(r"\d+\.\d+\.\d+", (ROOT / "VERSION").read_text().strip())


def test_skill_frontmatter() -> None:
    text = SKILL.read_text()
    match = re.match(r"---\n(.*?)\n---\n", text, re.S)
    assert match, "SKILL.md needs YAML frontmatter"
    meta = yaml.safe_load(match.group(1))
    assert meta["name"] == "appknox-knoxiq" == SKILL.parent.name
    assert 0 < len(meta["description"]) <= 1024
    # The hosted server turns this section into its triage/fix/verify prompts.
    assert "\n## Workflow\n\n" in text
    for section in ("API-SCAN FINDINGS", "INTENTIONALLY VULNERABLE CODE"):
        assert section in text


def test_every_manifest_names_the_hosted_server() -> None:
    plugin_mcp = _json("plugins/appknox/.mcp.json")["mcpServers"]["appknox"]
    assert plugin_mcp == {"type": "http", "url": URL}
    gemini = _json("gemini-extension.json")
    assert gemini["mcpServers"]["appknox"]["httpUrl"] == URL
    assert (ROOT / gemini["contextFileName"]).is_file()
    registry = _json("server.json")
    assert [r["url"] for r in registry["remotes"]] == [URL]
    assert registry["repository"]["url"] == "https://github.com/appknox/appknox-mcp"


def test_marketplace_points_at_the_plugin() -> None:
    marketplace = _json(".claude-plugin/marketplace.json")
    assert marketplace["name"] == "appknox"
    (entry,) = marketplace["plugins"]
    assert entry["name"] == _json("plugins/appknox/.claude-plugin/plugin.json")["name"]
    assert (ROOT / entry["source"] / ".claude-plugin" / "plugin.json").is_file()


def test_registry_name_is_claimed_in_readme() -> None:
    # The MCP Registry checks this marker for io.github.<org>/<repo> names.
    name = _json("server.json")["name"]
    assert f"mcp-name: {name}" in (ROOT / "README.md").read_text()


def test_no_plain_http_urls() -> None:
    files = [
        *ROOT.glob("*.md"),
        *ROOT.glob("*.json"),
        *(ROOT / "plugins").rglob("*.*"),
        *(ROOT / "skills").rglob("*.md"),
        *(ROOT / "scripts").glob("*.*"),
    ]
    for path in files:
        if path.suffix in {".md", ".json", ".sh", ".ps1", ".py"}:
            for url in re.findall(r"http://[^\s\"'<>)`]+", path.read_text()):
                assert url.startswith("http://fsf.org"), f"{path}: {url}"
