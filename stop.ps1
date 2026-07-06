$ErrorActionPreference = "SilentlyContinue"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$pidFile = Join-Path $root ".prism-pids.json"

if (-not (Test-Path $pidFile)) {
  Write-Host "No Prism PID file found."
  exit 0
}

$pids = Get-Content -Raw $pidFile | ConvertFrom-Json
if ($pids.app) {
  Write-Host "Stopping Prism process tree $($pids.app)..."
  taskkill /PID $pids.app /T /F *> $null
  $proc = Get-Process -Id $pids.app -ErrorAction SilentlyContinue
  if ($proc) {
    Stop-Process -Id $pids.app -Force -ErrorAction SilentlyContinue
  }
}

Remove-Item $pidFile -Force
Write-Host "Prism stopped."
