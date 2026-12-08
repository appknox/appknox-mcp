# Contributing

This repository is the client side of the Appknox MCP server: the Claude Code
plugin, the workflow skill, agent manifests and the setup scripts. The server
is hosted by Appknox.

## Layout and sources of truth

- **Workflow:** `skills/appknox-knoxiq/SKILL.md`. Edit it there, then run
  `python3 scripts/sync_skill.py` to copy it into the plugin. The hosted
  server serves this file and builds its `triage` / `fix` / `verify` prompts
  from its `## Workflow` section, so keep that heading.
- **Version:** `VERSION`. `python3 scripts/sync_version.py` copies it into
  the plugin, Gemini extension and MCP Registry manifests. Claude Code offers
  plugin users an update only when the plugin's version changes.
- **Agent configs:** `scripts/configure_mcp.py` (stdlib only), used by the
  install and uninstall scripts.

## Tests

```bash
uv run --with pytest --with pyyaml pytest -q
claude plugin validate .            # the marketplace
claude plugin validate plugins/appknox
```

CI runs the same, plus shellcheck on the shell scripts.

## Releasing

```bash
./scripts/release.sh minor      # or patch / major
```

Bumps `VERSION`, syncs the manifests, pushes the commit and a `v<version>` tag
to `main`. The tag runs `.github/workflows/release.yml`, which tests, builds
`appknox-mcp-client-<version>.tar.gz` (the files the hosted server hands out)
and publishes the GitHub Release with the archive and its SHA-256. The server
pins a release by that URL and SHA-256 and picks it up on its next deploy.

## License

By contributing you agree that your contributions are licensed under the
[AGPL-3.0](LICENSE).
