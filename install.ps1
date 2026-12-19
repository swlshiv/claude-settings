# Start install.sh under Git Bash (Windows local sessions). install.sh is the one installer on every platform.
#
#   Run once from the clone: powershell -ExecutionPolicy Bypass -File .\install.ps1 [install.sh arguments]
#
# What it does (decision install-sh-stays-off-windows, migration step 4a):
#   1. asks git where Git Bash is: `git var GIT_SHELL_PATH` gives <Git>/usr/bin/sh.exe, and <Git>\bin\bash.exe is the bash
#      to run, so uname reports MINGW. When git names no Git Bash it exits 1 and runs nothing.
#   2. removes a git post-merge hook in the clone that carries the marker this script used to write. A hook without the
#      marker is not ours and stays.
#   3. runs the install.sh beside this file under that bash, with the arguments passed through, and exits with its code.
# It does no PATH work: install.sh writes the user PATH.
$ErrorActionPreference = 'Stop'

# Git's own answer, with the error preference off so a failing native call cannot throw; $null when git is missing or fails.
function Get-ThinGitOut {
    $ErrorActionPreference = 'Continue'
    try {
        $o = & git @args 2>$null
        if ($LASTEXITCODE -ne 0 -or -not $o) { return $null }
        return ([string]($o | Select-Object -First 1)).Trim()
    } catch { return $null }
}
# <Git>\bin\bash.exe from the sh.exe path that git var names (<Git>/usr/bin/sh.exe): up two folders from the folder that holds
# sh.exe. Never usr\bin\bash.exe (uname would not report MINGW), and never a bare bash (it can be the WSL launcher). $null
# when git names nothing or the file is not there.
function Get-ThinGitBash {
    $sh = Get-ThinGitOut var GIT_SHELL_PATH
    if (-not $sh) { return $null }
    try {
        $gitRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $sh))
        $bash = Join-Path (Join-Path $gitRoot 'bin') 'bash.exe'
        if (Test-Path -LiteralPath $bash -PathType Leaf) { return $bash }
    } catch { }
    return $null
}
# Removes a post-merge hook in the clone only when it carries the marker the old body wrote; any other hook stays. The
# hooks folder is the one git names for the clone (a linked checkout shares its main clone's), else <clone>\.git\hooks.
# A failed delete says so and the run goes on.
function Remove-ThinPostMergeHook([string]$CloneDir) {
    try {
        $common = Get-ThinGitOut -C $CloneDir rev-parse --git-common-dir
        if ($common) { $gitDir = if ([IO.Path]::IsPathRooted($common)) { $common } else { Join-Path $CloneDir $common } }
        else { $gitDir = Join-Path $CloneDir '.git' }
        $hookPath = Join-Path (Join-Path $gitDir 'hooks') 'post-merge'
        if (-not (Test-Path -LiteralPath $hookPath -PathType Leaf)) { return }
        $marker = '# claude-settings post-merge hook'
        if (-not ((Get-Content -Raw -LiteralPath $hookPath) -match [regex]::Escape($marker))) { return }
        Remove-Item -LiteralPath $hookPath -Force -ErrorAction Stop
        Write-Host "claude-settings: removed the post-merge hook at $hookPath"
    } catch {
        Write-Host "claude-settings: WARN: could not remove the post-merge hook: $($_.Exception.Message)"
    }
}

$ThinScript = $MyInvocation.MyCommand.Path
if (-not $ThinScript) {
    Write-Host 'claude-settings: ERROR: run install.ps1 as a file (powershell -File .\install.ps1), so it can find install.sh beside it.'
    exit 1
}
$ThinDir = Split-Path -Parent $ThinScript
$ThinBash = Get-ThinGitBash
if (-not $ThinBash) {
    Write-Host 'claude-settings: ERROR: Git Bash not found: `git var GIT_SHELL_PATH` named no Git for Windows shell. Install Git for Windows (https://git-scm.com/download/win), make sure git is on PATH, then run install.ps1 again.'
    exit 1
}
$ThinInstallSh = Join-Path $ThinDir 'install.sh'
if (-not (Test-Path -LiteralPath $ThinInstallSh -PathType Leaf)) {
    Write-Host "claude-settings: ERROR: $ThinDir has no install.sh."
    exit 1
}
Remove-ThinPostMergeHook $ThinDir
# Forward slashes: Git Bash reads a backslash in a path as an escape.
$ThinRc = 1
try {
    & $ThinBash ($ThinInstallSh -replace '\\', '/') @args
    $ThinRc = $LASTEXITCODE
} catch {
    Write-Host "claude-settings: ERROR: could not start $ThinBash`: $($_.Exception.Message)"
}
if ($null -eq $ThinRc) { $ThinRc = 1 }
exit $ThinRc
