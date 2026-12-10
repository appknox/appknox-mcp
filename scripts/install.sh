#!/usr/bin/env bash
#
# Connect your MCP-capable agent(s) to the hosted Appknox KnoxIQ MCP server.
#
#   ./scripts/install.sh                 # auto-detect clients, then multi-select
#   ./scripts/install.sh cursor codex    # configure the named clients directly
#
# Supported: claude | codex | copilot | cursor | gemini | vscode | windsurf
# (Claude Desktop adds remote servers in the app: Settings → Connectors.)
#
# Sign-in, asked once:
#   1) Appknox account — the agent opens a browser login the first time.
#   2) Service account — paste "<Access Key ID>:<Secret>" (hidden input); it is
#      saved in the agent's config and no browser is needed.
#
# Env overrides: APPKNOX_MCP_URL (server URL), APPKNOX_ACCESS_TOKEN (service-
# account key; skips the sign-in question). Agents other than Claude Code
# (whose plugin carries it) are offered the workflow skill via npx skills.
#
# The hosted server (mcp.appknox.com) gets the plugin and skill from this
# GitHub repo; any other instance (staging, dedicated) hands out its own, set
# up to connect to it.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DEFAULT_URL="https://mcp.appknox.com/mcp"
GITHUB_REPO="appknox/appknox-mcp"
# Detection order = display order.
ALL_CLIENTS=(claude cursor codex copilot gemini windsurf vscode)

info()  { printf '  %s\n' "$1"; }
step()  { printf '\n\033[1m▸ %s\033[0m\n' "$1"; }
warn()  { printf '\033[33m  %s\033[0m\n' "$1"; }
die()   { printf '\033[31m✗ %s\033[0m\n' "$1" >&2; exit 1; }

# dedupe NAME items...: set array NAME to items, first occurrence kept
# (bash 3.2 on macOS has no mapfile).
dedupe() {
  local name="$1" item out=() seen=" "
  shift
  for item in "$@"; do
    case "$seen" in *" $item "*) ;; *) out+=("$item"); seen="$seen$item " ;; esac
  done
  eval "$name=(\"\${out[@]}\")"
}

client_label() {
  case "$1" in
    claude)   echo "Claude Code" ;;
    cursor)   echo "Cursor" ;;
    codex)    echo "Codex CLI" ;;
    copilot)  echo "GitHub Copilot CLI" ;;
    gemini)   echo "Gemini CLI" ;;
    windsurf) echo "Windsurf" ;;
    vscode)   echo "VS Code (project: this directory)" ;;
    *)        echo "$1" ;;
  esac
}

# Presence heuristics: an app bundle, a CLI on PATH, or the client's config dir.
is_present() {
  case "$1" in
    claude)   command -v claude >/dev/null 2>&1 || [ -d "$HOME/.claude" ] ;;
    cursor)   [ -d "$HOME/.cursor" ] || [ -d "/Applications/Cursor.app" ] || command -v cursor >/dev/null 2>&1 ;;
    codex)    command -v codex >/dev/null 2>&1 || [ -d "$HOME/.codex" ] ;;
    copilot)  command -v copilot >/dev/null 2>&1 || [ -d "$HOME/.copilot" ] ;;
    gemini)   command -v gemini >/dev/null 2>&1 || [ -d "$HOME/.gemini" ] ;;
    windsurf) [ -d "$HOME/.codeium/windsurf" ] || [ -d "/Applications/Windsurf.app" ] || command -v windsurf >/dev/null 2>&1 ;;
    vscode)   command -v code >/dev/null 2>&1 || [ -d "/Applications/Visual Studio Code.app" ] || [ -d "$HOME/.vscode" ] ;;
    *)        return 1 ;;
  esac
}

is_valid_client() {
  local c
  for c in "${ALL_CLIENTS[@]}"; do [ "$c" = "$1" ] && return 0; done
  return 1
}

