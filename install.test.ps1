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

# ---- nested-landing fixtures: one clone builder for the nestwin cases, and junctions for a person's folder ----
# New-NestClone: the clone a nested-landing case installs from, at $Root\clone. It holds install.ps1, a CLAUDE.md that
# names $Tag, settings.json, and landed-dirs.txt naming lint. $Files maps each path under the clone (with '\') to its text.
function New-NestClone([string]$Root, [string]$Tag, [hashtable]$Files) {
    $u  = [Text.UTF8Encoding]::new($false)
    $co = Join-Path $Root 'clone'
    New-Item -ItemType Directory -Force -Path $co | Out-Null
    Copy-Item -LiteralPath (Join-Path $Here 'install.ps1') -Destination (Join-Path $co 'install.ps1')
    [IO.File]::WriteAllText((Join-Path $co 'CLAUDE.md'), "# $Tag content`n", $u)
    [IO.File]::WriteAllText((Join-Path $co 'settings.json'), "{}`n", $u)
    [IO.File]::WriteAllText((Join-Path $co 'landed-dirs.txt'), "lint`n", $u)
    foreach ($rel in $Files.Keys) {
        $p = Join-Path $co $rel
        New-Item -ItemType Directory -Force -Path (Split-Path -Parent $p) | Out-Null
        [IO.File]::WriteAllText($p, $Files[$rel], $u)
    }
    return $co
}
# New-TestJunction PATH TARGET: a junction at PATH to TARGET, which is made here if missing. Returns $true only when PATH
# is a junction. A junction needs no symlink right, so this works on an account without it.
function New-TestJunction([string]$Path, [string]$Target) {
    try {
        New-Item -ItemType Directory -Force -Path $Target | Out-Null
        New-Item -ItemType Junction -Path $Path -Target $Target | Out-Null
        $i = Get-Item -LiteralPath $Path -Force -ErrorAction SilentlyContinue
        return ([bool]$i -and ($i.LinkType -eq 'Junction'))
    } catch { return $false }
}
# Remove-TestRoot ROOT JUNCTIONS: unlinks each junction first, so the recursive delete never walks into a target, then
# removes ROOT. An unlink that fails is left to the recursive delete.
function Remove-TestRoot([string]$Root, [string[]]$Junctions = @()) {
    foreach ($j in $Junctions) {
        try { if (Test-Path -LiteralPath $j) { [IO.Directory]::Delete($j) } } catch { }
    }
    Remove-Item -LiteralPath $Root -Recurse -Force -ErrorAction SilentlyContinue
}

