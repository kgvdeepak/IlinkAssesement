# PowerShell deployment script for Ilink Exam Portal
# This script sets up the application for development/production

Write-Host "Starting deployment of Ilink Exam Portal..." -ForegroundColor Green

# Check if virtual environment exists
if (-not (Test-Path "venv")) {
    Write-Host "Creating virtual environment..." -ForegroundColor Yellow
    python -m venv venv
}

# Activate virtual environment
Write-Host "Activating virtual environment..." -ForegroundColor Yellow
& "venv\Scripts\Activate.ps1"

# Install dependencies
Write-Host "Installing dependencies..." -ForegroundColor Yellow
pip install -r requirements.txt

# Set up environment variables
if (-not (Test-Path ".env")) {
    Write-Host "Creating .env file from template..." -ForegroundColor Yellow
    Copy-Item ".env.example" ".env"
    Write-Host "Please edit .env file with your configuration before running the application." -ForegroundColor Red
}

# Initialize database
Write-Host "Setting up database..." -ForegroundColor Yellow
python manage_db.py setup

Write-Host "Deployment completed successfully!" -ForegroundColor Green
Write-Host "To start the application, run: python run.py" -ForegroundColor Cyan
Write-Host "Or for production: gunicorn -w 4 -b 0.0.0.0:5000 run:app" -ForegroundColor Cyan
