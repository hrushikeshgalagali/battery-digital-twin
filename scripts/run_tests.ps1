# Run tests (from project root)
Write-Host "Running pytest..." -ForegroundColor Cyan
Set-Location backend
python -m pytest tests/ -v
Set-Location ..
