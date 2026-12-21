param([string]$PrinterIP)
$ErrorActionPreference = 'Stop'
if (-not $PrinterIP) { $PrinterIP = Read-Host 'Printer IPv4 address' }
$ip = $null
if (-not [System.Net.IPAddress]::TryParse($PrinterIP,[ref]$ip) -or $ip.AddressFamily -ne [System.Net.Sockets.AddressFamily]::InterNetwork) { throw 'Enter a valid IPv4 address.' }
& ssh.exe "root@$PrinterIP" "sh /usr/data/K1Max-CFSC-Release/start-passive.sh"
if ($LASTEXITCODE -ne 0) { throw 'Printer startup failed. Inspect SSH output; stock services have not been forcibly killed.' }
Start-Process "http://${PrinterIP}:4408/"
