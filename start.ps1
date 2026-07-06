param(
  [ValidateSet("auto", "cuda", "cpu")]
  [string]$Device = $(if ($env:PRISM_DEVICE) { $env:PRISM_DEVICE } else { "auto" }),

  [string]$ComfyPath = $(if ($env:PRISM_COMFYUI_PATH) { $env:PRISM_COMFYUI_PATH } else { "" }),
  [int]$AppPort = $(if ($env:PRISM_APP_PORT) { [int]$env:PRISM_APP_PORT } else { 7860 }),
  [int]$ComfyPort = $(if ($env:PRISM_COMFY_PORT) { [int]$env:PRISM_COMFY_PORT } else { 8188 }),
  [string]$HostAddress = "127.0.0.1",
  [switch]$Server,
  [switch]$NoBrowser,
  [switch]$NoComfy
)

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $MyInvocation.MyCommand.Path
$logDir = Join-Path $root "logs"
$pidFile = Join-Path $root ".prism-pids.json"
New-Item -ItemType Directory -Force -Path $logDir | Out-Null

function Test-Cuda {
  $smi = Get-Command nvidia-smi -ErrorAction SilentlyContinue
  if (-not $smi) { return $false }
  try {
    & nvidia-smi -L *> $null
    return ($LASTEXITCODE -eq 0)
  } catch {
    return $false
  }
}

function Resolve-ComfyPath([string]$Preferred) {
  $candidates = @()
  if ($Preferred) { $candidates += $Preferred }
  if ($env:COMFYUI_PATH) { $candidates += $env:COMFYUI_PATH }
  $candidates += @(
    (Join-Path $root "ComfyUI_windows_portable"),
    (Join-Path $root "ComfyUI"),
    (Join-Path (Split-Path -Parent $root) "ComfyUI_windows_portable"),
    (Join-Path (Split-Path -Parent $root) "ComfyUI"),
    (Join-Path $env:USERPROFILE "tomi\ComfyUI_windows_portable")
  )

  foreach ($candidate in $candidates) {
    if (-not $candidate) { continue }
    if ((Test-Path (Join-Path $candidate "ComfyUI\main.py")) -or (Test-Path (Join-Path $candidate "main.py"))) {
      return (Resolve-Path $candidate).Path
    }
  }
  return $null
}

function Resolve-Python([string]$ResolvedComfy) {
  if ($ResolvedComfy) {
    $portablePython = Join-Path $ResolvedComfy "python_embeded\python.exe"
    if (Test-Path $portablePython) { return $portablePython }
  }
  $python = Get-Command python.exe -ErrorAction SilentlyContinue
  if ($python) { return $python.Source }
  $python3 = Get-Command python3.exe -ErrorAction SilentlyContinue
  if ($python3) { return $python3.Source }
  throw "Python was not found. Install Python 3.10+ or point PRISM_COMFYUI_PATH at a ComfyUI portable folder."
}

if ($Device -eq "auto") {
  if (Test-Cuda) {
    $Device = "cuda"
    Write-Host "NVIDIA GPU detected. Using CUDA mode." -ForegroundColor Green
  } else {
    $Device = "cpu"
    Write-Host "No NVIDIA GPU detected. Using CPU-safe mode." -ForegroundColor Yellow
  }
}

$resolvedComfy = Resolve-ComfyPath $ComfyPath
$python = Resolve-Python $resolvedComfy
$listen = $HostAddress
if ($Server) { $listen = "0.0.0.0" }

if (-not $resolvedComfy -and -not $NoComfy) {
  Write-Host "ComfyUI was not found. The web UI can still start, but generation will be offline." -ForegroundColor Yellow
  Write-Host "Set PRISM_COMFYUI_PATH or run scripts\install.py --comfyui-path <path>." -ForegroundColor Yellow
}

$serverArgs = @(
  (Join-Path $root "prism\server.py"),
  "--app-host", $listen,
  "--app-port", "$AppPort",
  "--comfy-host", "127.0.0.1",
  "--comfy-port", "$ComfyPort",
  "--device", $Device
)
if ($resolvedComfy) { $serverArgs += @("--comfy-path", $resolvedComfy) }
if (-not $NoComfy) { $serverArgs += "--start-comfy" }
if (-not $NoBrowser) { $serverArgs += "--open" }
if ($Server) { $serverArgs += "--server" }

Write-Host "Prism launcher" -ForegroundColor Magenta
Write-Host "  app:    http://$listen`:$AppPort"
Write-Host "  comfy:  http://127.0.0.1:$ComfyPort"
Write-Host "  path:   $resolvedComfy"
Write-Host "  python: $python"
Write-Host "  logs:   $logDir"

Write-Host ""
$doctorArgs = @((Join-Path $root "scripts\doctor.py"), "--no-api")
if ($resolvedComfy) { $doctorArgs += @("--comfy-path", $resolvedComfy) }
& $python $doctorArgs
if ($LASTEXITCODE -ge 2) {
  Write-Host "Preflight found missing pieces (see above). Starting anyway." -ForegroundColor Yellow
}

$proc = Start-Process -FilePath $python -ArgumentList $serverArgs -PassThru -WindowStyle Hidden `
  -RedirectStandardOutput (Join-Path $logDir "app.out.log") `
  -RedirectStandardError (Join-Path $logDir "app.err.log")

@{
  app = $proc.Id
  startedAt = (Get-Date).ToString("o")
  url = "http://127.0.0.1:$AppPort"
  comfy = "http://127.0.0.1:$ComfyPort"
} | ConvertTo-Json | Set-Content -Path $pidFile -Encoding utf8

Write-Host ""
Write-Host "Waiting for the web UI..." -ForegroundColor Cyan
$ready = $false
foreach ($i in 1..150) {
  Start-Sleep -Seconds 1
  if ($proc.HasExited) { break }
  try {
    $r = Invoke-WebRequest -Uri "http://127.0.0.1:$AppPort/api/auth/status" -UseBasicParsing -TimeoutSec 6
    if ($r.StatusCode -eq 200) { $ready = $true; break }
  } catch { }
}

if ($ready) {
  Write-Host "Prism is up: http://127.0.0.1:$AppPort" -ForegroundColor Green
} else {
  Write-Host "Started, but the web UI did not answer yet. Check logs\app.err.log." -ForegroundColor Yellow
}
Write-Host "Use Stop Prism.cmd or .\stop.ps1 to stop it." -ForegroundColor DarkGray
