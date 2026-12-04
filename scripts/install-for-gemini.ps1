#Requires -Version 5.1
<#
.SYNOPSIS
  Register this checkout with Gemini / Antigravity via plugins.json.

.DESCRIPTION
  Antigravity's Language Server skips Windows directory junctions under
  ~/.gemini/config/plugins, so registering via ~/.gemini/config/plugins.json
  keeps this repository live without copying files: any git pull or local
  change takes effect on the next session. Existing entries and inherits in
  plugins.json are preserved.

  If a Windows junction exists at ~/.gemini/config/plugins/<PluginName>, it is
  unlinked safely. Existing real directories there are left untouched with a
  warning unless -ReplaceCopy is passed (verified via gemini-extension.json or
  plugin.json before removal).

.PARAMETER GeminiConfigDir
  Gemini / Antigravity config directory. Default: $HOME/.gemini/config

.PARAMETER PluginName
  Legacy plugin directory name under GeminiConfigDir/plugins to clean up.
  Default: z80-skills

.PARAMETER ReplaceCopy
  Remove a legacy static copy at GeminiConfigDir/plugins/<PluginName>
  (containing gemini-extension.json or plugin.json).

.EXAMPLE
  pwsh -File .\scripts\install-for-gemini.ps1
  pwsh -File .\scripts\install-for-gemini.ps1 -ReplaceCopy
#>
[CmdletBinding()]
param(
    [string]$GeminiConfigDir = (Join-Path $HOME ".gemini\config"),
    [string]$PluginName = "z80-skills",
    [switch]$ReplaceCopy
)

Set-StrictMode -Version Latest
$ErrorActionPreference = "Stop"

$RepoRoot = (Resolve-Path (Join-Path $PSScriptRoot "..")).Path
if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot "plugin.json"))) {
    throw "Missing plugin.json in repository root: $RepoRoot"
}
if (-not (Test-Path -LiteralPath (Join-Path $RepoRoot "skills\route-z80\SKILL.md"))) {
    throw "Missing skills\route-z80\SKILL.md in repository root: $RepoRoot"
}

