# Tests for the CLAUDE.md pointer block of install.ps1. Runs on PowerShell 5.1 and 7.
#
#   pwsh -NoProfile -File .\install.test.ps1
#
# Loads only single functions from install.ps1 (Write-Pointer and its Log helper, Join-BinPath, Set-UserBinPath,
# New-Link), so the rest of the installer never touches this machine. No case runs the whole install.ps1: those
# retired to the bash suite (decision install-sh-stays-off-windows, pick 4). Prints one line per case; exits 1 on any failure.
$ErrorActionPreference = 'Stop'

$Here   = Split-Path -Parent $MyInvocation.MyCommand.Path
$Source = Get-Content -Raw (Join-Path $Here 'install.ps1')
$Ast    = [System.Management.Automation.Language.Parser]::ParseInput($Source, [ref]$null, [ref]$null)
foreach ($name in @('Log', 'Write-Pointer')) {
    $fn = $Ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq $name }, $false) | Select-Object -First 1
    if (-not $fn) { Write-Host "FAIL: install.ps1 has no function $name"; exit 1 }
    Invoke-Expression $fn.Extent.Text
}
function Log([string]$msg) { }   # quiet during the tests

$Failed = 0
function Check([string]$name, [bool]$ok) {
    if ($ok) { Write-Host "PASS: $name" } else { Write-Host "FAIL: $name"; $script:Failed++ }
}

$Tmp = Join-Path ([IO.Path]::GetTempPath()) ("claude-settings-test-" + [guid]::NewGuid().ToString('N'))
$RepoDir   = Join-Path $Tmp 'clone'
$ClaudeDir = Join-Path $Tmp 'claude'
New-Item -ItemType Directory -Force -Path $RepoDir, $ClaudeDir | Out-Null
$TargetMd = Join-Path $ClaudeDir 'CLAUDE.md'
$Pointer  = '@' + (($RepoDir -replace '\\', '/').TrimEnd('/')) + '/CLAUDE.md'

try {
    # (a) fresh write: first byte is '@', no BOM
    Write-Pointer -RepoDir $RepoDir -ClaudeDir $ClaudeDir
    $bytes = [IO.File]::ReadAllBytes($TargetMd)
    Check "fresh write starts with 0x40 '@' (no BOM)" ($bytes.Length -gt 0 -and $bytes[0] -eq 0x40)
    Check "fresh write holds the pointer text" ([IO.File]::ReadAllText($TargetMd) -eq $Pointer)

    # (b) rerun over an identical pointer: no backup
    Write-Pointer -RepoDir $RepoDir -ClaudeDir $ClaudeDir
    Check "rerun over identical pointer makes no .bak" (-not (Get-ChildItem $ClaudeDir -Filter 'CLAUDE.md.bak.*'))

    # (c) rerun over a BOM-prefixed pointer (written by the old installer): no backup, BOM removed
    [IO.File]::WriteAllText($TargetMd, $Pointer, [Text.UTF8Encoding]::new($true))
    if ([IO.File]::ReadAllBytes($TargetMd)[0] -ne 0xEF) { Write-Host "FAIL: fixture did not get a BOM"; exit 1 }
    Write-Pointer -RepoDir $RepoDir -ClaudeDir $ClaudeDir
    Check "rerun over BOM-prefixed pointer makes no .bak" (-not (Get-ChildItem $ClaudeDir -Filter 'CLAUDE.md.bak.*'))
    Check "rerun over BOM-prefixed pointer rewrites without BOM" ([IO.File]::ReadAllBytes($TargetMd)[0] -eq 0x40)

    # (d) a different existing file is still backed up
    [IO.File]::WriteAllText($TargetMd, "# my own notes`n", [Text.UTF8Encoding]::new($false))
    Write-Pointer -RepoDir $RepoDir -ClaudeDir $ClaudeDir
    Check "different existing CLAUDE.md is backed up" ([bool](Get-ChildItem $ClaudeDir -Filter 'CLAUDE.md.bak.*'))
} finally {
    Remove-Item -Recurse -Force $Tmp -ErrorAction SilentlyContinue
}


# Windows PowerShell 5.1 (Desktop) or pwsh on Windows. Off Windows, $IsWindows is $false.
$IsWin  = ($PSVersionTable.PSEdition -eq 'Desktop') -or [bool]$IsWindows
if (-not $env:USERPROFILE) { $env:USERPROFILE = $HOME }   # the pure Join-BinPath cases expand %USERPROFILE%