# configure_mcp.py is stdlib-only: any python3 works, else uv's.
run_configure() {
  if command -v python3 >/dev/null 2>&1; then
    python3 "$REPO_DIR/scripts/configure_mcp.py" "$@"
  elif command -v uv >/dev/null 2>&1; then
    uv run --no-project python "$REPO_DIR/scripts/configure_mcp.py" "$@"
  else
    die "Needs python3 (or uv) to write the client configs."
  fi
}

# ---- 1. choose clients ------------------------------------------------------
SELECTED=()
if [ "$#" -gt 0 ]; then
  for c in "$@"; do
    [ "$c" = "claude-desktop" ] && die "Claude Desktop: add $DEFAULT_URL under Settings → Connectors → Add custom connector."
    is_valid_client "$c" || die "Unknown client '$c'. Choose from: ${ALL_CLIENTS[*]}"
    SELECTED+=("$c")
  done
else
  step "Detecting MCP-capable clients"
  DETECTED=()
  for c in "${ALL_CLIENTS[@]}"; do
    if is_present "$c"; then DETECTED+=("$c"); fi
  done
  [ "${#DETECTED[@]}" -gt 0 ] || die "None detected. Name one: ./scripts/install.sh <$(IFS='|'; echo "${ALL_CLIENTS[*]}")>"
  i=1
  for c in "${DETECTED[@]}"; do
    printf '    %d) %s\n' "$i" "$(client_label "$c")"
    i=$((i + 1))
  done
  info "Pick space-separated numbers, or 'a' for all."
  printf '  select> '
  read -r answer
  for tok in $answer; do
    case "$tok" in
      a|A|all) SELECTED=("${DETECTED[@]}") ;;
      ''|*[!0-9]*) warn "Ignoring '$tok'." ;;
      *)
        if [ "$tok" -ge 1 ] && [ "$tok" -le "${#DETECTED[@]}" ]; then
          SELECTED+=("${DETECTED[$((tok - 1))]}")
        else
          warn "Ignoring out-of-range choice '$tok'."
        fi
        ;;
    esac
  done
fi
[ "${#SELECTED[@]}" -gt 0 ] || die "Nothing selected."
dedupe SELECTED "${SELECTED[@]}"

# ---- 2. server and sign-in --------------------------------------------------
step "Server"
URL="${APPKNOX_MCP_URL:-}"
if [ -z "$URL" ]; then
  info "Press Enter for $DEFAULT_URL (dedicated instances: your instance's /mcp URL)."
  printf '  URL> '
  read -r URL
  URL="${URL:-$DEFAULT_URL}"
fi

URL="${URL%/}"
case "$URL" in https://*) ;; *) die "The server URL must start with https://" ;; esac
if [ "$URL" = "$DEFAULT_URL" ]; then
  MARKETPLACE="$GITHUB_REPO"
  SKILL_SOURCE="$GITHUB_REPO"
else
  MARKETPLACE="$URL/plugin/marketplace.json"
  SKILL_SOURCE="$URL/skill/SKILL.md"
fi

step "Sign-in"
if [ -n "${APPKNOX_ACCESS_TOKEN:-}" ]; then
  info "APPKNOX_ACCESS_TOKEN is set in your environment: using it as the service-account key."
  info "(Unset it and re-run to sign in with an Appknox account instead.)"
else
  info "1) Appknox account — log in in the browser the first time (default)"
  info "2) Service account — paste its key now; no browser (CI, shared agents)"
  printf '  choice [1]> '
  read -r choice
  if [ "${choice:-1}" = "2" ]; then
    info "Access Key ID and Secret from Organization Settings → Service Account,"
    info "as <Access Key ID>:<Secret> (input hidden)."
    printf '  key> '
    read -rs APPKNOX_ACCESS_TOKEN
    printf '\n'
    [ -n "$APPKNOX_ACCESS_TOKEN" ] || die "No key entered."
  fi
fi
if [ -n "${APPKNOX_ACCESS_TOKEN:-}" ]; then
  export APPKNOX_ACCESS_TOKEN
  info "Using the service account (saved in each agent's config)."
else
  unset APPKNOX_ACCESS_TOKEN
fi

