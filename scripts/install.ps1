<#
.SYNOPSIS
    Connect your MCP-capable agent(s) to the hosted Appknox KnoxIQ MCP server.

.DESCRIPTION
    Windows PowerShell counterpart to install.sh: same flow, same
    configure_mcp.py backend, so both write identical config.

    Sign-in, asked once:
      1) Appknox account - the agent opens a browser login the first time.
      2) Service account - paste "<Access Key ID>:<Secret>" (hidden input); it
         is saved in the agent's config and no browser is needed.

.EXAMPLE
    .\scripts\install.ps1                  # auto-detect clients, then multi-select
    .\scripts\install.ps1 cursor codex     # configure the named clients directly

.NOTES
    Supported: claude | codex | copilot | cursor | gemini | vscode | windsurf
    (Claude Desktop adds remote servers in the app: Settings -> Connectors.)
    Env overrides: APPKNOX_MCP_URL, APPKNOX_ACCESS_TOKEN (skips the sign-in question).
#>

param(
    [Parameter(ValueFromRemainingArguments = $true)]
    [string[]]$Clients = @()
)

$ErrorActionPreference = "Stop"

$RepoDir = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
$DefaultUrl = "https://mcp.appknox.com/mcp"
$GithubRepo = "appknox/appknox-mcp"
$AllClients = @("claude", "cursor", "codex", "copilot", "gemini", "windsurf", "vscode")

function Write-Info($msg) { Write-Host "  $msg" }
function Write-Step($msg) { Write-Host "`n> $msg" -ForegroundColor White }
function Write-Warn($msg) { Write-Host "  $msg" -ForegroundColor Yellow }
function Die($msg) { Write-Host "x $msg" -ForegroundColor Red; exit 1 }

function Get-ClientLabel($client) {
    switch ($client) {
        "claude"   { "Claude Code" }
        "cursor"   { "Cursor" }
        "codex"    { "Codex CLI" }
        "copilot"  { "GitHub Copilot CLI" }
        "gemini"   { "Gemini CLI" }
        "windsurf" { "Windsurf" }
        "vscode"   { "VS Code (project: this directory)" }
        default    { $client }
    }
}

function Test-ClientPresent($client) {
    $h = $env:USERPROFILE
    switch ($client) {
        "claude"   { return [bool](Get-Command claude -ErrorAction SilentlyContinue) -or (Test-Path "$h\.claude") }
        "cursor"   { return (Test-Path "$h\.cursor") -or [bool](Get-Command cursor -ErrorAction SilentlyContinue) }
        "codex"    { return [bool](Get-Command codex -ErrorAction SilentlyContinue) -or (Test-Path "$h\.codex") }
        "copilot"  { return [bool](Get-Command copilot -ErrorAction SilentlyContinue) -or (Test-Path "$h\.copilot") }
        "gemini"   { return [bool](Get-Command gemini -ErrorAction SilentlyContinue) -or (Test-Path "$h\.gemini") }
        "windsurf" { return (Test-Path "$h\.codeium\windsurf") -or [bool](Get-Command windsurf -ErrorAction SilentlyContinue) }
        "vscode"   { return [bool](Get-Command code -ErrorAction SilentlyContinue) -or (Test-Path "$h\.vscode") }
        default    { return $false }
    }
}

