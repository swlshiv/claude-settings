# Tests for reading a run's output while the run's files are still held open.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File .\install-set.test.ps1
#
# Windows only; elsewhere it prints SKIP and exits 0. Exits 1 on any FAIL.
#
# Cases. Each FAIL line names the bad outcome.
#   read1   A run's output file is read while another handle still holds it open for write, as a child
#           that outlives its run holds it. The read returns the text. A missing file still throws.
#
# The case works under its own folder in a temp root. It touches no install and no real ~/.claude.
$ErrorActionPreference = 'Stop'

if ($env:OS -ne 'Windows_NT') { Write-Host 'SKIP: install set (Windows only)'; exit 0 }

$Here = Split-Path -Parent $MyInvocation.MyCommand.Path
$Utf8 = New-Object Text.UTF8Encoding($false)
. (Join-Path $Here 'testing\SharedRead.ps1')   # Read-Shared: a child's output reads back while a handle holds it

$Failed = 0
function Check([string]$name, [bool]$ok, [string]$why) {
    if ($ok) { Write-Host "PASS: $name" } else { Write-Host "FAIL: ${name}: $why"; $script:Failed++ }
}

$Root = Join-Path ([IO.Path]::GetTempPath()) ('install-set-' + [guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Force -Path $Root | Out-Null

# The text of a run's stdout and stderr files.
function Get-RunText([string]$Out) {
    $parts = @()
    foreach ($f in @("$Out.out.txt", "$Out.err.txt")) { if (Test-Path -LiteralPath $f) { $parts += Read-Shared $f } }
    return ($parts -join "`n")
}

# ---- read1: a run's output is read while another handle still holds it open for write ------------
$R1    = Join-Path $Root 'read1'
New-Item -ItemType Directory -Force -Path $R1 | Out-Null
$r1Out = Join-Path $R1 'run'
[IO.File]::WriteAllText("$r1Out.out.txt", "one lock line`n", $Utf8)
$r1Hold = [IO.File]::Open("$r1Out.out.txt", [IO.FileMode]::Open, [IO.FileAccess]::Write, [IO.FileShare]::ReadWrite)
try { $r1Text = Get-RunText $r1Out; $r1Err = '' } catch { $r1Text = ''; $r1Err = $_.Exception.Message } finally { $r1Hold.Close() }
Check 'read1: a run output held open for write by another handle reads back whole' ($r1Text.Trim() -eq 'one lock line') "read gave '$($r1Text.Trim())'; error: $r1Err"
$r1Missing = try { $null = Read-Shared (Join-Path $R1 'absent.txt'); 'no error' } catch { 'threw' }
Check 'read1: the shared read still throws on a missing file' ($r1Missing -eq 'threw') "a read of a missing file gave: $r1Missing"

# ---- cleanup -------------------------------------------------------------------------------------
Remove-Item -LiteralPath $Root -Recurse -Force -ErrorAction SilentlyContinue

if ($Failed -gt 0) { Write-Host "install-set: $Failed FAIL"; exit 1 }
Write-Host 'install-set: all cases PASS'
exit 0
