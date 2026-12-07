$ErrorActionPreference = "Stop"

$Root = $PSScriptRoot
$Src = Join-Path $Root "src"

if (-not (Test-Path (Join-Path $Src "memtrace\__init__.py"))) {
    throw "找不到源码目录：$Src"
}

$VersionCheck = 'import sys; raise SystemExit(0 if sys.version_info >= (3, 10) else 1)'
$PythonExe = $env:AGENT_JOSHU_PYTHON
$PythonPrefix = @()

function Test-Python {
    param([string]$Exe, [string[]]$Prefix)
    & $Exe @Prefix -c $VersionCheck 2>$null
    return $LASTEXITCODE -eq 0
}

if ($PythonExe) {
    if (-not (Test-Python -Exe $PythonExe -Prefix $PythonPrefix)) {
        throw "AGENT_JOSHU_PYTHON 不是可用的 Python 3.10+：$PythonExe"
    }
} else {
    $candidates = @(
        @{ Exe = "python"; Prefix = @() },
        @{ Exe = "py"; Prefix = @("-3") }
    )
    foreach ($candidate in $candidates) {
        if (-not (Get-Command $candidate.Exe -ErrorAction SilentlyContinue)) {
            continue
        }
        if (Test-Python -Exe $candidate.Exe -Prefix $candidate.Prefix) {
            $PythonExe = $candidate.Exe
            $PythonPrefix = $candidate.Prefix
            break
        }
    }
}

if (-not $PythonExe) {
    throw "需要 Python 3.10+；可设置 AGENT_JOSHU_PYTHON 指向解释器"
}

$OldPythonPath = $env:PYTHONPATH
if ($OldPythonPath) {
    $env:PYTHONPATH = $Src + [IO.Path]::PathSeparator + $OldPythonPath
} else {
    $env:PYTHONPATH = $Src
}
$env:PYTHONUTF8 = "1"
$env:PYTHONIOENCODING = "utf-8"

& $PythonExe @PythonPrefix -m memtrace bootstrap --agents auto --scope auto @args
exit $LASTEXITCODE
