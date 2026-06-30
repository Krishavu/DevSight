# DevSight Setup Script for Windows (PowerShell)

Write-Host "=== DevSight AI Code Review System Setup ===" -ForegroundColor Cyan
Write-Host ""

# Check if Python is available
$pythonCmd = Get-Command python -ErrorAction SilentlyContinue
if (-not $pythonCmd) {
    Write-Host "Error: Python is not installed" -ForegroundColor Red
    exit 1
}

$pythonVersion = & python --version
Write-Host "Found: $pythonVersion"

# Create virtual environment for AI Engine
Write-Host ""
Write-Host "Creating Python virtual environment..." -ForegroundColor Yellow
Set-Location ai_engine
python -m venv venv

# Activate virtual environment
Write-Host "Activating virtual environment..." -ForegroundColor Yellow
& .\venv\Scripts\Activate.ps1

# Install dependencies
Write-Host "Installing Python dependencies..." -ForegroundColor Yellow
python -m pip install --upgrade pip
pip install -r requirements.txt

Write-Host ""
Write-Host "✅ Python environment setup complete!" -ForegroundColor Green
Write-Host ""

# Deactivate virtual environment
deactivate
Set-Location ..

# Check if Docker is installed
Write-Host "Checking Docker installation..." -ForegroundColor Yellow
$dockerCmd = Get-Command docker -ErrorAction SilentlyContinue
if (-not $dockerCmd) {
    Write-Host "⚠️  Warning: Docker is not installed" -ForegroundColor Yellow
    Write-Host "   Please install Docker Desktop to run the full system" -ForegroundColor Yellow
} else {
    Write-Host "✅ Docker is installed" -ForegroundColor Green
}

# Check if .env file exists
Write-Host ""
if (-not (Test-Path .env)) {
    Write-Host "⚠️  .env file not found" -ForegroundColor Yellow
    Write-Host "   Copying .env.example to .env..." -ForegroundColor Yellow
    Copy-Item .env.example .env
    Write-Host "   ⚠️  Please edit .env and add your API keys before running!" -ForegroundColor Yellow
} else {
    Write-Host "✅ .env file exists" -ForegroundColor Green
}

Write-Host ""
Write-Host "=== Setup Complete ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "Next steps:"
Write-Host "1. Edit .env and add your API keys (GITHUB_TOKEN, GROQ_API_KEY, TAVILY_API_KEY)"
Write-Host "2. Start services: docker-compose up -d"
Write-Host "3. Check status: docker-compose ps"
Write-Host "4. View logs: docker-compose logs -f"
Write-Host ""
Write-Host "Access points:"
Write-Host "- AI Engine API: http://localhost:8000"
Write-Host "- API Docs: http://localhost:8000/docs"
Write-Host "- Dashboard: http://localhost:3000"
Write-Host "- N8N: http://localhost:5678 (admin/admin)"
Write-Host ""
