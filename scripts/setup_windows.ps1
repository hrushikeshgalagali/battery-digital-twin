# PowerShell setup script for Battery Digital Twin (Windows)
# Run from project root: .\scripts\setup_windows.ps1

Write-Host "Battery Digital Twin — Windows Setup" -ForegroundColor Cyan
Write-Host "======================================" -ForegroundColor Cyan

# Create output directories
$dirs = @("data\experiments", "data\example_inputs", "models")
foreach ($d in $dirs) {
    New-Item -ItemType Directory -Force -Path $d | Out-Null
    Write-Host "  [OK] $d" -ForegroundColor Green
}

# Backend
Write-Host "`nInstalling Python dependencies..." -ForegroundColor Yellow
Set-Location backend
pip install -r requirements.txt
Set-Location ..

# Frontend
Write-Host "`nInstalling frontend dependencies..." -ForegroundColor Yellow
Set-Location frontend
npm install
Set-Location ..

Write-Host "`nSetup complete!" -ForegroundColor Green
Write-Host "`nTo start development servers:"
Write-Host "  Backend:  cd backend && uvicorn app.main:app --reload --port 8000"
Write-Host "  Frontend: cd frontend && npm run dev"
Write-Host "`nThen open: http://localhost:5173"
