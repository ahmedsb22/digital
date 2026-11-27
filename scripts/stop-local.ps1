# Arrête les processus SmartDesk lancés côté Windows (Git Bash / java.exe / uvicorn / vite).
# Appelé par scripts/stop-local.sh. Ne touche ni à PostgreSQL local ni aux autres projets.
param(
    [switch]$IncludeLauncher
)

$ErrorActionPreference = 'SilentlyContinue'

$patterns = @(
    'services[\\/](auth-service|ticket-service|knowledge-base-service|notification-service|api-gateway)[\\/]target[\\/].*\.jar',
    'uvicorn\s+app\.main:app',
    'futur1[\\/]frontend[\\/]node_modules.*vite',
    'vite\s+--host\s+0\.0\.0\.0\s+--port\s+3000',
    'futur1.*npm.*run\s+dev'
)
if ($IncludeLauncher) {
    $patterns += 'scripts[\\/]run-local\.sh'
}

$procs = Get-CimInstance Win32_Process | Where-Object {
    # Ne jamais tuer les lanceurs eux-mêmes : wsl.exe, PowerShell (la commande
    # appelante peut contenir « scripts/run-local.sh ») et cmd.exe.
    if ($_.Name -in @('wsl.exe','wslhost.exe','wslservice.exe','wslrelay.exe',
                      'powershell.exe','pwsh.exe','cmd.exe')) { return $false }
    $cmd = $_.CommandLine
    if (-not $cmd) { return $false }
    foreach ($p in $patterns) {
        if ($cmd -match $p) { return $true }
    }
    return $false
}

foreach ($proc in $procs) {
    Write-Output ("  · arrêt {0} (pid {1})" -f $proc.Name, $proc.ProcessId)
    Stop-Process -Id $proc.ProcessId -Force -ErrorAction SilentlyContinue
}

if (-not $procs) {
    Write-Output "  · aucun processus Windows SmartDesk"
}