if ($IsWin) {
# ---- linkfallback1: a refused New-Item link falls back to mklink, and the link is made, not a copy ----
# On Windows PowerShell 5.1 without elevation, New-Item -ItemType SymbolicLink throws
# UnauthorizedAccessException (FullyQualifiedErrorId
# NewItemSymbolicLinkElevationRequired), and `cmd /c mklink` makes a SymbolicLink. This case needs
# no admin and no product seam. It loads New-Link from install.ps1 and shadows New-Item in this
# process, so the link call is refused every time, as it is for an account without the symlink
# right. Every other New-Item call still reaches the cmdlet. Install-File copies only when New-Link
# throws, so a link here is the link path. New-Link is the one home for every symlink try.
# Without the mklink fallback, New-Link throws on the refused call, so Install-File would copy. A probe
# skips the case when mklink cannot make a symlink on this account; that is unknown, never red.
$LfTmp  = Join-Path ([IO.Path]::GetTempPath()) ("claude-settings-linkfallback-" + [guid]::NewGuid().ToString('N'))
$lfDDst = Join-Path $LfTmp 'dest-dir'
$lfPrevForce = $env:CLAUDE_SETTINGS_FORCE_COPY
New-Item -ItemType Directory -Force -Path $LfTmp | Out-Null
try {
    $lfProbeT = Join-Path $LfTmp 'probe-target.txt'
    $lfProbeL = Join-Path $LfTmp 'probe-link.txt'
    Set-Content -Path $lfProbeT -Value 'p' -Encoding utf8
    cmd /c mklink "$lfProbeL" "$lfProbeT" | Out-Null
    $lfMkExit = $LASTEXITCODE
    $lfProbeI = Get-Item -LiteralPath $lfProbeL -Force -ErrorAction SilentlyContinue
    $lfProbeOk = ($lfMkExit -eq 0) -and [bool]$lfProbeI -and ($lfProbeI.LinkType -eq 'SymbolicLink')

    if (-not $lfProbeOk) {
        Write-Host "SKIP: linkfallback1: mklink cannot make a symlink on this account (needs Developer Mode or elevation)"
    } else {
        # Load every function definition in install.ps1 this file has not defined yet. Definitions
        # only: install.ps1's top-level code does not run, and the quiet Log above stays in place.
        $lfAst = [System.Management.Automation.Language.Parser]::ParseInput($Source, [ref]$null, [ref]$null)
        foreach ($lfFn in $lfAst.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] }, $false)) {
            if (-not (Test-Path -LiteralPath ('Function:\' + $lfFn.Name))) { Invoke-Expression $lfFn.Extent.Text }
        }

        $lfSrc  = Join-Path $LfTmp 'src-file.txt'
        $lfDest = Join-Path $LfTmp 'dest-file.txt'
        $lfDir  = Join-Path $LfTmp 'src-dir'
        Set-Content -Path $lfSrc -Value 'v1' -Encoding utf8
        New-Item -ItemType Directory -Force -Path $lfDir | Out-Null
        $env:CLAUDE_SETTINGS_FORCE_COPY = $null   # New-Link must reach the New-Item call, not the forced-copy throw

        # Refuse the link call the way the cmdlet does on a non-elevated account (see above).
        function New-Item {
            if ("$args" -match 'SymbolicLink') {
                throw [System.UnauthorizedAccessException]::new('Administrator privilege required for this operation.')
            }
            Microsoft.PowerShell.Management\New-Item @args
        }
        $lfErrF = $null
        $lfErrD = $null
        try { New-Link $lfDest $lfSrc } catch { $lfErrF = $_.Exception.Message }
        try { New-Link $lfDDst $lfDir } catch { $lfErrD = $_.Exception.Message }
        Remove-Item Function:\New-Item

        $lfF = Get-Item -LiteralPath $lfDest -Force -ErrorAction SilentlyContinue
        $lfD = Get-Item -LiteralPath $lfDDst -Force -ErrorAction SilentlyContinue
        Check "linkfallback1: file: New-Link links when New-Item's link call is refused and mklink works" ((-not $lfErrF) -and [bool]$lfF -and ($lfF.LinkType -eq 'SymbolicLink'))
        Check "linkfallback1: file: the link targets the source file" ([bool]$lfF -and (([string]($lfF.Target | Select-Object -First 1)) -eq $lfSrc))
        Check "linkfallback1: directory: New-Link links the directory, not a copy (mklink /D)" ((-not $lfErrD) -and [bool]$lfD -and ($lfD.LinkType -eq 'SymbolicLink') -and $lfD.PSIsContainer)
        if ($lfErrF) { Write-Host "  linkfallback1 file error: $lfErrF" }
        if ($lfErrD) { Write-Host "  linkfallback1 directory error: $lfErrD" }
    }
} finally {
    if (Test-Path 'Function:\New-Item') { Remove-Item Function:\New-Item }
    $env:CLAUDE_SETTINGS_FORCE_COPY = $lfPrevForce
    # A directory link goes by IO.Directory.Delete: a recursive delete can enter a link's target.
    $lfDi = Get-Item -LiteralPath $lfDDst -Force -ErrorAction SilentlyContinue
    if ($lfDi -and $lfDi.LinkType) { [IO.Directory]::Delete($lfDDst) }
    Remove-Item -Recurse -Force $LfTmp -ErrorAction SilentlyContinue
}
} else {
    Write-Host "SKIP: linkfallback1: install.ps1 runs only on Windows"
}

