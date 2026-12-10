# Appknox MCP Server

<!-- mcp-name: io.github.appknox/appknox-mcp -->

An [MCP](https://modelcontextprotocol.io) server that connects your AI coding
agent to [Appknox](https://www.appknox.com) KnoxIQ, so it can **fetch the
vulnerabilities Appknox found in your app, fix them in your repo, and verify each
fix with the finding's own proof-of-concept** — without leaving your editor.

Works with any MCP-capable agent. Verified with **Claude**, **Codex**,
**Copilot**, **Cursor**, and **Windsurf** — anything else that speaks MCP
should work too.

---

## Install

The server is hosted by Appknox at `https://mcp.appknox.com/mcp`: nothing to
install or run locally. Pick how the agent signs in:

- **Appknox account** (default): the agent opens a browser the first time; you
  log in to Appknox and approve access. It then acts as you.
- **Service account**: paste its key once when setting up; no browser. Suits
  CI, headless runs and shared agents.

Setup page with copy-paste commands for every agent:
**https://mcp.appknox.com/mcp/install**

### Claude Code

```bash
# the server, slash commands, fixer agent and workflow skill
claude plugin marketplace add appknox/appknox-mcp
claude plugin install appknox@mcp
# then /mcp → plugin:appknox:mcp → Authenticate

# service account instead: also add the server with its key (no browser)
claude mcp add --scope user --transport http appknox https://mcp.appknox.com/mcp \
  --header "Authorization: Bearer <Access Key ID>:<Secret>"
```

### Any other agent

Add one entry to the agent's MCP config: the URL, plus the header for a
service account. Per-client snippets are on the setup page and in
[INSTALL.md](INSTALL.md); or ask the agent: *"Set up the Appknox MCP server by
following https://mcp.appknox.com/mcp/install.md"*.

Then add the workflow as a skill (Cursor, Codex, Copilot, Gemini, Windsurf,
VS Code and more):

```bash
npx skills add appknox/appknox-mcp
```

Gemini CLI can instead install this repo as an extension (the server and the
workflow in one step): `gemini extensions install https://github.com/appknox/appknox-mcp`.

**Dedicated Appknox instance?** Use your instance's URL in place of
`https://mcp.appknox.com/mcp`, and install the plugin and skill from it, so
they connect to it: `claude plugin marketplace add https://<host>/mcp/plugin/marketplace.json`,
`npx skills add https://<host>/mcp/skill/SKILL.md`. Its setup page is
`https://<host>/mcp/install`.

From a clone of this repo, `./scripts/install.sh` (`.\scripts\install.ps1` on
Windows) detects your agents, asks how to sign in, configures each one, and
offers to install the workflow skill for the agents other than Claude Code.

## Verify it's connected

Restart the agent, then:

- **Appknox account:** sign in once — Claude Code `/mcp` → `plugin:appknox:mcp`
  (the plugin) or `appknox` → **Authenticate**; Codex `codex mcp login appknox`; Gemini CLI
  `/mcp auth appknox`; Cursor, VS Code, Windsurf and Copilot show a sign-in
  action on the server in their MCP panel.
- **Service account:** nothing to do; the server shows as connected.

`/mcp` (Claude Code, Codex, Copilot CLI) or the agent's MCP panel lists
`appknox` with its tools. In Claude Code, `/appknox:triage` confirms the plugin
loaded.

---

## Usage

Inside your app's repository, once the server is connected:

### First run — resolving which build to check

The tools work against a specific Appknox **file_id** (a scanned build). You
don't need to look one up:

- **Don't mention one** and the agent detects your app's `package_name` (and
  Android/iOS platform) from the repo, resolves it to the latest scanned build
  on Appknox, and tells you which build it found before doing anything else —
  confirm it or point it at a different one.
- **Already have a file_id** (e.g. checking an older build on purpose)? Just
  say so — it's used directly, after a quick check that it's still current.

```
You:   Find and fix the Appknox vulnerabilities in this repo.
Agent: No file_id given — I'll detect this app from the repo and use its
       latest scanned build. Found com.appknox.demo (Android), latest is
       file_id 48213 (v3.2.1, scanned 2 days ago). Use this one?
You:   Yes.
Agent: [checks scan readiness, then lists vulnerabilities by exploitability…]
```

### Claude Code

| Command | What it does |
|---|---|
| `/appknox:triage` | Lists KnoxIQ vulnerabilities for the latest scanned build and — on your selection — fixes them, verifying each with its PoC. |
| `/appknox:fix <selection>` | Fixes the finding(s) you name — a single **analysis_id**, `all`, a **severity**, or an **exploitability range** (`highly exploitable`) — and verifies each with its PoC. Optional `file_id` second arg. |
| `/appknox:upload <binary-path>` | Uploads a built binary (APK/IPA/…) to Appknox and starts a fresh scan; returns the new `file_id`. |
| `/appknox:verify <new_file_id> [old_file_id]` | Compares the re-scanned build to report which vulnerabilities are **resolved** vs **still open**. |

No `file_id` needed for triage/fix — the app is resolved from the repo's
`package_name`. If KnoxIQ isn't enabled or the scan isn't ready, the command says
so instead of showing an empty list.

Full loop: `/appknox:triage` → fix → build → `/appknox:upload` → `/appknox:verify`.

### Any other client (Codex, Cursor, Gemini, …)

With the skill installed (`npx skills add appknox/appknox-mcp`), or through
the server's `triage` / `fix` / `verify` prompts where the client shows them,
just ask:

- *"Find and fix the Appknox vulnerabilities in this repo."*
- *"Fix Appknox analysis 405."* / *"Fix all highly exploitable findings."*
- *"Upload build/app-release.apk to Appknox."*
- *"Did my fixes work? Compare build 987 against 950."*

The fixes are left **staged** for you to review — the commands never commit. A
local PoC check is confidence, not proof; the Appknox re-scan is the ground truth.

---

## Credentials

**Appknox account:** nothing to create. The agent signs in through the Appknox
login and consent page and acts with your own dashboard permissions; the token
lives in the agent's own token store and refreshes automatically. Revoke it by
clearing the agent's authentication (Claude Code: `/mcp` → `appknox` → *Clear
authentication*).

**Service account:** created by an organization **Owner**:

1. Appknox → **Organization Settings** → **Service Account**.
2. Create one with at least **Projects: Read**, **Scan Results (VA): Read** and
   **Upload App: Write**.
3. Under **Project Access**, pick **All Projects** or the projects to work on.
4. Copy the **Access Key ID** and **Secret Access Key**. The agent sends them
   as `Authorization: Bearer <Access Key ID>:<Secret>`.

The key is saved in the agent's MCP config file (for Claude Code,
`~/.claude.json`), so keep project-level configs that hold it out of git.

