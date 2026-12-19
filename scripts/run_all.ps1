# Runs all three implementations over several kernel sizes and worker counts and compares outputs.
<#
.SYNOPSIS
Benchmarks hpf_seq, hpf_omp and hpf_mpi and checks every output against the hpf_seq output.

.DESCRIPTION
For each kernel size: runs hpf_seq, then hpf_omp with each thread count and hpf_mpi with each
process count (mpiexec -n). Each configuration runs -Repeats times; the median time is kept.
Every output is checked with scripts\compare.py against the sequential output.
Prints a table and writes it to <OutDir>\results.csv. MPI is skipped if hpf_mpi or mpiexec is missing.

.EXAMPLE
scripts\run_all.ps1 -Image data\input\dune_large.png

.EXAMPLE
scripts\run_all.ps1 -Image data\input\dune.png -Kernels 3 -Workers 1,2,3,4 -Repeats 5
#>
param(
    [Parameter(Mandatory = $true)][string]$Image,
    [string[]]$Kernels = @("3", "5", "7"),
    [string[]]$Workers = @("1", "2", "4", "8"),
    [int]$Repeats = 3,
    [string]$BuildDir = "build\Release",
    [string]$OutDir = "data\output\bench"
)

$root = Split-Path -Parent $PSScriptRoot

# "3,5,7" arrives as one string when the script is started with powershell -File, so split on commas.
function ConvertTo-IntList([string[]]$items) {
    return @($items | ForEach-Object { $_ -split ',' } | Where-Object { $_.Trim() } | ForEach-Object { [int]$_.Trim() })
}
$Kernels = ConvertTo-IntList $Kernels
$Workers = ConvertTo-IntList $Workers

function Resolve-FromRoot([string]$path) {
    if ([System.IO.Path]::IsPathRooted($path)) { return $path }
    return Join-Path $root $path
}

function Find-Exe([string]$dir, [string]$name) {
    foreach ($candidate in @("$name.exe", $name)) {
        $path = Join-Path $dir $candidate
        if (Test-Path $path -PathType Leaf) { return $path }
    }
    return $null
}

function Find-Command([string[]]$names, [string[]]$extraPaths) {
    foreach ($name in $names) {
        $found = Get-Command $name -ErrorAction SilentlyContinue | Select-Object -First 1
        if ($found) { return $found.Source }
    }
    foreach ($path in $extraPaths) {
        if ($path -and (Test-Path $path -PathType Leaf)) { return $path }
    }
    return $null
}

# Runs one program and returns the numbers it printed as a hashtable, e.g. @{ time = 12.3 }
# or @{ scatter = ..; compute = ..; gather = ..; total = .. } for MPI.
function Invoke-Filter([string]$exe, [string[]]$arguments) {
    $text = (& $exe @arguments 2>&1 | Out-String)
    if ($LASTEXITCODE -ne 0) { throw "$exe $($arguments -join ' ') failed (exit $LASTEXITCODE):`n$text" }
    $values = @{}
    foreach ($match in [regex]::Matches($text, '(\w+)=([0-9.]+(?:[eE][-+]?[0-9]+)?)\s')) {
        $values[$match.Groups[1].Value] = [double]$match.Groups[2].Value
    }
    if (-not ($values.ContainsKey("time") -or $values.ContainsKey("total"))) {
        throw "no time in the output of $exe :`n$text"
    }
    return $values
}

function Get-Median([double[]]$values) {
    $sorted = $values | Sort-Object
    $n = $sorted.Count
    if ($n % 2 -eq 1) { return $sorted[[int](($n - 1) / 2)] }
    return ($sorted[$n / 2 - 1] + $sorted[$n / 2]) / 2
}

# Runs a configuration -Repeats times and returns the median of each printed number.
function Measure-Filter([string]$exe, [string[]]$arguments) {
    $runs = @()
    for ($i = 0; $i -lt $Repeats; $i++) { $runs += , (Invoke-Filter $exe $arguments) }
    $median = @{}
    foreach ($key in $runs[0].Keys) { $median[$key] = Get-Median ($runs | ForEach-Object { $_[$key] }) }
    if (-not $median.ContainsKey("time")) { $median["time"] = $median["total"] }
    return $median
}

$imagePath = (Resolve-Path $Image -ErrorAction Stop).Path
$buildPath = Resolve-FromRoot $BuildDir
$outPath = Resolve-FromRoot $OutDir
New-Item -ItemType Directory -Force -Path $outPath | Out-Null