# configure_mcp.py is stdlib-only: any Python 3 works, else uv's.
function Invoke-Configure {
    param([string[]]$ConfigureArgs)
    $script = Join-Path $RepoDir "scripts\configure_mcp.py"
    if (Get-Command python -ErrorAction SilentlyContinue) {
        & python $script @ConfigureArgs
    } elseif (Get-Command uv -ErrorAction SilentlyContinue) {
        & uv run --no-project python $script @ConfigureArgs
    } else {
        Die "Needs Python 3 (or uv) to write the client configs."
    }
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

# ---- 1. choose clients ------------------------------------------------------
$Selected = @()
if ($Clients.Count -gt 0) {
    foreach ($c in $Clients) {
        if ($c -eq "claude-desktop") { Die "Claude Desktop: add $DefaultUrl under Settings -> Connectors -> Add custom connector." }
        if ($AllClients -notcontains $c) { Die "Unknown client '$c'. Choose from: $($AllClients -join ', ')" }
        $Selected += $c
    }
} else {
    Write-Step "Detecting MCP-capable clients"
    $Detected = @($AllClients | Where-Object { Test-ClientPresent $_ })
    if ($Detected.Count -eq 0) { Die "None detected. Name one: .\scripts\install.ps1 <$($AllClients -join '|')>" }
    for ($i = 0; $i -lt $Detected.Count; $i++) {
        Write-Host ("    {0}) {1}" -f ($i + 1), (Get-ClientLabel $Detected[$i]))
    }
    Write-Info "Pick space-separated numbers, or 'a' for all."
    $answer = Read-Host "  select"
    foreach ($tok in ($answer -split '\s+' | Where-Object { $_ })) {
        if ($tok -match '^(a|all)$') { $Selected = $Detected; continue }
        $n = 0
        if ([int]::TryParse($tok, [ref]$n) -and $n -ge 1 -and $n -le $Detected.Count) {
            $Selected += $Detected[$n - 1]
        } else {
            Write-Warn "Ignoring '$tok'."
        }
    }
    $Selected = @($Selected | Select-Object -Unique)
}
if ($Selected.Count -eq 0) { Die "Nothing selected." }

# ---- 2. server and sign-in --------------------------------------------------
Write-Step "Server"
$Url = $env:APPKNOX_MCP_URL
if (-not $Url) {
    Write-Info "Press Enter for $DefaultUrl (dedicated instances: your instance's /mcp URL)."
    $Url = Read-Host "  URL"
    if (-not $Url) { $Url = $DefaultUrl }
}
$Url = $Url.TrimEnd("/")
if (-not $Url.StartsWith("https://")) { Die "The server URL must start with https://" }
# The hosted server gets the plugin and skill from this GitHub repo; any other
# instance (staging, dedicated) hands out its own, set up to connect to it.
if ($Url -eq $DefaultUrl) {
    $Marketplace = $GithubRepo
    $SkillSource = $GithubRepo
} else {
    $Marketplace = "$Url/plugin/marketplace.json"
    $SkillSource = "$Url/skill/SKILL.md"
}

Write-Step "Sign-in"
if ($env:APPKNOX_ACCESS_TOKEN) {
    Write-Info "APPKNOX_ACCESS_TOKEN is set in your environment: using it as the service-account key."
    Write-Info "(Remove it and re-run to sign in with an Appknox account instead.)"
} else {
    Write-Info "1) Appknox account - log in in the browser the first time (default)"
    Write-Info "2) Service account - paste its key now; no browser (CI, shared agents)"
    $choice = Read-Host "  choice [1]"
    if ($choice -eq "2") {
        Write-Info "Access Key ID and Secret from Organization Settings -> Service Account,"
        Write-Info "as <Access Key ID>:<Secret> (input hidden)."
        $secure = Read-Host "  key" -AsSecureString
        $bstr = [System.Runtime.InteropServices.Marshal]::SecureStringToBSTR($secure)
        try {
            $env:APPKNOX_ACCESS_TOKEN = [System.Runtime.InteropServices.Marshal]::PtrToStringAuto($bstr)
        } finally {
            [System.Runtime.InteropServices.Marshal]::ZeroFreeBSTR($bstr)
        }
        if (-not $env:APPKNOX_ACCESS_TOKEN) { Die "No key entered." }
    }
}
if ($env:APPKNOX_ACCESS_TOKEN) { Write-Info "Using the service account (saved in each agent's config)." }

# ---- 3. write each client's config ------------------------------------------
# VS Code's config is per project; keep a saved key out of git.
function Add-Gitignored($entry) {
    if (-not $env:APPKNOX_ACCESS_TOKEN -or -not (Test-Path (Join-Path $PWD ".git"))) { return }
    $gi = Join-Path $PWD ".gitignore"
    if (-not (Test-Path $gi) -or -not (Select-String -Path $gi -Pattern "^$([regex]::Escape($entry))$" -Quiet)) {
        Add-Content -Path $gi -Value $entry
        Write-Info "+ Added '$entry' to .gitignore (holds your key)"
    }
}

# The server hands out the plugin: the server itself, slash commands, the
# fixer agent and the workflow skill. A service-account key goes in a separate
# `claude mcp add` entry, which Claude Code uses instead of the plugin's copy.
function Install-Claude {
    if ($env:APPKNOX_ACCESS_TOKEN) {
        Invoke-Configure @("--client", "claude", "--remote", $Url, "--cwd", "$PWD")
    }
    # Before 1.2.0 the marketplace was named "appknox" (appknox@appknox).
    claude plugin uninstall appknox@appknox -y 2>&1 | Out-Null
    claude plugin marketplace remove appknox 2>&1 | Out-Null
    claude plugin marketplace add $Marketplace --scope user | Out-Null
    if ($LASTEXITCODE -ne 0) { Die "claude plugin marketplace add failed." }
    claude plugin install appknox@mcp --scope user | Out-Null
    if ($LASTEXITCODE -ne 0) { Die "claude plugin install failed." }
    Write-Info "+ Installed the appknox plugin (server, slash commands, fixer agent, skill)"
    if (-not $env:APPKNOX_ACCESS_TOKEN) { Write-Info "-> Then in Claude Code: /mcp -> plugin:appknox:mcp -> Authenticate." }
}

foreach ($client in $Selected) {
    Write-Step (Get-ClientLabel $client)
    switch ($client) {
        "claude" { Install-Claude }
        "vscode" {
            Invoke-Configure @("--client", "vscode", "--remote", $Url, "--cwd", "$PWD")
            Add-Gitignored ".vscode/mcp.json"
        }
        default { Invoke-Configure @("--client", $client, "--remote", $Url, "--cwd", "$PWD") }
    }
}

# ---- 4. the workflow skill (agents other than Claude Code) ------------------
# Claude Code's plugin already carries the skill; the others get it from the
# skills CLI (skills.sh). Names are the skills CLI's agent ids.
$SkillAgentIds = @{
    cursor = "cursor"; codex = "codex"; copilot = "github-copilot"
    vscode = "github-copilot"; gemini = "gemini-cli"; windsurf = "windsurf"
}
$SkillAgents = @($Selected | ForEach-Object { $SkillAgentIds[$_] } | Where-Object { $_ } | Select-Object -Unique)
if ($SkillAgents.Count -gt 0) {
    $SkillArgs = @("-y", "skills", "add", $SkillSource, "--skill", "appknox-knoxiq", "-g", "-y")
    foreach ($a in $SkillAgents) { $SkillArgs += @("-a", $a) }
    Write-Step "Workflow skill"
    if (-not (Get-Command npx -ErrorAction SilentlyContinue)) {
        Write-Info "Needs Node.js. Later: npx skills add $SkillSource --skill appknox-knoxiq -g"
    } else {
        Write-Info "Triage, fix, PoC check and re-scan, for: $($SkillAgents -join ' ')"
        $yn = Read-Host "  install it? [Y/n]"
        if ($yn -match '^(n|no)$') {
            Write-Info "Skipped. Later: npx skills add $SkillSource --skill appknox-knoxiq -g"
        } else {
            & npx @SkillArgs *> $null
            if ($LASTEXITCODE -eq 0) {
                Write-Info "+ Installed the appknox-knoxiq skill (update: npx skills update appknox-knoxiq -g)"
            } else {
                Write-Warn "Skill install failed. Run it yourself: npx $($SkillArgs -join ' ')"
            }
        }
    }
}

# ---- 5. done ----------------------------------------------------------------
Write-Step "Done"
Write-Info "Restart the agent(s) so they load the server."
Write-Info "To remove: .\scripts\uninstall.ps1 <client>"
