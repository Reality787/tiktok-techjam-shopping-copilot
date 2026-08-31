param(
    [Parameter(Mandatory = $true)][string]$Variant,
    [Parameter(Mandatory = $true)][string]$PythonPath,
    [Parameter(Mandatory = $true)][string]$ProjectRoot,
    [Parameter(Mandatory = $true)][string]$EvaluatorOutput,
    [Parameter(Mandatory = $true)][string]$MeasurementOutput
)

$ErrorActionPreference = "Stop"
$env:CUDA_VISIBLE_DEVICES = "-1"
$env:TOKENIZERS_PARALLELISM = "false"

$measurementDirectory = Split-Path -Parent $MeasurementOutput
New-Item -ItemType Directory -Path $measurementDirectory -Force | Out-Null
$stdoutPath = Join-Path $measurementDirectory ("{0}_evaluator_stdout.log" -f $Variant)
$stderrPath = Join-Path $measurementDirectory ("{0}_evaluator_stderr.log" -f $Variant)

$arguments = @(
    "-m",
    "evaluator.local_evaluator",
    "--output",
    $EvaluatorOutput
)
$stopwatch = [System.Diagnostics.Stopwatch]::StartNew()
$process = Start-Process `
    -FilePath $PythonPath `
    -ArgumentList $arguments `
    -WorkingDirectory $ProjectRoot `
    -WindowStyle Hidden `
    -RedirectStandardOutput $stdoutPath `
    -RedirectStandardError $stderrPath `
    -PassThru

$peakWorkingSet = [int64]0
while (-not $process.HasExited) {
    try {
        $process.Refresh()
        if ($process.PeakWorkingSet64 -gt $peakWorkingSet) {
            $peakWorkingSet = $process.PeakWorkingSet64
        }
    }
    catch {
        # The process can exit between HasExited and Refresh.
    }
    Start-Sleep -Milliseconds 50
}
$process.WaitForExit()
$stopwatch.Stop()
try {
    $process.Refresh()
    if ($process.PeakWorkingSet64 -gt $peakWorkingSet) {
        $peakWorkingSet = $process.PeakWorkingSet64
    }
}
catch {
}

$measurement = [ordered]@{
    variant = $Variant
    command = "$PythonPath -m evaluator.local_evaluator --output $EvaluatorOutput"
    cpu_only_controls = [ordered]@{
        CUDA_VISIBLE_DEVICES = $env:CUDA_VISIBLE_DEVICES
    }
    exit_code = $process.ExitCode
    wall_time_seconds = [math]::Round($stopwatch.Elapsed.TotalSeconds, 6)
    peak_working_set_mib = [math]::Round($peakWorkingSet / 1MB, 3)
    memory_method = "PowerShell polling of Process.PeakWorkingSet64 at 50 ms"
    evaluator_output = $EvaluatorOutput
    stdout_log = $stdoutPath
    stderr_log = $stderrPath
}
$measurement | ConvertTo-Json -Depth 5 | Set-Content -LiteralPath $MeasurementOutput -Encoding utf8
$measurement | ConvertTo-Json -Depth 5

if ($process.ExitCode -ne 0) {
    exit $process.ExitCode
}