function Test-SamePath([string]$Left, [string]$Right) {
    $l = [System.IO.Path]::GetFullPath($Left).TrimEnd('\', '/')
    $r = [System.IO.Path]::GetFullPath($Right).TrimEnd('\', '/')
    return [string]::Equals($l, $r, [System.StringComparison]::OrdinalIgnoreCase)
}

function Format-ForwardPath([string]$Path) {
    return $Path.Replace('\', '/').TrimEnd('/')
}

function ConvertTo-OrderedEntry([object]$Item) {
    $ordered = [ordered]@{}
    foreach ($prop in $Item.PSObject.Properties) {
        if ($prop.Name -in @("include_only", "exclude") -and $null -ne $prop.Value) {
            $ordered[$prop.Name] = [string[]]@($prop.Value | ForEach-Object { [string]$_ })
        }
        else {
            $ordered[$prop.Name] = $prop.Value
        }
    }
    return $ordered
}

$ParentDir = Format-ForwardPath (Split-Path -Parent $RepoRoot)
$RepoLeaf = Split-Path -Leaf $RepoRoot
$PluginsJsonPath = Join-Path $GeminiConfigDir "plugins.json"
$LegacyPluginPath = Join-Path (Join-Path $GeminiConfigDir "plugins") $PluginName

Write-Host "==> z80-skills -> Gemini / Antigravity (plugins.json)" -ForegroundColor Cyan
Write-Host "    repo:   $RepoRoot"
Write-Host "    config: $PluginsJsonPath"

if (-not (Test-Path -LiteralPath $GeminiConfigDir)) {
    New-Item -ItemType Directory -Path $GeminiConfigDir -Force | Out-Null
}

if (Test-Path -LiteralPath $LegacyPluginPath) {
    $item = Get-Item -LiteralPath $LegacyPluginPath -Force
    $isReparse = [bool]($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint)
    if ($isReparse) {
        cmd.exe /c "rmdir `"$LegacyPluginPath`"" | Out-Null
        if (Test-Path -LiteralPath $LegacyPluginPath) {
            throw "Failed to unlink Windows junction: $LegacyPluginPath"
        }
        Write-Host "    unlinked: $LegacyPluginPath (Windows junction skipped by Antigravity LS)"
    }
    else {
        if (Test-SamePath $LegacyPluginPath $RepoRoot) {
            throw "Refusing to remove the canonical repository itself: $LegacyPluginPath"
        }
        if (-not $ReplaceCopy) {
            Write-Warning "Real directory in the way, not touched: $LegacyPluginPath (pass -ReplaceCopy to remove a static $PluginName copy)"
        }
        else {
            $hasGeminiManifest = Test-Path -LiteralPath (Join-Path $LegacyPluginPath "gemini-extension.json")
            $hasPluginManifest = Test-Path -LiteralPath (Join-Path $LegacyPluginPath "plugin.json")
            if (-not ($hasGeminiManifest -or $hasPluginManifest)) {
                throw "Refusing to remove directory without gemini-extension.json or plugin.json: $LegacyPluginPath"
            }
            Remove-Item -LiteralPath $LegacyPluginPath -Recurse -Force
            Write-Host "    removed:  $LegacyPluginPath (static copy)"
        }
    }
}

$rawObj = $null
if (Test-Path -LiteralPath $PluginsJsonPath) {
    $rawText = [System.IO.File]::ReadAllText($PluginsJsonPath, [System.Text.Encoding]::UTF8).Trim()
    if ($rawText.Length -gt 0) {
        $rawObj = $rawText | ConvertFrom-Json
    }
}

$entryList = New-Object System.Collections.Generic.List[object]
if ($null -ne $rawObj -and $null -ne $rawObj.PSObject.Properties["entries"] -and $null -ne $rawObj.entries) {
    foreach ($existing in @($rawObj.entries)) {
        $entryList.Add((ConvertTo-OrderedEntry $existing))
    }
}

$dirty = -not (Test-Path -LiteralPath $PluginsJsonPath)
$statusLine = ""
$matchedIndex = -1
$unfilteredMatch = $false

for ($i = 0; $i -lt $entryList.Count; $i++) {
    $entry = $entryList[$i]
    if (-not $entry.Contains("path") -or [string]::IsNullOrWhiteSpace([string]$entry["path"])) {
        continue
    }
    if (-not [string]::Equals((Format-ForwardPath ([string]$entry["path"])), $ParentDir, [System.StringComparison]::OrdinalIgnoreCase)) {
        continue
    }
    if ($entry.Contains("include_only")) {
        $matchedIndex = $i
        break
    }
    $excluded = $false
    if ($entry.Contains("exclude") -and $null -ne $entry["exclude"]) {
        foreach ($pattern in @($entry["exclude"])) {
            if ($RepoLeaf -match ("^(?:" + [string]$pattern + ")$")) {
                $excluded = $true
                break
            }
        }
    }
    if (-not $excluded) {
        $unfilteredMatch = $true
    }
}

if ($matchedIndex -ge 0) {
    $target = $entryList[$matchedIndex]
    $currentInclude = @($target["include_only"] | ForEach-Object { [string]$_ })
    $alreadyPresent = $false
    foreach ($itemName in $currentInclude) {
        if ([string]::Equals($itemName, $RepoLeaf, [System.StringComparison]::OrdinalIgnoreCase)) {
            $alreadyPresent = $true
            break
        }
    }
    if ($alreadyPresent) {
        $statusLine = "    ok:       $PluginsJsonPath ($RepoRoot)"
    }
    else {
        $target["include_only"] = [string[]]($currentInclude + @($RepoLeaf))
        $dirty = $true
        $statusLine = "    updated:  $PluginsJsonPath (+$RepoLeaf under $ParentDir)"
    }
}
elseif ($unfilteredMatch) {
    $statusLine = "    ok:       $PluginsJsonPath ($RepoRoot via parent entry)"
}
else {
    $newEntry = [ordered]@{
        path = $ParentDir
        include_only = [string[]]@($RepoLeaf)
    }
    $entryList.Add($newEntry)
    $dirty = $true
    $statusLine = "    registered: $PluginsJsonPath -> $RepoRoot"
}

if ($dirty) {
    $outputObj = [ordered]@{}
    if ($null -ne $rawObj) {
        foreach ($prop in $rawObj.PSObject.Properties) {
            if ($prop.Name -ne "entries") {
                $outputObj[$prop.Name] = $prop.Value
            }
        }
    }
    $outputObj["entries"] = @($entryList.ToArray())
    $jsonText = ($outputObj | ConvertTo-Json -Depth 10) + "`n"
    [System.IO.File]::WriteAllText($PluginsJsonPath, $jsonText, (New-Object System.Text.UTF8Encoding($false)))
}

Write-Host $statusLine
Write-Host "==> done. Open a new Gemini / Antigravity session to reload plugins." -ForegroundColor Cyan