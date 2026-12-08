# Appknox KnoxIQ plugin

Connects Claude Code to [Appknox](https://www.appknox.com) KnoxIQ so it can fetch
the vulnerabilities Appknox found in your mobile app, fix them in your repo,
verify each fix with the finding's own proof-of-concept, and confirm it with a
re-scan.

## Install

```bash
claude plugin marketplace add appknox/appknox-mcp
claude plugin install appknox@appknox
```

Restart Claude Code, then `/mcp` → `appknox` → **Authenticate** once (Appknox
login in the browser). Dedicated instances: add your instance's
`https://<host>/mcp/plugin/marketplace.json` instead; the plugin it serves
connects to that instance.

**Service account** (no browser): also add the server with its key. Claude
Code then uses that entry instead of the plugin's copy:

```bash
claude mcp add --scope user --transport http appknox https://mcp.appknox.com/mcp \
  --header "Authorization: Bearer <Access Key ID>:<Secret>"
```

**Update:** `claude plugin marketplace update appknox && claude plugin update
appknox@appknox`, then restart.

## What it adds

- **MCP server** — `appknox`, the hosted Appknox server (signs in with your
  Appknox account; the plugin asks for no credentials).
- **Commands** — `/appknox:triage`, `/appknox:fix`, `/appknox:upload`,
  `/appknox:verify`.
- **Agent** — `appknox-fixer`, which fixes one finding and verifies it with its PoC.
- **Skill** — `appknox-knoxiq`, the fix-and-verify workflow the commands follow.

## What it runs, sends, and fetches

- **Runs:** nothing locally; the commands call the hosted `appknox` server's tools.
- **Sends:** through that server, build/vulnerability IDs and, for
  `upload_binary`, the app binary you choose (uploaded from your machine to
  Appknox storage through a presigned URL).
- **Fetches:** build metadata, vulnerability analyses, KnoxIQ findings
  (exploitability, PoC verification steps, remediation guidance).
- **Never sends:** your source code. Fixes and PoC checks run locally in Claude
  Code.

## Privacy

Data handled by Appknox is covered by the
[Appknox Privacy Policy](https://www.appknox.com/privacy-policy). The plugin
itself stores nothing.

## Support

Issues: <https://github.com/appknox/appknox-mcp/issues>
