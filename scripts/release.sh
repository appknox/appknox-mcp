#!/usr/bin/env bash
#
# Bump VERSION, sync the manifests, and push the commit and its tag to main.
# The tag runs .github/workflows/release.yml, which tests, builds the client
# archive and publishes the GitHub Release. Uses your own git login; no stored
# secret is involved.
#
#   ./scripts/release.sh patch | minor | major
#
# Run from a clean, up-to-date main checkout.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
info() { printf '  %s\n' "$1"; }
step() { printf '\n\033[1m▸ %s\033[0m\n' "$1"; }
die()  { printf '\033[31m✗ %s\033[0m\n' "$1" >&2; exit 1; }

BUMP="${1:-}"
case "$BUMP" in patch|minor|major) ;; *) die "Usage: $0 <patch|minor|major>" ;; esac
cd "$REPO_DIR"

step "Checking the working tree"
[ -z "$(git status --porcelain)" ] || die "Uncommitted changes: commit or stash first."
[ "$(git branch --show-current)" = "main" ] || die "Check out main first."
git pull --ff-only

step "Bumping the $BUMP version"
IFS=. read -r MAJOR MINOR PATCH < VERSION
case "$BUMP" in
  major) MAJOR=$((MAJOR + 1)); MINOR=0; PATCH=0 ;;
  minor) MINOR=$((MINOR + 1)); PATCH=0 ;;
  patch) PATCH=$((PATCH + 1)) ;;
esac
VERSION="$MAJOR.$MINOR.$PATCH"
TAG="v$VERSION"
git rev-parse -q --verify "refs/tags/$TAG" >/dev/null && die "Tag $TAG already exists."
echo "$VERSION" > VERSION
python3 scripts/sync_version.py
info "New version: $VERSION"

step "Committing and tagging"
git add VERSION plugins/appknox/.claude-plugin/plugin.json gemini-extension.json server.json
git commit -m "Release $VERSION"
git tag "$TAG"
git push origin main "$TAG"

step "Done"
info "$TAG pushed: the release workflow is building and publishing it."
