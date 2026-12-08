"""Keep the plugin's copy of the skill identical to skills/.

skills/appknox-knoxiq/SKILL.md is the workflow's source: it is what
`npx skills add appknox/appknox-mcp` installs, what the Gemini extension loads,
and what the hosted server serves at /mcp/skill/SKILL.md and turns into its
triage / fix / verify prompts. The Claude Code plugin needs its own copy
inside plugins/appknox/ (plugins can't reference files outside their folder).

    python3 scripts/sync_skill.py          # copy skills/ -> the plugin
    python3 scripts/sync_skill.py --check  # exit 1 if the copy differs (CI)
"""

import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
NAME = "appknox-knoxiq"
SOURCE = ROOT / "skills" / NAME / "SKILL.md"
COPY = ROOT / "plugins" / "appknox" / "skills" / NAME / "SKILL.md"


def main(check: bool) -> int:
    text = SOURCE.read_text()
    if COPY.exists() and COPY.read_text() == text:
        return 0
    if check:
        print(f"✗ {COPY.relative_to(ROOT)} differs from {SOURCE.relative_to(ROOT)}")
        print("Run: python3 scripts/sync_skill.py")
        return 1
    COPY.parent.mkdir(parents=True, exist_ok=True)
    COPY.write_text(text)
    print(f"✓ Copied the {NAME} skill into the plugin")
    return 0


if __name__ == "__main__":
    sys.exit(main(check="--check" in sys.argv[1:]))
