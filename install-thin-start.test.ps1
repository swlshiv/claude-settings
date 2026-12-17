# Tests for the thin start of install.ps1 (decision install-sh-stays-off-windows, migration step 4a, session picks 2 and 3).
# The start asks git where Git Bash is, runs install.sh under it with the arguments passed through, does no PATH
# work, and removes a post-merge hook that install.ps1 wrote. Each case runs the whole install.ps1 as a child process,
# against a fixture of its own: a stub git, a stub bash.exe that records its argv, and a throwaway config dir.
# Nothing here reads or writes the real Git Bash, and the only registry key touched is a throwaway one.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\install-thin-start.test.ps1
#   pwsh -NoProfile -File ./install-thin-start.test.ps1
#
# Runs on Windows PowerShell 5.1 and pwsh 7 on Windows and on Linux. The recorder that stands in for bash.exe is
# compiled with Add-Type on Windows, which only Windows PowerShell 5.1 does, so pwsh on Windows prints SKIP for every
# case. The PATH check reads the registry, so it runs on Windows only. Prints one PASS, FAIL or SKIP line per check;
# exits 1 on any FAIL.
$ErrorActionPreference = 'Stop'

$Here    = Split-Path -Parent $MyInvocation.MyCommand.Path
$Source  = Join-Path $Here 'install.ps1'
$IsWin   = ($PSVersionTable.PSEdition -eq 'Desktop') -or [bool]$IsWindows
$PsHost  = (Get-Process -Id $PID).Path   # the child installs run under this host
$Marker  = '# claude-settings post-merge hook'
$CapMs   = 120000                        # a hang guard, far above one run
$Failed  = 0

function Check([string]$name, [bool]$ok) {
    if ($ok) { Write-Host "PASS: $name" } else { Write-Host "FAIL: $name"; $script:Failed++ }
}
function Skip([string]$name, [string]$why) { Write-Host "SKIP: $name ($why)" }
function Get-Norm([string]$p) { return ([string]$p -replace '\\', '/').TrimEnd('/') }
# The long form of an existing path. PowerShell expands an 8.3 short name (SHIVAM~1) in Get-Item, but a child that prints
# its own path keeps the long name, so both sides of a comparison go through this. A missing path comes back as given.
function Get-LongPath([string]$p) { if (Test-Path -LiteralPath $p) { return (Get-Item -LiteralPath $p).FullName }; return [string]$p }
function Write-Utf8([string]$Path, [string]$Text) {
    New-Item -ItemType Directory -Force -Path (Split-Path -Parent $Path) | Out-Null
    [IO.File]::WriteAllText($Path, $Text, (New-Object Text.UTF8Encoding $false))
}

# The interpreter for the run folder: the first of python3, python, py that runs. Get-Command alone is not enough: the
# Microsoft Store stub python3.exe is found on a PC with no Python, and it fails when it runs.
function Get-Python {
    foreach ($c in @('python3', 'python', 'py')) {
        if (-not (Get-Command $c -ErrorAction SilentlyContinue)) { continue }
        # A candidate that cannot launch throws here under $ErrorActionPreference = 'Stop'; the next one is tried.
        try {
            & $c -I -c 'pass' | Out-Null
            if ($LASTEXITCODE -eq 0) { return $c }
        } catch { continue }
    }
    return $null
}
$Py = Get-Python
if (-not $Py) { Write-Host 'FAIL: run folder: no python3, python or py runs on this PC'; exit 1 }

# The run folder (decision test-temp-standard): lint/_test_temp.py makes it under the repo's one temp root and sweeps
# the old run folders. Its python removes the folder when that python exits, so this script makes the folder again,
# and removes it at the end.
$RunDir = (& $Py -I -c 'import sys; sys.path.insert(0, sys.argv[1]); import _test_temp; print(_test_temp.run_folder())' (Join-Path $Here 'lint') | Select-Object -Last 1)
if (-not $RunDir) { Write-Host 'FAIL: run folder: lint/_test_temp.py made no run folder'; exit 1 }
New-Item -ItemType Directory -Force -Path $RunDir | Out-Null

