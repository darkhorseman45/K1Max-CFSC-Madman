$ErrorActionPreference = 'Stop'
$dest = Join-Path $PSScriptRoot 'fluidd-v1.38.2.zip'
if (Test-Path $dest) { throw 'Archive already exists; not overwriting.' }
$release = Invoke-RestMethod 'https://api.github.com/repos/fluidd-core/fluidd/releases/tags/v1.38.2'
$asset = @($release.assets | Where-Object { $_.name -eq 'fluidd.zip' })
if ($asset.Count -ne 1) { throw 'Official release asset not found. Download it manually from the release page.' }
Invoke-WebRequest -Uri $asset[0].browser_download_url -OutFile $dest
$actual = (Get-FileHash -Algorithm SHA256 $dest).Hash.ToLowerInvariant()
if ($asset[0].digest -and $asset[0].digest -ne "sha256:$actual") { throw 'Downloaded file checksum differs from GitHub metadata.' }
Write-Host "Saved $dest"
Write-Host "SHA256: $actual"
Write-Host 'Upload the archive to /usr/data/fluidd-v1.38.2.zip.'
