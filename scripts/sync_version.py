"""Copy VERSION into every manifest that repeats it.

VERSION is the single source (bumped by scripts/release.sh). The Claude Code
plugin, the Gemini extension and the MCP Registry entry each carry it; Claude
Code offers plugin users an update only when the plugin's version changes.

    python3 scripts/sync_version.py          # rewrite the manifests
    python3 scripts/sync_version.py --check  # exit 1 if any are stale (CI)
"""

import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
MANIFESTS = (
    "plugins/appknox/.claude-plugin/plugin.json",
    "gemini-extension.json",
    "server.json",
)


def main(check: bool) -> int:
    version = (ROOT / "VERSION").read_text().strip()
    stale = []
    for rel in MANIFESTS:
        path = ROOT / rel
        doc = json.loads(path.read_text())
        if doc.get("version") != version:
            stale.append(rel)
            doc["version"] = version
            if not check:
                path.write_text(json.dumps(doc, indent=2, ensure_ascii=False) + "\n")
    if check and stale:
        print(f"✗ Not at version {version}:", *stale, sep="\n  ")
        print("Run: python3 scripts/sync_version.py")
        return 1
    if not check:
        print(f"✓ Manifests at {version}")
    return 0


if __name__ == "__main__":
    sys.exit(main(check="--check" in sys.argv[1:]))
