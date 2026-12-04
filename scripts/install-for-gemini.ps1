#Requires -Version 5.1
<#
.SYNOPSIS
  Link this checkout into Gemini / Antigravity as a directory junction.

.DESCRIPTION
  Creates a directory junction at ~/.gemini/config/plugins/z80-skills (or the
  supplied -GeminiPluginsDir / -PluginName) pointing at the canonical
  repository root so changes in this checkout take effect on the next session.
  By default, existing real directories are left untouched with a warning; pass
  -ReplaceCopy to replace an earlier static z80-skills copy (verified via
  gemini-extension.json) with a live junction.

.PARAMETER GeminiPluginsDir
  Plugins directory for Gemini / Antigravity. Default: $HOME/.gemini/config/plugins

.PARAMETER PluginName
  Plugin directory name inside GeminiPluginsDir. Default: z80-skills

.PARAMETER ReplaceCopy
  Replace a static z80-skills copy (containing gemini-extension.json) with a junction.

.EXAMPLE
  pwsh -File .\scripts\install-for-gemini.ps1
  pwsh -File .\scripts\install-for-gemini.ps1 -ReplaceCopy
#>
[CmdletBinding()]
param(
    [string]$GeminiPluginsDir = (Join-Path $HOME ".gemini\config\plugins"),
    [string]$PluginName = "z80-skills",
    [switch]$ReplaceCopy
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot "gemini-extension.json"))) {
    throw "Missing gemini-extension.json in repository root: $RepoRoot"
}
if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot "skills\route-z80\SKILL.md"))) {
    throw "Missing skills\route-z80\SKILL.md in repository root: $RepoRoot"
}

function Test-SamePath([string]$Left, [string]$Right) {
    $l = [System.IO.Path]::GetFullPath($Left).TrimEnd('\', '/')
    $r = [System.IO.Path]::GetFullPath($Right).TrimEnd('\', '/')
    return [string]::Equals($l, $r, [System.StringComparison]::OrdinalIgnoreCase)
}

Write-Host "==> z80-skills -> Gemini / Antigravity (junction)" -ForegroundColor Cyan
Write-Host "    repo:   $RepoRoot"
$Link = Join-Path $GeminiPluginsDir $PluginName
Write-Host "    plugin: $Link"

if (-not (Test-Path -LiteralPath $GeminiPluginsDir)) {
    New-Item -ItemType Directory -Path $GeminiPluginsDir -Force | Out-Null
}

if (Test-Path -LiteralPath $Link) {
    $item = Get-Item -LiteralPath $Link -Force
    $isReparse = [bool]($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)
    if ($isReparse) {
        $current = $item.Target
        if ($current -is [array]) { $current = $current[0] }
        if ($current -and (Test-SamePath $current $RepoRoot)) {
            Write-Host "    ok:       $Link"
            Write-Host "==> done. Open a new session to reload the plugin." -ForegroundColor Cyan
            return
        }
        cmd.exe /c "rmdir `"$Link`"" | Out-Null
        if (Test-Path -LiteralPath $Link) { throw "Failed to unlink stale junction: $Link" }
        Write-Host "    relinked: $Link (was $current)"
    }
    else {
        if (Test-SamePath $Link $RepoRoot) {
            throw "Refusing to replace the canonical repository itself: $Link"
        }
        if (-not $ReplaceCopy) {
            Write-Warning "Real directory in the way, not touched: $Link (pass -ReplaceCopy to replace a static z80-skills copy)"
            return
        }
        if (-not (Test-Path -LiteralPath (Join-Path $Link "gemini-extension.json"))) {
            throw "Refusing to replace directory without gemini-extension.json: $Link"
        }
        Remove-Item -LiteralPath $Link -Recurse -Force
        Write-Host "    removed:  $Link (static copy)"
    }
}

New-Item -ItemType Junction -Path $Link -Target $RepoRoot | Out-Null
Write-Host "    linked:   $Link -> $RepoRoot"
Write-Host "==> done. Open a new session to reload the plugin." -ForegroundColor Cyan
