# Starts the High-Pass Filter GUI. On the first run it installs the Python packages the GUI needs.
Set-Location $PSScriptRoot

$py = $null
foreach ($candidate in @(@("python"), @("py", "-3"))) {
    & $candidate[0] $candidate[1..9] -c "import sys" 2>$null
    if ($LASTEXITCODE -eq 0) { $py = $candidate; break }
}
if (-not $py) {
    Write-Host "Python 3 was not found. Install it from https://www.python.org/downloads/"
    Write-Host 'and tick "Add python.exe to PATH" during setup, then run this script again.'
    exit 1
}

& $py[0] $py[1..9] -c "import customtkinter, PIL" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Installing the GUI packages, first run only..."
    & $py[0] $py[1..9] -m pip install -r gui\requirements.txt
    & $py[0] $py[1..9] -c "import customtkinter, PIL" 2>$null
    if ($LASTEXITCODE -ne 0) {
        Write-Host "Could not install the packages. Check the error above, then run:"
        Write-Host "    python -m pip install -r gui\requirements.txt"
        exit 1
    }
}

& $py[0] $py[1..9] gui\app.py
