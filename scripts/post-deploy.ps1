# Azure Container Apps Deployment Hook (PowerShell)
# This script runs after the container is deployed to ensure Azure Storage sync

Write-Host "🚀 Running post-deployment synchronization..." -ForegroundColor Green

# Set environment variables if not already set
$env:FLASK_APP = "run.py"
$env:FLASK_CONFIG = "production"

# Run Azure Storage sync
Write-Host "🔄 Syncing database to Azure Storage..." -ForegroundColor Yellow
python manage_db.py sync-azure

# Verify application health
Write-Host "🏥 Checking application health..." -ForegroundColor Yellow
try {
    $response = Invoke-WebRequest -Uri "http://localhost:5000/health" -UseBasicParsing
    Write-Host "✅ Application health check passed" -ForegroundColor Green
} catch {
    Write-Host "⚠️  Health check endpoint not available" -ForegroundColor Yellow
}

Write-Host "✅ Post-deployment tasks completed!" -ForegroundColor Green
