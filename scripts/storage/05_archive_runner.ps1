$ErrorActionPreference = "Stop"

$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent

$python = Join-Path $root ".venv\Scripts\python.exe"
$script = Join-Path $root "scripts\storage\04b_secure_archive.py"
$logDir = Join-Path $root "logs\scheduler"

$timestamp = Get-Date -Format "yyyyMMdd_HHmmss_fffffff"
$logFile = Join-Path $logDir "scheduler_$timestamp.log"

$stopwatch = [System.Diagnostics.Stopwatch]::StartNew()

$exitCode = 1
$mutex = $null
$lockAcquired = $false

function Write-Log {
    param([string]$Message)

    $line = "$(Get-Date -Format 'yyyy-MM-dd HH:mm:ss.fff') $Message"

    Add-Content -LiteralPath $logFile -Value $line
    Write-Host $line
}

try {
    New-Item -ItemType Directory -Path $logDir -Force |
        Out-Null

    Write-Log "=== FIREWALLDR ARCHIVE RUNNER ==="

    $mutex = New-Object System.Threading.Mutex(
        $false,
        "Local\FirewallDR_SecureArchive"
    )

    try {
        $lockAcquired = $mutex.WaitOne(0)
    }
    catch [System.Threading.AbandonedMutexException] {
        $lockAcquired = $true
    }

    if (-not $lockAcquired) {
        throw "Another archive runner is active."
    }

    Write-Log "Archive lock: ACQUIRED"

    if (-not (Test-Path -LiteralPath $python -PathType Leaf)) {
        throw "Project Python executable not found."
    }

    if (-not (Test-Path -LiteralPath $script -PathType Leaf)) {
        throw "Archive script not found."
    }

    Set-Location -LiteralPath $root

    Write-Log "Starting secure archive module"

    & $python -u $script 2>&1 |
        ForEach-Object {
            Write-Log "$_"
        }

    $exitCode = $LASTEXITCODE

    switch ($exitCode) {
        0 {
            Write-Log "ARCHIVE RUNNER: PASSED"
        }

        2 {
            Write-Log "ARCHIVE RUNNER: PENDING"
            Write-Log "Incomplete transfer deferred to next scheduled run."
        }

        default {
            Write-Log "ARCHIVE RUNNER: FAILED"
        }
    }
}
catch {
    $exitCode = 1
    Write-Log "ERROR: $($_.Exception.Message)"
    Write-Log "ARCHIVE RUNNER: FAILED"
}
finally {
    $stopwatch.Stop()

    Write-Log "Duration: $($stopwatch.Elapsed.TotalSeconds) seconds"
    Write-Log "Exit Code: $exitCode"

    if ($null -ne $mutex) {
        if ($lockAcquired) {
            $mutex.ReleaseMutex()
        }

        $mutex.Dispose()
    }
}

exit $exitCode
