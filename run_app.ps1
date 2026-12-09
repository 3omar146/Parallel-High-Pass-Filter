# Launches the High-Pass Filter desktop GUI.
Set-Location $PSScriptRoot
python -c "import customtkinter, PIL" 2>$null
if ($LASTEXITCODE -ne 0) {
    Write-Host "Missing GUI packages. Install them once with:"
    Write-Host "    python -m pip install -r gui\requirements.txt"
    exit 1
}
python gui\app.py