# ---- 3. write each client's config ------------------------------------------
# VS Code's config is per project; keep a saved key out of git.
ensure_gitignored() {
  [ -n "${APPKNOX_ACCESS_TOKEN:-}" ] && [ -d "$PWD/.git" ] || return 0
  local gi="$PWD/.gitignore"
  if [ ! -f "$gi" ] || ! grep -qxF "$1" "$gi"; then
    printf '%s\n' "$1" >> "$gi"
    info "✓ Added '$1' to .gitignore (holds your key)"
  fi
}

# The server hands out the plugin: the server itself, slash commands
# (/appknox:triage, :fix, :upload, :verify), the fixer agent and the workflow
# skill. A service-account key goes in a separate `claude mcp add` entry, which
# Claude Code uses instead of the plugin's copy of the server.
install_claude() {
  if [ -n "${APPKNOX_ACCESS_TOKEN:-}" ]; then
    run_configure --client claude --remote "$URL" --cwd "$PWD"
  fi
  # Before 1.2.0 the marketplace was named "appknox" (appknox@appknox).
  claude plugin uninstall appknox@appknox -y >/dev/null 2>&1 || true
  claude plugin marketplace remove appknox >/dev/null 2>&1 || true
  claude plugin marketplace add "$MARKETPLACE" --scope user >/dev/null
  claude plugin install appknox@mcp --scope user >/dev/null
  info "✓ Installed the appknox plugin (server, slash commands, fixer agent, skill)"
  [ -n "${APPKNOX_ACCESS_TOKEN:-}" ] || info "→ Then in Claude Code: /mcp → plugin:appknox:mcp → Authenticate."
}

for CLIENT in "${SELECTED[@]}"; do
  step "$(client_label "$CLIENT")"
  case "$CLIENT" in
    claude) install_claude ;;
    vscode) run_configure --client vscode --remote "$URL" --cwd "$PWD"
            ensure_gitignored ".vscode/mcp.json" ;;
    *)      run_configure --client "$CLIENT" --remote "$URL" --cwd "$PWD" ;;
  esac
done

# ---- 4. the workflow skill (agents other than Claude Code) ------------------
# Claude Code's plugin already carries the skill; the others get it from the
# skills CLI (skills.sh). Names are the skills CLI's agent ids.
skill_agent() {
  case "$1" in
    cursor)          echo cursor ;;
    codex)           echo codex ;;
    copilot|vscode)  echo github-copilot ;;
    gemini)          echo gemini-cli ;;
    windsurf)        echo windsurf ;;
  esac
}
SKILL_AGENTS=()
for CLIENT in "${SELECTED[@]}"; do
  a="$(skill_agent "$CLIENT")"
  [ -n "$a" ] && SKILL_AGENTS+=("$a")
done
if [ "${#SKILL_AGENTS[@]}" -gt 0 ]; then
  dedupe SKILL_AGENTS "${SKILL_AGENTS[@]}"
  SKILL_CMD=(npx -y skills add "$SKILL_SOURCE" --skill appknox-knoxiq -g -y)
  for a in "${SKILL_AGENTS[@]}"; do SKILL_CMD+=(-a "$a"); done
  step "Workflow skill"
  if ! command -v npx >/dev/null 2>&1; then
    info "Needs Node.js. Later: npx skills add $SKILL_SOURCE --skill appknox-knoxiq -g"
  else
    info "Triage, fix, PoC check and re-scan, for: ${SKILL_AGENTS[*]}"
    printf '  install it? [Y/n]> '
    read -r yn
    case "${yn:-y}" in
      n|N|no) info "Skipped. Later: npx skills add $SKILL_SOURCE --skill appknox-knoxiq -g" ;;
      *)
        if "${SKILL_CMD[@]}" >/dev/null 2>&1; then
          info "✓ Installed the appknox-knoxiq skill (update: npx skills update appknox-knoxiq -g)"
        else
          warn "Skill install failed. Run it yourself: ${SKILL_CMD[*]}"
        fi
        ;;
    esac
  fi
fi

# ---- 5. done ----------------------------------------------------------------
step "Done"
info "Restart the agent(s) so they load the server."
info "To remove: ./scripts/uninstall.sh <client>"