---

## Data handling & privacy

- **Hosted by Appknox.** Your agent connects to `mcp.appknox.com` over HTTPS;
  every request carries your own sign-in (OAuth token or service-account key)
  and acts only with that identity's permissions. The server stores nothing.
- **Sends:** build and vulnerability IDs, and — only for `upload_binary` — the
  app binary you choose, which your machine uploads straight to Appknox storage
  through a short-lived presigned URL.
- **Never sends your source code.** Your agent reads and edits code and runs
  PoC checks locally; the server only reads findings and handles uploads.

Data processed by Appknox is covered by the
[Appknox Privacy Policy](https://www.appknox.com/privacy-policy).

## Update

The server is hosted, so it is always current. Update the local plugin and
skill with:

```bash
claude plugin marketplace update mcp && claude plugin update appknox@mcp   # then restart
npx skills update appknox-knoxiq             # add -g if installed with -g
```

## Uninstall

Delete the `appknox` entry from the agent's MCP config (Claude Code:
`claude mcp remove appknox --scope user`), then:

```bash
claude plugin uninstall appknox@mcp      # Claude Code plugin (and its server)
npx skills remove appknox-knoxiq             # the skill
```

From a clone, `./scripts/uninstall.sh <client>` does it for you. Only the
`appknox` entry is touched; restart the agent afterwards.

---

## What's in this repository

The client side of the Appknox MCP server: everything an agent installs to
use it. The server itself is hosted by Appknox.

| Path | What it is |
|---|---|
| `.claude-plugin/marketplace.json`, `plugins/appknox/` | Claude Code marketplace and plugin: the server entry, slash commands, `appknox-fixer` agent, skill |
| `skills/appknox-knoxiq/SKILL.md` | The fix-and-verify workflow as an [Agent Skill](https://agentskills.io) (the source; the plugin carries a copy) |
| `gemini-extension.json` | Gemini CLI extension |
| `server.json` | [MCP Registry](https://registry.modelcontextprotocol.io) entry |
| `scripts/install.*`, `scripts/uninstall.*`, `scripts/configure_mcp.py` | Set up or remove the server in each agent's config |
| `INSTALL.md` | Setup guide written for agents to follow |

See [CONTRIBUTING.md](CONTRIBUTING.md) to change any of it.

## License

[AGPL-3.0](LICENSE).

