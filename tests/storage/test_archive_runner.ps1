$ErrorActionPreference = "Stop"

$root = Split-Path (Split-Path $PSScriptRoot -Parent) -Parent

$runner = Join-Path $root "scripts\storage\05_archive_runner.ps1"
$archive = Join-Path $root "scripts\storage\04b_secure_archive.py"
$python = Join-Path $root ".venv\Scripts\python.exe"

$expected = "E2BA00EB09B59CBAF52C55D464805D24E1F77D7EB8F35F7A543B828BB4692C85"

if ((Get-FileHash $runner).Hash -ne $expected) {
    throw "Runner source hash mismatch."
}

$task = Get-ScheduledTask -TaskName "FirewallDR-SecureArchive"

if ($task.State -ne "Disabled") {
    throw "Scheduled task must be disabled."
}

function Get-Snapshot {
    $paths = @(
        (Join-Path $root "backups\automated_transfer"),
        (Join-Path $root "backups\secure_archive")
    )

    $entries = foreach ($path in $paths) {
        Get-ChildItem -LiteralPath $path -File -Recurse |
            Sort-Object FullName |
            ForEach-Object {
                [PSCustomObject]@{
                    Path = $_.FullName
                    SHA256 = (Get-FileHash $_.FullName).Hash
                    Length = $_.Length
                    Modified = $_.LastWriteTimeUtc.Ticks
                }
            }
    }

    return (ConvertTo-Json -InputObject @($entries) -Depth 5 -Compress)
}

$before = Get-Snapshot
$runnerHash = (Get-FileHash $runner).Hash
$archiveHash = (Get-FileHash $archive).Hash

$temporary = Join-Path `
    ([System.IO.Path]::GetTempPath()) `
    ("FirewallDR_RunnerTest_" + [guid]::NewGuid().ToString("N"))

$results = [ordered]@{}
$details = @()

$stopwatch = [System.Diagnostics.Stopwatch]::StartNew()

try {
    $storage = Join-Path $temporary "scripts\storage"
    $venv = Join-Path $temporary ".venv\Scripts"

    New-Item -ItemType Directory `
        -Path $storage, $venv -Force | Out-Null

    $testRunner = Join-Path $storage "05_archive_runner.ps1"
    $testArchive = Join-Path $storage "04b_secure_archive.py"
    $testPython = Join-Path $venv "python.exe"

    Copy-Item -LiteralPath $runner -Destination $testRunner

    $basePython = & $python -c "import sys; print(sys._base_executable)"

    if ($LASTEXITCODE -ne 0) {
        throw "Python discovery failed."
    }

    $basePython = "$basePython".Trim()

    if (-not (Test-Path -LiteralPath $basePython -PathType Leaf)) {
        throw "Base Python not found."
    }

    New-Item -ItemType HardLink `
        -Path $testPython `
        -Target $basePython | Out-Null

    $pythonHome = Split-Path $basePython -Parent

    @(
        "home = $pythonHome"
        "include-system-site-packages = false"
        "version = 3.12.7"
    ) | Set-Content `
        -LiteralPath (Join-Path $temporary ".venv\pyvenv.cfg") `
        -Encoding ASCII

    $cases = @(
        @{ ID = "PS01"; Code = 0; Status = "PASSED" },
        @{ ID = "PS02"; Code = 2; Status = "PENDING" },
        @{ ID = "PS03"; Code = 1; Status = "FAILED" },
        @{ ID = "PS04"; Code = 7; Status = "FAILED" }
    )

    foreach ($case in $cases) {

        @(
            "import sys"
            "print('SIMULATED ARCHIVE RESULT: $($case.Status)')"
            "sys.exit($($case.Code))"
        ) | Set-Content `
            -LiteralPath $testArchive `
            -Encoding ASCII

        $output = & powershell.exe `
            -NoProfile `
            -NonInteractive `
            -ExecutionPolicy RemoteSigned `
            -File $testRunner 2>&1

        $actualCode = $LASTEXITCODE
        $outputText = $output -join "`n"

        $statusMatch = $outputText.Contains(
            "ARCHIVE RUNNER: $($case.Status)"
        )

        $lockMatch = $outputText.Contains(
            "Archive lock: ACQUIRED"
        )

        $pendingMatch = $true

        if ($case.Code -eq 2) {
            $pendingMatch = (
                $outputText.Contains("Incomplete transfer deferred") -and
                -not $outputText.Contains("ARCHIVE RUNNER: FAILED")
            )
        }

        $passed = (
            ($actualCode -eq $case.Code) -and
            $statusMatch -and
            $lockMatch -and
            $pendingMatch
        )

        $results[$case.ID] = $passed

        $details += [PSCustomObject]@{
            Test = $case.ID
            ExpectedCode = $case.Code
            ActualCode = $actualCode
            ExpectedStatus = $case.Status
            Passed = $passed
        }

        Write-Host ""
        Write-Host "=== $($case.ID) ==="
        Write-Host $outputText
        Write-Host "Test Passed: $passed"
    }

    $results["PS05"] = (
        ((Get-FileHash $runner).Hash -eq $runnerHash) -and
        ((Get-FileHash $archive).Hash -eq $archiveHash)
    )

    $results["PS06"] = (
        (Get-Snapshot) -ceq $before
    )
}
finally {
    if (Test-Path -LiteralPath $temporary) {
        Remove-Item -LiteralPath $temporary -Recurse -Force
    }
}

$results["PS07"] = -not (
    Test-Path -LiteralPath $temporary
)

$stopwatch.Stop()

$passedCount = @(
    $results.Values | Where-Object { $_ -eq $true }
).Count

$failedCount = $results.Count - $passedCount

$status = if (
    $results.Count -eq 7 -and $failedCount -eq 0
) {
    "PASSED"
}
else {
    "FAILED"
}

$report = [ordered]@{
    timestamp = (Get-Date).ToString("o")
    test_type = "isolated_runner_exit_code_simulation"
    total_tests = $results.Count
    passed = $passedCount
    failed = $failedCount
    duration_seconds = $stopwatch.Elapsed.TotalSeconds
    status = $status
    checks = $results
    details = $details
}

$reportPath = Join-Path `
    (Join-Path $root "logs\scheduler") `
    ("runner_tests_" + (Get-Date -Format "yyyyMMdd_HHmmss_fffffff") + ".json")

$report | ConvertTo-Json -Depth 8 |
    Set-Content -LiteralPath $reportPath -Encoding UTF8

Write-Host ""
Write-Host "=== TEST RESULTS ==="

foreach ($key in $results.Keys) {
    $result = if ($results[$key]) { "PASSED" } else { "FAILED" }
    Write-Host "${key}: $result"
}

Write-Host ""
Write-Host "=== TEST SUMMARY ==="
Write-Host "Total Tests: $($results.Count)"
Write-Host "Passed: $passedCount"
Write-Host "Failed: $failedCount"
Write-Host "Report: $reportPath"
Write-Host "ARCHIVE RUNNER TESTS: $status"

if ($status -eq "PASSED") {
    exit 0
}

exit 1
