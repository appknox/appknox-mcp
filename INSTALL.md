# Connecting an agent to the Appknox MCP server

Written so an **AI coding agent** (Claude Code, Cursor, Codex, …) can set this
up end to end; a human can follow it too. The server is hosted by Appknox at
`https://mcp.appknox.com/mcp`, so there is nothing to install or run locally:
setup is one config entry in the agent, plus (optional) slash commands or a
skill. This guide is also served by the server, at
`https://mcp.appknox.com/mcp/install.md`, next to a setup page at
`https://mcp.appknox.com/mcp/install`.

> **Agent:** first work out **which client you are running as** (Claude Code,
> Cursor, Codex, GitHub Copilot CLI, Gemini CLI, VS Code, Windsurf, Claude
> Desktop, …): steps 2–3 depend on it. Ask the user only:
> 1. **How to sign in:** *Appknox account* (default; a browser login the first
>    time) or *service account* (they give you `<Access Key ID>:<Secret>`; no
>    browser, suits CI and shared agents).
> 2. **Dedicated instance?** Only if they mention one: use their instance's
>    `https://<host>/mcp` instead of the default URL, and follow the guide it
>    serves at `https://<host>/mcp/install.md` (its plugin and skill connect
>    to it).
>
> Never print a service-account key back, and never put it in a file inside a
> git repository unless that file is git-ignored.

## 1. How the two sign-ins differ

| | Appknox account | Service account |
|---|---|---|
| Config | Server URL only | Server URL + header `Authorization: Bearer <Access Key ID>:<Secret>` |
| First use | The agent opens a browser: Appknox login, then consent | Connected straight away |
| Acts as | The user, with their dashboard permissions | The service account, with its scopes and projects |
| Stored | The agent's own token store (refreshed automatically) | The agent's MCP config file |

The header must be **absent** for an Appknox-account sign-in: most agents turn
OAuth off when any `Authorization` header is configured, even an empty one.

A service account is created by an organization Owner under **Organization
Settings → Service Account**, with at least **Projects: Read**, **Scan Results
(VA): Read** and **Upload App: Write**, and access to the projects to work on.

## 2. Add the server

Add one `appknox` entry to the client's MCP config, merged into what is
already there (leave other servers alone). Drop the `headers` / `--header`
part for an Appknox account. From a clone of this repo,
`./scripts/install.sh` (or `.\scripts\install.ps1`) does this interactively
for several clients at once, and offers to install the skill (step 3b) for them.

<details>
<summary><strong>Claude Code</strong></summary>

Install the plugin (step 3a): it adds the server along with the slash
commands, so an Appknox-account sign-in needs nothing else. For a service
account, also add the server with the key; this entry takes the place of the
plugin's copy:

```bash
claude mcp add --scope user --transport http appknox https://mcp.appknox.com/mcp \
  --header "Authorization: Bearer <Access Key ID>:<Secret>"
```

User scope: every project on this machine, saved in `~/.claude.json`.
</details>

<details>
<summary><strong>Cursor</strong> — <code>~/.cursor/mcp.json</code></summary>

```json
{
  "mcpServers": {
    "appknox": {
      "type": "http",
      "url": "https://mcp.appknox.com/mcp",
      "headers": { "Authorization": "Bearer <Access Key ID>:<Secret>" }
    }
  }
}
```
</details>

<details>
<summary><strong>VS Code / Copilot Chat</strong> — <code>.vscode/mcp.json</code> (per project; git-ignore it if it holds a key)</summary>

```json
{
  "servers": {
    "appknox": {
      "type": "http",
      "url": "https://mcp.appknox.com/mcp",
      "headers": { "Authorization": "Bearer <Access Key ID>:<Secret>" }
    }
  }
}
```
</details>

<details>
<summary><strong>GitHub Copilot CLI</strong> — <code>~/.copilot/mcp-config.json</code></summary>

```json
{
  "mcpServers": {
    "appknox": {
      "type": "http",
      "url": "https://mcp.appknox.com/mcp",
      "headers": { "Authorization": "Bearer <Access Key ID>:<Secret>" },
      "tools": ["*"]
    }
  }
}
```

`"tools": ["*"]` is required: without it Copilot CLI exposes none of the tools.
</details>

<details>
<summary><strong>Codex CLI</strong> — <code>~/.codex/config.toml</code></summary>

```toml
[mcp_servers.appknox]
url = "https://mcp.appknox.com/mcp"
http_headers = { Authorization = "Bearer <Access Key ID>:<Secret>" }
```
</details>