# ---- Join-BinPath: pure PATH-string function; never reads or writes the real user PATH ------
# Loaded on its own so a missing function fails these cases, not the whole file.
$jb = $Ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Join-BinPath' }, $false) | Select-Object -First 1
if (-not $jb) {
    Check "joinbin: install.ps1 defines function Join-BinPath" $false
} else {
    Invoke-Expression $jb.Extent.Text
    $Bin = 'C:\Users\x\.claude\bin'
    Check "joinbin: absent bin is appended with ';'" ((Join-BinPath 'C:\a;C:\b' $Bin) -eq "C:\a;C:\b;$Bin")
    Check "joinbin: present bin returns Current unchanged" ((Join-BinPath "C:\a;$Bin;C:\b" $Bin) -eq "C:\a;$Bin;C:\b")
    Check "joinbin: match ignores case" ((Join-BinPath 'C:\a;c:\users\X\.CLAUDE\bin' $Bin) -eq 'C:\a;c:\users\X\.CLAUDE\bin')
    Check "joinbin: match ignores a trailing backslash" ((Join-BinPath "C:\a;$Bin\" $Bin) -eq "C:\a;$Bin\")
    Check "joinbin: empty Current returns Bin alone" ((Join-BinPath '' $Bin) -eq $Bin)
    Check "joinbin: a longer sibling dir is not a match" ((Join-BinPath "C:\a;$Bin-old" $Bin) -eq "C:\a;$Bin-old;$Bin")
}
# Contract: pure function Get-UserEnvKey returns $env:CLAUDE_SETTINGS_USER_ENV_KEY when set, else
# 'HKCU:\Environment'; the installer passes its result to Set-UserBinPath. Behaviour, not text.
$ge = $Ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Get-UserEnvKey' }, $false) | Select-Object -First 1
if (-not $ge) {
    Check "envkey: install.ps1 defines function Get-UserEnvKey" $false
} else {
    Invoke-Expression $ge.Extent.Text
    $savedKey = $env:CLAUDE_SETTINGS_USER_ENV_KEY
    try {
        Remove-Item Env:\CLAUDE_SETTINGS_USER_ENV_KEY -ErrorAction SilentlyContinue
        $pre = $null -eq $env:CLAUDE_SETTINGS_USER_ENV_KEY
        Check "envkey: with the var unset, Get-UserEnvKey returns HKCU:\Environment" ($pre -and (Get-UserEnvKey) -eq 'HKCU:\Environment')
        $env:CLAUDE_SETTINGS_USER_ENV_KEY = 'HKCU:\Software\claude-settings-test-x'
        Check "envkey: with the var set, Get-UserEnvKey returns it" ((Get-UserEnvKey) -eq 'HKCU:\Software\claude-settings-test-x')
    } finally {
        if ($savedKey) { $env:CLAUDE_SETTINGS_USER_ENV_KEY = $savedKey } else { Remove-Item Env:\CLAUDE_SETTINGS_USER_ENV_KEY -ErrorAction SilentlyContinue }
    }
}

# Join-BinPath edge cases. Contract: Join-BinPath Current Bin Kind; a %VAR% entry counts as
# present only when Kind is ExpandString. Under String (REG_SZ) it is a dead literal entry.
if ($jb) {
    # Concatenate with '\', not Join-Path: Join-Path joins with '/' on Linux, while the expanded
    # %USERPROFILE%\.claude\bin entry always has '\', so the two would never match there.
    $Abs = "$env:USERPROFILE\.claude\bin"
    $KExp = [Microsoft.Win32.RegistryValueKind]::ExpandString
    $KStr = [Microsoft.Win32.RegistryValueKind]::String
    Check "joinbin: Current ending in ';' gives no ';;'" ((Join-BinPath 'C:\a;' $Abs $KExp) -eq "C:\a;$Abs")
    Check "joinbin: ExpandString: a %USERPROFILE% entry counts as the absolute bin" ((Join-BinPath 'C:\a;%USERPROFILE%\.claude\bin' $Abs $KExp) -eq 'C:\a;%USERPROFILE%\.claude\bin')
    Check "joinbin: String: a %USERPROFILE% entry is dead, absolute bin appended, dead entry kept" ((Join-BinPath 'C:\a;%USERPROFILE%\.claude\bin' $Abs $KStr) -eq "C:\a;%USERPROFILE%\.claude\bin;$Abs")
}

# ---- Set-UserBinPath: registry round trip against a THROWAWAY key, never the real HKCU:\Environment
$sb = $Ast.FindAll({ param($n) $n -is [System.Management.Automation.Language.FunctionDefinitionAst] -and $n.Name -eq 'Set-UserBinPath' }, $false) | Select-Object -First 1
if (-not $IsWin) {
    Write-Host "SKIP: setbin (no registry off Windows)"
} elseif (-not $sb) {
    Check "setbin: install.ps1 defines function Set-UserBinPath" $false
} else {
    Invoke-Expression $sb.Extent.Text
    $Sub = 'Software\claude-settings-test-' + [guid]::NewGuid().ToString('N')
    $Reg = [Microsoft.Win32.Registry]::CurrentUser
    $Abs = Join-Path $env:USERPROFILE '.claude\bin'
    $Raw = [Microsoft.Win32.RegistryValueOptions]::DoNotExpandEnvironmentNames
    try {
        $k = $Reg.CreateSubKey($Sub)
        $k.SetValue('Path', '%TEMP%\x;C:\a', [Microsoft.Win32.RegistryValueKind]::ExpandString)
        $k.Close()
        $pre = $Reg.OpenSubKey($Sub)
        $preOk = ($pre.GetValueKind('Path') -eq 'ExpandString') -and ($pre.GetValue('Path', '', $Raw) -eq '%TEMP%\x;C:\a')
        $pre.Close()
        if (-not $preOk) { Write-Host "FAIL: setbin fixture did not build an ExpandString value"; $Failed++ }
        $null = Set-UserBinPath "HKCU:\$Sub" $Abs
        $k = $Reg.OpenSubKey($Sub)
        Check "setbin: ExpandString kind is kept" ($k.GetValueKind('Path') -eq 'ExpandString')
        Check "setbin: existing %TEMP%\x entry stays literal and the absolute bin is appended" ($k.GetValue('Path', '', $Raw) -eq "%TEMP%\x;C:\a;$Abs")
        $k.Close()
        $null = Set-UserBinPath "HKCU:\$Sub" $Abs
        $k = $Reg.OpenSubKey($Sub)
        Check "setbin: a second call changes nothing" ($k.GetValue('Path', '', $Raw) -eq "%TEMP%\x;C:\a;$Abs")
        $k.Close()
        $k = $Reg.OpenSubKey($Sub, $true); $k.DeleteValue('Path'); $k.Close()
        $null = Set-UserBinPath "HKCU:\$Sub" $Abs
        $k = $Reg.OpenSubKey($Sub)
        Check "setbin: a missing Path value is created as ExpandString holding the bin" (($k.GetValueKind('Path') -eq 'ExpandString') -and ($k.GetValue('Path', '', $Raw) -eq $Abs))
        $k.Close()
        # REG_SZ holding a literal %USERPROFILE% entry: it is dead, so the absolute bin is appended
        $k = $Reg.OpenSubKey($Sub, $true)
        $k.SetValue('Path', '%USERPROFILE%\.claude\bin', [Microsoft.Win32.RegistryValueKind]::String)
        $k.Close()
        $pre = $Reg.OpenSubKey($Sub)
        $preOk = ($pre.GetValueKind('Path') -eq 'String') -and ($pre.GetValue('Path', '', $Raw) -eq '%USERPROFILE%\.claude\bin')
        $pre.Close()
        if (-not $preOk) { Write-Host "FAIL: setbin fixture did not build a String value"; $Failed++ }
        $null = Set-UserBinPath "HKCU:\$Sub" $Abs
        $k = $Reg.OpenSubKey($Sub)
        Check "setbin: REG_SZ with a literal %USERPROFILE% entry stays String and gets the absolute bin appended" (($k.GetValueKind('Path') -eq 'String') -and ($k.GetValue('Path', '', $Raw) -eq "%USERPROFILE%\.claude\bin;$Abs"))
        $k.Close()
    } finally {
        try { $Reg.DeleteSubKeyTree($Sub, $false) } catch { }
    }
}

# ---- gap: the embedded post-merge hook body (install.ps1's Install-PostMergeHook) is not --
# covered here. It is a heredoc written into .git\hooks\post-merge and run by `git` itself on
# a real `git pull`, under `sh` inside Git Bash, not by any PowerShell function this file can
# load or call directly. Exercising it for real needs a real git repo, a real merge that
# changes install.ps1 or a skill, and a real Git-Bash `sh` to run the written hook body, none
# of which this harness drives. Reported as a gap, not faked.

if ($Failed) { Write-Host "$Failed case(s) failed"; exit 1 }
Write-Host "all cases passed"
exit 0
