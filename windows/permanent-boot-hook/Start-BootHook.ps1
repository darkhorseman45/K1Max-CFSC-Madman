# Windows PowerShell 5.1+ launcher; all SquashFS processing occurs inside WSL.
param([string]$Distribution = 'Ubuntu')
$ErrorActionPreference = 'Stop'
function Invoke-Wsl {
    param([string[]]$LinuxArgs)
    & wsl.exe --distribution $Distribution --exec @LinuxArgs
    if ($LASTEXITCODE -ne 0) { throw "WSL command failed (exit $LASTEXITCODE)." }
}
function Read-WslPath {
    param([string]$Prompt)
    $p = (Read-Host $Prompt).Trim().Trim('"')
    if ([string]::IsNullOrWhiteSpace($p)) { throw 'A path is required.' }
    if ($p.StartsWith('/')) { return $p }
    $converted = & wsl.exe --distribution $Distribution --exec wslpath -a -u $p
    if ($LASTEXITCODE -ne 0) { throw 'Could not convert the Windows path.' }
    return ($converted | Out-String).Trim()
}
try {
    if (-not (Get-Command wsl.exe -ErrorAction SilentlyContinue)) { throw 'Install WSL and Ubuntu first: wsl --install -d Ubuntu' }
    $root = & wsl.exe --distribution $Distribution --exec wslpath -a -u $PSScriptRoot
    if ($LASTEXITCODE -ne 0) { throw "Ubuntu is not ready. Run: wsl --install -d Ubuntu" }
    $root = ($root | Out-String).Trim()
    $py = "$root/boot_hook.py"
    Write-Host 'K1 MAX CFS-C  |  Persistent boot hook preparation' -ForegroundColor Cyan
    Write-Host '1. Inspect printer (read-only)'
    Write-Host '2. Back up active partition and build verified modified image'
    Write-Host '3. Build from an existing full original image (offline)'
    Write-Host '4. Stage a verified image on the printer (no flashing)'
    Write-Host '5. Exit'
    $choice = Read-Host 'Choose an action'
    switch ($choice) {
        '1' {
            $ip = Read-Host 'Printer IP or hostname'
            Invoke-Wsl -LinuxArgs @('python3',$py,'probe',$ip)
        }
        '2' {
            $ip = Read-Host 'Printer IP or hostname'
            Invoke-Wsl -LinuxArgs @('python3',$py,'prepare',$ip)
        }
        '3' {
            $path = Read-WslPath 'Path to original 300 MiB image'
            Invoke-Wsl -LinuxArgs @('python3',$py,'local',$path)
        }
        '4' {
            $ip = Read-Host 'Printer IP or hostname'
            $work = Read-WslPath 'Linux backup workspace printed by option 2'
            Invoke-Wsl -LinuxArgs @('python3',$py,'stage',$ip,$work)
        }
        '5' { return }
        default { throw 'Choose 1 through 5.' }
    }
} catch {
    Write-Host $_.Exception.Message -ForegroundColor Red
    Write-Host 'No partition write is performed by this utility.'
    exit 1
}
