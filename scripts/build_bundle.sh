#!/usr/bin/env bash
#
# Build the archive the hosted server pins and hands out:
#   dist/appknox-mcp-client-<version>.tar.gz  (+ .sha256)
#
# Contents: the Claude Code marketplace and plugin, the skill, INSTALL.md,
# LICENSE and VERSION, from the committed tree (HEAD), never the working copy.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$REPO_DIR"
VERSION="$(tr -d '[:space:]' < VERSION)"
NAME="appknox-mcp-client-$VERSION"
mkdir -p dist
git archive --format=tar HEAD .claude-plugin plugins skills INSTALL.md LICENSE VERSION \
  | gzip -n > "dist/$NAME.tar.gz"
(cd dist && shasum -a 256 "$NAME.tar.gz" > "$NAME.tar.gz.sha256")
cat "dist/$NAME.tar.gz.sha256"