<details>
<summary><strong>Gemini CLI</strong> — <code>~/.gemini/settings.json</code></summary>

```json
{
  "mcpServers": {
    "appknox": {
      "httpUrl": "https://mcp.appknox.com/mcp",
      "headers": { "Authorization": "Bearer <Access Key ID>:<Secret>" }
    }
  }
}
```

Or install the extension, which also loads the workflow:
`gemini extensions install https://github.com/appknox/appknox-mcp` (Appknox
account sign-in).
</details>

<details>
<summary><strong>Windsurf</strong> — <code>~/.codeium/windsurf/mcp_config.json</code></summary>

```json
{
  "mcpServers": {
    "appknox": {
      "serverUrl": "https://mcp.appknox.com/mcp",
      "headers": { "Authorization": "Bearer <Access Key ID>:<Secret>" }
    }
  }
}
```
</details>

<details>
<summary><strong>Claude Desktop / claude.ai</strong></summary>

Settings → Connectors → **Add custom connector** → `https://mcp.appknox.com/mcp`.
Appknox-account sign-in only (custom headers can't be set there).
</details>

## 3. Add the workflow

The server's tools work on their own; the **workflow** (resolve the build →
triage by exploitability → fix → verify with the PoC → re-scan) comes as a
skill, or as slash commands in Claude Code.

> **Agent:** do 3a only if you are Claude Code; otherwise do 3b.

**3a. Claude Code: the plugin** — the server itself, slash commands
`/appknox:triage`, `/appknox:fix`, `/appknox:upload`, `/appknox:verify`, the
`appknox-fixer` sub-agent, and the workflow skill:

```bash
claude plugin marketplace add appknox/appknox-mcp
claude plugin install appknox@mcp
```

(In a session: `/plugin marketplace add <same URL>`, then
`/plugin install appknox@mcp`.)

**3b. Any other agent: the skill** ([Agent Skills](https://agentskills.io)
format, installed by the [`skills`](https://skills.sh) CLI into Cursor, Codex,
Copilot, Gemini, Windsurf, VS Code and many more; needs Node.js):

```bash
npx skills add appknox/appknox-mcp        # this project
npx skills add appknox/appknox-mcp -g     # all projects
```

Clients that show MCP prompts as slash commands also get the server's
`triage`, `fix` and `verify` prompts, which carry the same workflow.

## 4. Restart, sign in, verify

1. Restart the agent (or its session) so it loads the server.
2. **Appknox account:** sign in once.
   - Claude Code: `/mcp` → `plugin:appknox:mcp` (the plugin) or `appknox` →
     **Authenticate**.
   - Codex: `codex mcp login appknox`. Gemini CLI: `/mcp auth appknox`.
   - Cursor / VS Code / Windsurf / Copilot: the server shows a sign-in or
     "Needs authentication" action in its MCP panel.

   The browser opens the Appknox login, then a consent page listing what the
   agent may do; approve it and the agent finishes on its own.
   **Service account:** nothing to do; `/mcp` shows `appknox` as connected.
   (Claude Code lists the plugin's copy as `plugin:appknox:mcp` when no
   key was added.)
3. Check: `/mcp` (Claude Code, Codex, Copilot CLI) lists `appknox` (Claude
   Code plugin: `plugin:appknox:mcp`) with its tools, or ask the agent to *"list the Appknox tools"*.

A rejected service-account key gives an immediate `401 … service-account key
was rejected` (wrong key, inactive or expired account, or missing scopes), not
a browser prompt.

## 5. Update / remove

The server is hosted, so it is always current. The plugin and the skill are
copies on your machine; update them with:

```bash
claude plugin marketplace update mcp && claude plugin update appknox@mcp   # Claude Code plugin, then restart
npx skills update appknox-knoxiq                                                     # the skill (add -g if installed with -g)
```

`npx skills update` re-downloads the skill from where it was added from and
replaces it if it changed. Claude Code doesn't auto-update third-party
marketplaces unless you turn it on (`/plugin` → Marketplaces → `appknox` →
Enable auto-update).

To remove it, delete the `appknox`
entry from the client's config (Claude Code: `claude mcp remove appknox --scope
user`), then:

```bash
claude plugin uninstall appknox@mcp && claude plugin marketplace remove mcp   # Claude Code plugin
npx skills remove appknox-knoxiq                                                     # the skill
```

From a clone, `./scripts/uninstall.sh <client>` does both.
