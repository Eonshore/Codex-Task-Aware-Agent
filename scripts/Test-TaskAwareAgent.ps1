[CmdletBinding()]
param(
    [string]$CodexHome = $(
        if ($env:CODEX_HOME) { $env:CODEX_HOME }
        else { Join-Path $HOME '.codex' }
    ),
    [switch]$SkipRuntime,
    [switch]$ConfigOnlyRuntime
)

$ErrorActionPreference = 'Stop'
$failures = [System.Collections.Generic.List[string]]::new()

function Assert-FileContains {
    param(
        [Parameter(Mandatory)][string]$Path,
        [Parameter(Mandatory)][string[]]$Patterns
    )

    if (-not (Test-Path -LiteralPath $Path)) {
        $failures.Add("Missing file: $Path")
        return
    }

    $content = Get-Content -Raw -LiteralPath $Path
    foreach ($pattern in $Patterns) {
        if ($content -notmatch $pattern) {
            $failures.Add("Missing pattern '$pattern' in $Path")
        }
    }
}

function Assert-FileAbsent {
    param([Parameter(Mandatory)][string]$Path)

    if (Test-Path -LiteralPath $Path) {
        $failures.Add("Unexpected retired file: $Path")
    }
}

$configPath = Join-Path $CodexHome 'config.toml'
$agentsMdPath = Join-Path $CodexHome 'AGENTS.md'
$agentsPath = Join-Path $CodexHome 'agents'

Assert-FileContains -Path $configPath -Patterns @(
    '(?m)^[ \t]*\[agents\][ \t]*(?:#[^\r\n]*)?\r?$',
    '(?m)^enabled\s*=\s*true\s*$',
    '(?m)^max_concurrent_threads_per_session\s*=\s*3\s*$'
)

$root = Split-Path -Parent $PSScriptRoot
$policy = Get-Content -Raw -LiteralPath (Join-Path $root 'task-aware/skills/route/references/routing.md')
$content = if (Test-Path -LiteralPath $agentsMdPath) { Get-Content -Raw -LiteralPath $agentsMdPath } else { '' }
$blocks = [regex]::Matches([string]$content, '(?ms)^<!-- BEGIN CODEX TASK-AWARE AGENT -->\r?$.*?^<!-- END CODEX TASK-AWARE AGENT -->\r?$')
$markers = [regex]::Matches([string]$content, '(?m)^<!-- (?:BEGIN|END) CODEX TASK-AWARE AGENT -->\r?$')
if ($markers.Count -ne 2 -or $blocks.Count -ne 1 -or $blocks[0].Value.TrimEnd().Replace("`r`n", "`n") -cne $policy.TrimEnd().Replace("`r`n", "`n")) {
    $failures.Add('Installed routing policy differs from the packaged policy.')
}
foreach ($source in Get-ChildItem -LiteralPath (Join-Path $root 'agents') -Filter '*.toml') {
    $installed = Join-Path $agentsPath $source.Name
    if (-not (Test-Path -LiteralPath $installed -PathType Leaf) -or
        (Get-FileHash -LiteralPath $installed).Hash -ne (Get-FileHash -LiteralPath $source.FullName).Hash) {
        $failures.Add("Missing or modified role: $($source.Name)")
    }
}
Assert-FileAbsent -Path (Join-Path $agentsPath 'luna-task-high.toml')
Assert-FileAbsent -Path (Join-Path $agentsPath 'luna-task-medium.toml')
Assert-FileAbsent -Path (Join-Path $agentsPath 'astra-architect.toml')
Assert-FileAbsent -Path (Join-Path $agentsPath 'astra-architect-max.toml')
Assert-FileAbsent -Path (Join-Path $agentsPath 'sol-admin-max.toml')
Assert-FileAbsent -Path (Join-Path $agentsPath 'terra-worker-high.toml')
Assert-FileAbsent -Path (Join-Path $agentsPath 'luna-task-max.toml')
Assert-FileAbsent -Path (Join-Path $agentsPath 'terra-worker-max.toml')
Assert-FileAbsent -Path (Join-Path $agentsPath 'sol-specialist.toml')
Assert-FileAbsent -Path (Join-Path $agentsPath 'sol-specialist-max.toml')

if ($failures.Count -gt 0) {
    $failures | ForEach-Object { Write-Error $_ }
    exit 1
}

$codex = Get-Command codex -ErrorAction SilentlyContinue
if ($codex -and -not $SkipRuntime) {
    $previousCodexHome = $env:CODEX_HOME
    try {
        $env:CODEX_HOME = [IO.Path]::GetFullPath($CodexHome)
        if ($ConfigOnlyRuntime) {
            $doctorOutput = (& $codex.Source --strict-config doctor --json --no-color | Out-String)
            $doctorExitCode = $LASTEXITCODE
            try {
                $doctorReport = $doctorOutput | ConvertFrom-Json -Depth 20
            }
            catch {
                throw "codex doctor did not return valid JSON for CODEX_HOME=$($env:CODEX_HOME): $($doctorOutput.Trim())"
            }

            $configCheck = $doctorReport.checks.'config.load'
            if (-not $configCheck -or $configCheck.status -ne 'ok') {
                throw "Codex strict config load failed for CODEX_HOME=$($env:CODEX_HOME) (doctor exit $doctorExitCode)."
            }
            Write-Host "Codex strict config load passed for CODEX_HOME=$($env:CODEX_HOME)."
        }
        else {
            & $codex.Source --strict-config doctor --summary --no-color --ascii
            if ($LASTEXITCODE -ne 0) {
                throw "codex doctor failed with exit code $LASTEXITCODE for CODEX_HOME=$($env:CODEX_HOME)"
            }
        }
    }
    finally {
        if ($null -eq $previousCodexHome) {
            Remove-Item Env:CODEX_HOME -ErrorAction SilentlyContinue
        }
        else {
            $env:CODEX_HOME = $previousCodexHome
        }
    }
}
elseif (-not $codex -and -not $SkipRuntime) {
    Write-Warning 'codex was not found; file validation passed but runtime validation was skipped.'
}

$global:LASTEXITCODE = 0
Write-Host 'Task-Aware Agent validation passed.'