# ---- nestwin1 / nestwinprune1: install.ps1 lands a file in a subfolder of a landed folder, and prunes it once main drops it ----
# lint is the landed folder, copy mode. nestwinprune1 seeds the config folder with a copy of a file main then drops, as an
# earlier install would leave it, with a person's own file and folder beside it. Run 1 lands and records the subfolder file,
# so the seed does not decide the verdict. Run 2 must prune the dropped file and keep the person's own file and folder.
if ($IsWin) {
try {
    $NwRoot = Join-Path ([IO.Path]::GetTempPath()) ('claude-settings-nestwin-' + [guid]::NewGuid().ToString('N'))
    $NwCfg  = Join-Path $NwRoot 'claude'
    New-Item -ItemType Directory -Force -Path $NwCfg | Out-Null
    $NwCo   = New-NestClone $NwRoot 'nestwin' @{ 'lint\sub\nested_probe.py' = "# nested probe`n" }

    $NwRc  = Invoke-CopyModeInstall $NwCo $NwCfg (Join-Path $NwRoot 'run1.out')
    $NwGot = Join-Path $NwCfg 'lint\sub\nested_probe.py'
    $NwHas = Test-Path -LiteralPath $NwGot -PathType Leaf
    Check "nestwin1: install.ps1 exits 0 with a file in a subfolder of a landed folder" ($NwRc -eq 0)
    Check "nestwin1: install.ps1 lands lint\sub\nested_probe.py under the config folder" $NwHas
    if ($NwHas) {
        Check "nestwin1: lint\sub\nested_probe.py is a copy that holds the repo's text" ((-not (Test-ReparsePoint $NwGot)) -and ([IO.File]::ReadAllText($NwGot) -ceq [IO.File]::ReadAllText((Join-Path $NwCo 'lint\sub\nested_probe.py'))))
    }
} finally {
    Remove-Item -Recurse -Force $NwRoot -ErrorAction SilentlyContinue
}

try {
    $PrUtf8 = [Text.UTF8Encoding]::new($false)
    $PrRoot = Join-Path ([IO.Path]::GetTempPath()) ('claude-settings-nestwinprune-' + [guid]::NewGuid().ToString('N'))
    $PrCfg  = Join-Path $PrRoot 'claude'
    New-Item -ItemType Directory -Force -Path (Join-Path $PrCfg 'lint\sub\mine') | Out-Null
    $PrCo   = New-NestClone $PrRoot 'nestwinprune' @{ 'lint\sub\gone_probe.py' = "# gone probe`n"; 'lint\via\kept_probe.py' = "# kept probe`n" }
    $PrSrc  = Join-Path $PrCo 'lint\sub\gone_probe.py'
    # The config folder as an earlier install left it: a copy of the file main drops, the install marker (so this is a
    # repeat install and makes no .bak), and a person's own file and folder beside it.
    [IO.File]::WriteAllText((Join-Path $PrCfg 'lint\sub\gone_probe.py'), "# gone probe`n", $PrUtf8)
    [IO.File]::WriteAllText((Join-Path $PrCfg '.claude-settings-installed'), '', $PrUtf8)
    [IO.File]::WriteAllText((Join-Path $PrCfg 'lint\sub\manual_probe.py'), "a person wrote this`n", $PrUtf8)
    [IO.File]::WriteAllText((Join-Path $PrCfg 'lint\sub\mine\notes.txt'), "a person wrote this too`n", $PrUtf8)
    $PrElse   = Join-Path $PrRoot 'elsewhere'
    $PrJunc   = Join-Path $PrCfg 'lint\via'

    $PrRc1 = Invoke-CopyModeInstall $PrCo $PrCfg (Join-Path $PrRoot 'run1.out')
    Remove-Item -LiteralPath $PrSrc -Force
    # Main drops all of lint\via too. Run 1 made lint\via as a folder of the config folder; it becomes a junction to the
    # person's folder. That folder holds the same bytes of kept_probe.py (so a mismatch cannot keep it) and a file of theirs.
    Remove-Item -LiteralPath (Join-Path $PrCo 'lint\via') -Recurse -Force
    Remove-Item -LiteralPath $PrJunc -Recurse -Force
    New-Item -ItemType Directory -Force -Path $PrElse | Out-Null
    [IO.File]::WriteAllText((Join-Path $PrElse 'kept_probe.py'), "# kept probe`n", $PrUtf8)
    [IO.File]::WriteAllText((Join-Path $PrElse 'mine_via.txt'), "a person wrote this in their own folder`n", $PrUtf8)
    $PrJuncOk = New-TestJunction $PrJunc $PrElse

    $PrRc2 = Invoke-CopyModeInstall $PrCo $PrCfg (Join-Path $PrRoot 'run2.out')
    $PrOut2 = [string](Get-Content -LiteralPath (Join-Path $PrRoot 'run2.out') -Raw)
    $PrManual = Join-Path $PrCfg 'lint\sub\manual_probe.py'
    $PrNotes  = Join-Path $PrCfg 'lint\sub\mine\notes.txt'
    $PrJi     = Get-Item -LiteralPath $PrJunc -Force -ErrorAction SilentlyContinue
    Check "nestwinprune1: both runs exit 0" (($PrRc1 -eq 0) -and ($PrRc2 -eq 0))
    Check "nestwinprune1: run 2 removes lint\sub\gone_probe.py, which main dropped" (-not (Test-Path -LiteralPath (Join-Path $PrCfg 'lint\sub\gone_probe.py')))
    Check "nestwinprune1: a person's own file lint\sub\manual_probe.py is kept with its text" ((Test-Path -LiteralPath $PrManual -PathType Leaf) -and ([IO.File]::ReadAllText($PrManual) -ceq "a person wrote this`n"))
    Check "nestwinprune1: a person's own folder lint\sub\mine\notes.txt is kept with its text" ((Test-Path -LiteralPath $PrNotes -PathType Leaf) -and ([IO.File]::ReadAllText($PrNotes) -ceq "a person wrote this too`n"))
    Check "nestwinprune1 fixture: lint\via is a junction to the person's folder" $PrJuncOk
    Check "nestwinprune1: run 2 refuses the prune of lint/via/kept_probe.py through the junction, and says so" ($PrOut2 -match [regex]::Escape('is not a folder the install made; main no longer ships lint/via/kept_probe.py'))
    Check "nestwinprune1: the file behind the junction, kept_probe.py, is kept with its text" ((Test-Path -LiteralPath (Join-Path $PrElse 'kept_probe.py') -PathType Leaf) -and ([IO.File]::ReadAllText((Join-Path $PrElse 'kept_probe.py')) -ceq "# kept probe`n"))
    Check "nestwinprune1: the person's file behind the junction, mine_via.txt, is kept with its text" ((Test-Path -LiteralPath (Join-Path $PrElse 'mine_via.txt') -PathType Leaf) -and ([IO.File]::ReadAllText((Join-Path $PrElse 'mine_via.txt')) -ceq "a person wrote this in their own folder`n"))
    Check "nestwinprune1: lint\via is still a junction after run 2" ([bool]$PrJi -and ($PrJi.LinkType -eq 'Junction'))
} finally {
    Remove-TestRoot $PrRoot @($PrJunc)
}

# ---- nestwinjunc1: a person's junction on the way to a subfolder file of a landed folder refuses that landing ----
# lint\sub is a junction to a folder of the person's, and main ships lint\sub\nested_probe.py. The landing through the
# junction is refused: the person's folder gets no file, the junction stays, the refusal line names the file, and
# lint\top.py beside it still lands, which shows the landing loop ran.
try {
    $JrUtf8 = [Text.UTF8Encoding]::new($false)
    $JrRoot = Join-Path ([IO.Path]::GetTempPath()) ('claude-settings-nestwinjunc-' + [guid]::NewGuid().ToString('N'))
    $JrCfg  = Join-Path $JrRoot 'claude'
    $JrElse = Join-Path $JrRoot 'elsewhere'
    $JrSub  = Join-Path $JrCfg 'lint\sub'
    New-Item -ItemType Directory -Force -Path (Join-Path $JrCfg 'lint') | Out-Null
    $JrCo   = New-NestClone $JrRoot 'nestwinjunc' @{ 'lint\top.py' = "# top probe`n"; 'lint\sub\nested_probe.py' = "# nested probe`n" }
    [IO.File]::WriteAllText((Join-Path $JrCfg '.claude-settings-installed'), '', $JrUtf8)
    New-Item -ItemType Directory -Force -Path $JrElse | Out-Null
    [IO.File]::WriteAllText((Join-Path $JrElse 'manual_probe.py'), "a person wrote this`n", $JrUtf8)
    $JrJuncOk = New-TestJunction $JrSub $JrElse

    $JrRc  = Invoke-CopyModeInstall $JrCo $JrCfg (Join-Path $JrRoot 'run1.out')
    $JrOut = [string](Get-Content -LiteralPath (Join-Path $JrRoot 'run1.out') -Raw)
    $JrSi  = Get-Item -LiteralPath $JrSub -Force -ErrorAction SilentlyContinue
    $JrTop = Join-Path $JrCfg 'lint\top.py'
    Check "nestwinjunc1 fixture: lint\sub is a junction to the person's folder" $JrJuncOk
    Check "nestwinjunc1: install.ps1 refuses the landing of lint\sub\nested_probe.py and names it" ($JrOut -match [regex]::Escape('could not land lint/sub/nested_probe.py'))
    Check "nestwinjunc1: no file of main's lands in the person's folder behind the junction" (-not (Test-Path -LiteralPath (Join-Path $JrElse 'nested_probe.py')))
    Check "nestwinjunc1: the person's own file behind the junction keeps its text" ((Test-Path -LiteralPath (Join-Path $JrElse 'manual_probe.py') -PathType Leaf) -and ([IO.File]::ReadAllText((Join-Path $JrElse 'manual_probe.py')) -ceq "a person wrote this`n"))
    Check "nestwinjunc1: lint\sub is still a junction after the run" ([bool]$JrSi -and ($JrSi.LinkType -eq 'Junction'))
    Check "nestwinjunc1: lint\top.py beside the junction lands with the repo's text" ((Test-Path -LiteralPath $JrTop -PathType Leaf) -and ([IO.File]::ReadAllText($JrTop) -ceq "# top probe`n"))
} finally {
    Remove-TestRoot $JrRoot @($JrSub)
}

# ---- nestwinjunc2: a person's junction on the way to a file retired-files.txt names keeps that file ----
# No manifest, so the install takes the retired-files branch. lint\via is a junction to a folder of the person's that holds
# lint\via\retired_probe.py, a file main retired. Nothing moves out through the junction, and the kept line names it.
try {
    $JtUtf8 = [Text.UTF8Encoding]::new($false)
    $JtRoot = Join-Path ([IO.Path]::GetTempPath()) ('claude-settings-nestwinjunc2-' + [guid]::NewGuid().ToString('N'))
    $JtCfg  = Join-Path $JtRoot 'claude'
    $JtElse = Join-Path $JtRoot 'elsewhere'
    $JtVia  = Join-Path $JtCfg 'lint\via'
    New-Item -ItemType Directory -Force -Path (Join-Path $JtCfg 'lint') | Out-Null
    $JtCo   = New-NestClone $JtRoot 'nestwinjunc2' @{ 'lint\top.py' = "# top probe`n" }
    [IO.File]::WriteAllText((Join-Path $JtCo 'retired-files.txt'), "lint/via/retired_probe.py`n", $JtUtf8)
    [IO.File]::WriteAllText((Join-Path $JtCfg '.claude-settings-installed'), '', $JtUtf8)
    New-Item -ItemType Directory -Force -Path $JtElse | Out-Null
    [IO.File]::WriteAllText((Join-Path $JtElse 'retired_probe.py'), "# retired probe`n", $JtUtf8)
    $JtJuncOk = New-TestJunction $JtVia $JtElse

    $JtRc  = Invoke-CopyModeInstall $JtCo $JtCfg (Join-Path $JtRoot 'run1.out')
    $JtOut = [string](Get-Content -LiteralPath (Join-Path $JtRoot 'run1.out') -Raw)
    $JtVi  = Get-Item -LiteralPath $JtVia -Force -ErrorAction SilentlyContinue
    $JtTop = Join-Path $JtCfg 'lint\top.py'
    Check "nestwinjunc2 fixture: lint\via is a junction to the person's folder" $JtJuncOk
    Check "nestwinjunc2: install.ps1 keeps lint\via\retired_probe.py behind a junction, and says so" ($JtOut -match [regex]::Escape('is not a folder the install made'))
    Check "nestwinjunc2: the file behind the junction, retired_probe.py, is kept with its text" ((Test-Path -LiteralPath (Join-Path $JtElse 'retired_probe.py') -PathType Leaf) -and ([IO.File]::ReadAllText((Join-Path $JtElse 'retired_probe.py')) -ceq "# retired probe`n"))
    Check "nestwinjunc2: lint\via is still a junction after the run" ([bool]$JtVi -and ($JtVi.LinkType -eq 'Junction'))
    Check "nestwinjunc2: lint\top.py lands with the repo's text (the landing ran)" ((Test-Path -LiteralPath $JtTop -PathType Leaf) -and ([IO.File]::ReadAllText($JtTop) -ceq "# top probe`n"))
} finally {
    Remove-TestRoot $JtRoot @($JtVia)
}
} else {
    Write-Host 'SKIP: nestwin1, nestwinprune1, nestwinjunc1, nestwinjunc2 (Windows only)'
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