# The recorder that stands in for Git Bash's bash.exe. It writes its argv, one argument a line, to argv.txt beside
# itself, then exits with the number in rc.txt beside itself, or 0 when that file is absent. A missing argv.txt means it
# never ran. Windows compiles it once with Add-Type; elsewhere it is a sh script. The recorder needs Windows PowerShell
# 5.1 to compile, so on pwsh for Windows no case can run.
$CanRecord = (-not $IsWin) -or ($PSVersionTable.PSEdition -eq 'Desktop')
$RecorderExe = Join-Path $RunDir 'recorder-bash.exe'
$RecorderSh  = "#!/bin/sh`nd=`$(dirname `"`$0`")`n: > `"`$d/argv.txt`"`nfor a in `"`$@`"; do printf '%s\n' `"`$a`" >> `"`$d/argv.txt`"; done`nrc=0`n[ -f `"`$d/rc.txt`" ] && rc=`$(cat `"`$d/rc.txt`")`nexit `"`$rc`"`n"
$GitSh       = "#!/bin/sh`nd=`$(dirname `"`$0`")`nif [ `"`$1 `$2`" = `"var GIT_SHELL_PATH`" ] && [ -f `"`$d/shell.txt`" ]; then cat `"`$d/shell.txt`"; exit 0; fi`nexit 1`n"
$GitCmd      = (@('@echo off',
                  'if "%~1 %~2"=="var GIT_SHELL_PATH" if exist "%~dp0shell.txt" (type "%~dp0shell.txt" & exit /b 0)',
                  'exit /b 1') -join "`r`n") + "`r`n"
if ($CanRecord -and $IsWin) {
    $csharp = @'
using System.IO;
using System.Text;
public static class ArgvRecorder {
    public static int Main(string[] args) {
        string dir = Path.GetDirectoryName(System.Reflection.Assembly.GetExecutingAssembly().Location);
        File.WriteAllLines(Path.Combine(dir, "argv.txt"), args, new UTF8Encoding(false));
        string rcFile = Path.Combine(dir, "rc.txt");
        int rc;
        if (File.Exists(rcFile)) { rc = int.Parse(File.ReadAllText(rcFile).Trim()); } else { rc = 0; }
        return rc;
    }
}
'@
    Add-Type -TypeDefinition $csharp -OutputAssembly $RecorderExe -OutputType ConsoleApplication
}

# The throwaway registry key that install.ps1 writes its PATH into, when it is told to (CLAUDE_SETTINGS_USER_ENV_KEY).
$TestEnvSub = 'Software\claude-settings-thin-' + [guid]::NewGuid().ToString('N')
if ($IsWin -and $CanRecord) { [Microsoft.Win32.Registry]::CurrentUser.CreateSubKey($TestEnvSub).Close() }

# New-Fixture NAME: one case's folders under the run folder, a copy of install.ps1 with the files its start reads, a
# stub git that answers `git var GIT_SHELL_PATH` only when shell.txt is there, and a stub bash.exe under the Git root.
# Returns the paths the cases read and write.
function New-Fixture([string]$Name) {
    $root    = Join-Path $RunDir $Name
    $gitRoot = Join-Path $root 'Git'
    $fx = @{
        Root    = $root
        Clone   = Join-Path $root 'clone'
        Cfg     = Join-Path $root 'claude'
        Home    = Join-Path $root 'home'
        GitDir  = Join-Path $root 'gitstub'
        GitRoot = $gitRoot
        Bin     = Join-Path $gitRoot 'bin'
        Sh      = Join-Path (Join-Path (Join-Path $gitRoot 'usr') 'bin') 'sh.exe'
    }
    $fx.Argv = Join-Path $fx.Bin 'argv.txt'
    $fx.Hook = Join-Path (Join-Path (Join-Path $fx.Clone '.git') 'hooks') 'post-merge'
    foreach ($d in @($fx.Clone, $fx.Cfg, $fx.Home, $fx.GitDir, $fx.Bin, (Split-Path -Parent $fx.Sh), (Split-Path -Parent $fx.Hook))) {
        New-Item -ItemType Directory -Force -Path $d | Out-Null
    }
    Copy-Item -LiteralPath $Source -Destination (Join-Path $fx.Clone 'install.ps1')
    Write-Utf8 (Join-Path $fx.Clone 'CLAUDE.md') "# thin start fixture`n"
    Write-Utf8 (Join-Path $fx.Clone 'settings.json') "{`"v`":1}`n"
    Write-Utf8 (Join-Path $fx.Clone 'landed-dirs.txt') "agents`n"
    Write-Utf8 (Join-Path (Join-Path $fx.Clone 'agents') 'builder.md') "# builder agent, copied in copy mode`n"
    Write-Utf8 (Join-Path $fx.Clone 'install.sh') "# placeholder: the recorder stands in for bash, so this file is never run`n"
    Write-Utf8 $fx.Sh ''
    if ($IsWin) {
        Copy-Item -LiteralPath $RecorderExe -Destination (Join-Path $fx.Bin 'bash.exe')
        Write-Utf8 (Join-Path $fx.GitDir 'git.cmd') $GitCmd
    } else {
        Write-Utf8 (Join-Path $fx.Bin 'bash.exe') $RecorderSh
        Write-Utf8 (Join-Path $fx.GitDir 'git') $GitSh
        & chmod 755 (Join-Path $fx.Bin 'bash.exe') (Join-Path $fx.GitDir 'git')
    }
    return $fx
}

# Git names Git Bash: the stub git prints this path for `git var GIT_SHELL_PATH`.
function Set-GitShell($fx) { Write-Utf8 (Join-Path $fx.GitDir 'shell.txt') ((Get-Norm $fx.Sh) + "`n") }

# The argv the recorder wrote, one string a line, as an array; $null when bash.exe never ran.
function Read-Argv($fx) {
    if (-not (Test-Path -LiteralPath $fx.Argv)) { return $null }
    return ,@(Get-Content -LiteralPath $fx.Argv)
}

# Invoke-Start FX ARGS: runs the fixture's install.ps1 as a child under this host. The stub git folder goes first on
# PATH, and CLAUDE_CONFIG_DIR, the throwaway PATH key and the home folder point into the fixture. The caller's
# variables come back afterwards. Returns the exit code, or -1 when the child is still running at the cap.
$Forwarded = @('CLAUDE_CONFIG_DIR', 'CLAUDE_SETTINGS_USER_ENV_KEY', 'CLAUDE_SETTINGS_FORCE_COPY', 'CLAUDE_SETTINGS_REF',
               'CLAUDE_SETTINGS_LOCK_TOKEN', 'CLAUDE_SETTINGS_LOCK_WAIT', 'USERPROFILE', 'HOME', 'PATH')
function Invoke-Start($fx, [string[]]$StartArgs, [bool]$CopyMode = $false) {
    $saved = @{}
    foreach ($n in $Forwarded) { $saved[$n] = [Environment]::GetEnvironmentVariable($n) }
    try {
        foreach ($n in 'CLAUDE_SETTINGS_FORCE_COPY', 'CLAUDE_SETTINGS_REF', 'CLAUDE_SETTINGS_LOCK_TOKEN', 'CLAUDE_SETTINGS_LOCK_WAIT') {
            [Environment]::SetEnvironmentVariable($n, $null)
        }
        if ($CopyMode) { [Environment]::SetEnvironmentVariable('CLAUDE_SETTINGS_FORCE_COPY', '1') }
        [Environment]::SetEnvironmentVariable('CLAUDE_CONFIG_DIR', $fx.Cfg)
        [Environment]::SetEnvironmentVariable('USERPROFILE', $fx.Home)
        [Environment]::SetEnvironmentVariable('HOME', $fx.Home)
        [Environment]::SetEnvironmentVariable('PATH', $fx.GitDir + [IO.Path]::PathSeparator + $saved['PATH'])
        if ($IsWin) { [Environment]::SetEnvironmentVariable('CLAUDE_SETTINGS_USER_ENV_KEY', "HKCU:\$TestEnvSub") }
        $argLine = "-NoProfile -ExecutionPolicy Bypass -File `"$(Join-Path $fx.Clone 'install.ps1')`""
        foreach ($a in $StartArgs) { $argLine += " `"$a`"" }
        $p = Start-Process -FilePath $PsHost -ArgumentList $argLine -WorkingDirectory $fx.Clone -NoNewWindow -PassThru `
            -RedirectStandardOutput (Join-Path $fx.Root 'child.out') -RedirectStandardError (Join-Path $fx.Root 'child.err')
        # Windows PowerShell 5.1 reads ExitCode as null after WaitForExit(ms) unless the Handle was read before the wait.
        $null = $p.Handle
        if (-not $p.WaitForExit($CapMs)) { $p.Kill(); return -1 }
        return $p.ExitCode
    } finally {
        foreach ($n in $Forwarded) { [Environment]::SetEnvironmentVariable($n, $saved[$n]) }
    }
}

# The user Path the registry holds for real, read only, so a case can show the start left it alone.
function Get-RealUserPath {
    if (-not $IsWin) { return $null }
    return (Get-ItemProperty -LiteralPath 'HKCU:\Environment' -Name Path -ErrorAction SilentlyContinue).Path
}

try {

if (-not $CanRecord) {
    Skip 'all cases' 'pwsh on Windows cannot compile the bash.exe recorder; run under Windows PowerShell 5.1'
} else {

# ---- start1: git names Git Bash, so the start runs <Git>\bin\bash.exe with install.sh and the arguments, and exits with its code
$fx = New-Fixture 'start1'
Set-GitShell $fx
Write-Utf8 (Join-Path $fx.Bin 'rc.txt') "7`n"
$rc   = Invoke-Start $fx @('--cloud', 'beta')
$argv = Read-Argv $fx
Check 'start1: the start runs bash.exe under the Git root that git var names (the recorder ran)' ($null -ne $argv)
if ($null -ne $argv) {
    $wantSh = Get-Norm (Get-LongPath (Join-Path $fx.Clone 'install.sh'))
    Check 'start1: the first argument names the clone''s install.sh, by full path or by its name run in the clone' (((Get-Norm (Get-LongPath $argv[0])) -eq $wantSh) -or ($argv[0] -ieq 'install.sh'))
    Check 'start1: the arguments after install.sh pass through in order' (($argv.Count -eq 3) -and ($argv[1] -eq '--cloud') -and ($argv[2] -eq 'beta'))
}
Check 'start1: the exit code is the recorder''s exit code, 7' ($rc -eq 7)

# ---- start2: the start does no PATH work: the throwaway key and the real user Path are left as they were -------------
$fx = New-Fixture 'start2'
Set-GitShell $fx
$realBefore = Get-RealUserPath
$rc   = Invoke-Start $fx @()
$argv = Read-Argv $fx
if (-not $IsWin) {
    Skip 'start2: the start writes no user PATH' 'the PATH is a Windows registry value'
} else {
    $keyPath = Get-ItemProperty -LiteralPath "HKCU:\$TestEnvSub" -Name Path -ErrorAction SilentlyContinue
    Check 'start2: the throwaway key that install.ps1 writes its PATH into holds no Path value' ($null -eq $keyPath)
    Check 'start2: the real user Path in HKCU\Environment is unchanged' (([string](Get-RealUserPath)) -ceq ([string]$realBefore))
}

# ---- start3: git names no Git Bash, so the start exits non-zero and runs nothing --------------------------------------
$fx = New-Fixture 'start3'
$rc = Invoke-Start $fx @()
Check 'start3: the start finishes within the cap' ($rc -ne -1)
Check 'start3: the start exits non-zero when git var names no Git Bash' (($rc -ne 0) -and ($rc -ne -1))
Check 'start3: no bash.exe runs' ($null -eq (Read-Argv $fx))
Check 'start3: the config dir gets nothing written' (@(Get-ChildItem -LiteralPath $fx.Cfg -Force).Count -eq 0)

# ---- hook4: a post-merge hook that carries the install.ps1 marker is removed by the start, in copy mode too ----------
# Copy mode is the case the old body wrote the marked hook in, so the old body leaves a marked hook there and this goes red.
$fx = New-Fixture 'hook4'
Set-GitShell $fx
Write-Utf8 $fx.Hook ("#!/bin/sh`n$Marker`nexit 0`n")
$rc = Invoke-Start $fx @() -CopyMode $true
Check 'hook4: the post-merge hook that carries the install.ps1 marker is removed, with copy mode forced' (-not (Test-Path -LiteralPath $fx.Hook))

# ---- hook5: a post-merge hook without the marker is someone else's and stays, byte for byte --------------------------
$fx = New-Fixture 'hook5'
Set-GitShell $fx
$own = "#!/bin/sh`necho mine`n"
Write-Utf8 $fx.Hook $own
$rc = Invoke-Start $fx @()
Check 'hook5: a post-merge hook without the install.ps1 marker is still there' (Test-Path -LiteralPath $fx.Hook)
Check 'hook5: and its bytes are unchanged' ((Test-Path -LiteralPath $fx.Hook) -and ([IO.File]::ReadAllText($fx.Hook) -ceq $own))

# ---- hook6: a marked post-merge hook that the start cannot delete stays; the start prints one WARN line and runs install.sh
# Windows will not delete a file another handle holds without FILE_SHARE_DELETE. This handle shares read only, so the start can
# still read the hook to find its marker, and its delete fails. A failed delete prints one WARN line and the run goes on.
if ($IsWin -and $CanRecord) {
    $fx = New-Fixture 'hook6'
    Set-GitShell $fx
    Write-Utf8 $fx.Hook ("#!/bin/sh`n$Marker`nexit 0`n")
    $held = [IO.File]::Open($fx.Hook, [IO.FileMode]::Open, [IO.FileAccess]::Read, [IO.FileShare]::Read)
    try { $rc = Invoke-Start $fx @('--cloud', 'beta') } finally { $held.Close() }
    $childOut = Get-Content -Raw -LiteralPath (Join-Path $fx.Root 'child.out')
    Check 'hook6: a marked post-merge hook that cannot be deleted is still there' (Test-Path -LiteralPath $fx.Hook)
    Check 'hook6: the start prints one WARN line that names the failed delete' (@([regex]::Matches([string]$childOut, 'WARN: could not remove the post-merge hook')).Count -eq 1)
    Check 'hook6: the run goes on: the start exits 0' ($rc -eq 0)
    Check 'hook6: and Git Bash runs install.sh with the arguments' ($null -ne (Read-Argv $fx))
} else {
    Skip 'hook6: a failed post-merge hook delete' 'needs Windows PowerShell 5.1 on Windows, where a held file cannot be deleted'
}

}

} finally {
    if ($IsWin -and $CanRecord) { try { [Microsoft.Win32.Registry]::CurrentUser.DeleteSubKeyTree($TestEnvSub, $false) } catch { } }
    Remove-Item -LiteralPath $RunDir -Recurse -Force -ErrorAction SilentlyContinue
}

if ($Failed -gt 0) { Write-Host "$Failed check(s) FAILED"; exit 1 }
Write-Host 'all checks passed'
exit 0