$seqExe = Find-Exe $buildPath "hpf_seq"
$ompExe = Find-Exe $buildPath "hpf_omp"
$mpiExe = Find-Exe $buildPath "hpf_mpi"
if (-not $seqExe) { throw "hpf_seq not found in $buildPath. Build first (README section 8)." }

$python = Find-Command @("python", "python3", "py") @()
$compare = Join-Path (Join-Path $root "scripts") "compare.py"
$mpiexec = Find-Command @("mpiexec") @(
    $(if ($env:MSMPI_BIN) { Join-Path $env:MSMPI_BIN "mpiexec.exe" }),
    "C:\Program Files\Microsoft MPI\Bin\mpiexec.exe")

if (-not $ompExe) { Write-Warning "hpf_omp not found in ${buildPath}: skipping OpenMP." }
if (-not $mpiExe) { Write-Warning "hpf_mpi not found in ${buildPath}: skipping MPI." }
elseif (-not $mpiexec) { Write-Warning "mpiexec not found (install MS-MPI): skipping MPI." }
if (-not $python) { Write-Warning "Python not found: outputs are not compared." }

function Test-Output([string]$reference, [string]$output) {
    if (-not $python) { return "not checked" }
    $text = (& $python $compare $reference $output 2>&1 | Out-String).Trim()
    if ($LASTEXITCODE -eq 0) { return "identical" }
    return $text
}

$imageName = [System.IO.Path]::GetFileNameWithoutExtension($imagePath)
$results = @()
Write-Host "Image: $imagePath   kernels: $($Kernels -join ',')   workers: $($Workers -join ',')   repeats: $Repeats"

foreach ($k in $Kernels) {
    $seqOut = Join-Path $outPath "${imageName}_seq_k$k.png"
    $seq = Measure-Filter $seqExe @($imagePath, $seqOut, "$k")
    $seqTime = $seq["time"]
    Write-Host ("K={0}  sequential           {1,10:N2} ms" -f $k, $seqTime)
    $results += [pscustomobject]@{
        Implementation = "sequential"; K = $k; Workers = 1; TimeMs = [math]::Round($seqTime, 2)
        Speedup = 1.0; ComputeMs = ""; Check = "reference"
    }

    if ($ompExe) {
        foreach ($n in $Workers) {
            $out = Join-Path $outPath "${imageName}_omp_k${k}_t$n.png"
            $r = Measure-Filter $ompExe @($imagePath, $out, "$k", "$n")
            $check = Test-Output $seqOut $out
            Write-Host ("K={0}  openmp  threads={1,-3} {2,10:N2} ms  {3,5:N2}x  {4}" -f $k, $n, $r["time"], ($seqTime / $r["time"]), $check)
            $results += [pscustomobject]@{
                Implementation = "openmp"; K = $k; Workers = $n; TimeMs = [math]::Round($r["time"], 2)
                Speedup = [math]::Round($seqTime / $r["time"], 2); ComputeMs = ""; Check = $check
            }
        }
    }

    if ($mpiExe -and $mpiexec) {
        foreach ($n in $Workers) {
            $out = Join-Path $outPath "${imageName}_mpi_k${k}_p$n.png"
            $r = Measure-Filter $mpiexec @("-n", "$n", $mpiExe, $imagePath, $out, "$k")
            $check = Test-Output $seqOut $out
            # The scatter/compute/gather breakdown is shown only if hpf_mpi prints it.
            $breakdown = ""
            $computeMs = ""
            if ($r.ContainsKey("compute")) {
                $breakdown = "  (scatter {0:N2}, compute {1:N2}, gather {2:N2})" -f $r["scatter"], $r["compute"], $r["gather"]
                $computeMs = [math]::Round($r["compute"], 2)
            }
            Write-Host ("K={0}  mpi     procs={1,-5} {2,10:N2} ms  {3,5:N2}x  {4}{5}" -f `
                $k, $n, $r["time"], ($seqTime / $r["time"]), $check, $breakdown)
            $results += [pscustomobject]@{
                Implementation = "mpi"; K = $k; Workers = $n; TimeMs = [math]::Round($r["time"], 2)
                Speedup = [math]::Round($seqTime / $r["time"], 2); ComputeMs = $computeMs; Check = $check
            }
        }
    }
}

$csv = Join-Path $outPath "results.csv"
$results | Export-Csv -NoTypeInformation -Path $csv
Write-Host ($results | Format-Table -AutoSize | Out-String -Width 200)
Write-Host "Saved $csv"

$failed = @($results | Where-Object { $_.Check -ne "identical" -and $_.Check -ne "reference" -and $_.Check -ne "not checked" })
if ($failed.Count -gt 0) {
    Write-Warning "$($failed.Count) output(s) differ from the sequential output."
    exit 1
}
