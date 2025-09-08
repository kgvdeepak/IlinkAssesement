#!/usr/bin/env powershell

# ILink Exam Portal Docker Deployment Script
# This script builds and deploys the exam portal with SQLite concurrency improvements

param(
    [Parameter()]
    [ValidateSet("dev", "prod")]
    [string]$Environment = "dev",
    
    [Parameter()]
    [switch]$Build = $false,
    
    [Parameter()]
    [switch]$Logs = $false,
    
    [Parameter()]
    [switch]$Stop = $false,
    
    [Parameter()]
    [switch]$Clean = $false,
    
    [Parameter()]
    [switch]$Test = $false
)

$ErrorActionPreference = "Stop"

Write-Host "🚀 ILink Exam Portal Deployment Script" -ForegroundColor Green
Write-Host "Environment: $Environment" -ForegroundColor Yellow

# Function to check if Docker is running
function Test-DockerRunning {
    try {
        docker version | Out-Null
        return $true
    }
    catch {
        Write-Host "❌ Docker is not running. Please start Docker Desktop." -ForegroundColor Red
        exit 1
    }
}

# Function to check if .env file exists
function Test-EnvFile {
    if (-not (Test-Path ".env")) {
        Write-Host "⚠️  .env file not found. Creating from template..." -ForegroundColor Yellow
        if (Test-Path ".env.example") {
            Copy-Item ".env.example" ".env"
        } else {
            # Create basic .env file
            @"
SECRET_KEY=your-super-secret-key-change-this-in-production-32-chars-long
FLASK_ENV=production
AZURE_STORAGE_CONNECTION_STRING=your-azure-storage-connection-string
AZURE_CONTAINER_NAME=exam-portal-data
FROM_EMAIL=your-exam-portal@company.com
SMTP_HOST=smtp.gmail.com
SMTP_PORT=587
SMTP_USER=your-email@gmail.com
SMTP_PASS=your-app-password
"@ | Out-File -FilePath ".env" -Encoding UTF8
        }
        Write-Host "📝 Please edit .env file with your actual configuration values" -ForegroundColor Cyan
        Write-Host "   Required: AZURE_STORAGE_CONNECTION_STRING, SMTP_PASS" -ForegroundColor Cyan
        Read-Host "Press Enter after updating .env file"
    }
}

# Function to build the application
function Build-Application {
    Write-Host "🔨 Building Docker image..." -ForegroundColor Cyan
    
    if ($Environment -eq "prod") {
        docker-compose -f docker-compose.prod.yml build --no-cache
    } else {
        docker-compose build --no-cache
    }
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ Build completed successfully" -ForegroundColor Green
    } else {
        Write-Host "❌ Build failed" -ForegroundColor Red
        exit 1
    }
}

# Function to start the application
function Start-Application {
    Write-Host "🚀 Starting application..." -ForegroundColor Cyan
    
    if ($Environment -eq "prod") {
        docker-compose -f docker-compose.prod.yml up -d
        Write-Host "🌐 Production application starting..." -ForegroundColor Green
        $port = "80"
    } else {
        docker-compose up -d
        $port = "5005"
    }
    
    Write-Host "🌐 Application will be available at http://localhost:$port" -ForegroundColor Green
    
    # Wait for application to be ready
    Write-Host "⏳ Waiting for application to be ready..." -ForegroundColor Yellow
    $timeout = 60
    $elapsed = 0
    $testUrl = "http://localhost:$port"
    
    do {
        try {
            $response = Invoke-WebRequest -Uri $testUrl -TimeoutSec 5 -ErrorAction SilentlyContinue
            if ($response.StatusCode -eq 200) {
                Write-Host ""
                Write-Host "✅ Application is ready!" -ForegroundColor Green
                break
            }
        }
        catch {
            # Continue waiting
        }
        
        Start-Sleep -Seconds 2
        $elapsed += 2
        Write-Host "." -NoNewline
        
    } while ($elapsed -lt $timeout)
    
    if ($elapsed -ge $timeout) {
        Write-Host ""
        Write-Host "⚠️  Application startup timeout. Check logs with: ./deploy.ps1 -Logs" -ForegroundColor Yellow
    }
}

# Function to stop the application
function Stop-Application {
    Write-Host "🛑 Stopping application..." -ForegroundColor Yellow
    
    if ($Environment -eq "prod") {
        docker-compose -f docker-compose.prod.yml down
    } else {
        docker-compose down
    }
    
    Write-Host "✅ Application stopped" -ForegroundColor Green
}

# Function to show logs
function Show-Logs {
    Write-Host "� Showing application logs..." -ForegroundColor Cyan
    
    if ($Environment -eq "prod") {
        docker-compose -f docker-compose.prod.yml logs -f
    } else {
        docker-compose logs -f
    }
}

# Function to clean up
function Clean-Application {
    Write-Host "🧹 Cleaning up Docker resources..." -ForegroundColor Yellow
    
    Stop-Application
    
    # Remove images
    docker rmi ilink-examportal_ilink-assessment -f 2>$null
    
    # Remove volumes (with confirmation)
    $confirm = Read-Host "⚠️  Remove persistent data volumes? (y/N)"
    if ($confirm -eq "y" -or $confirm -eq "Y") {
        docker volume rm ilink-examportal_session-data 2>$null
        docker volume rm ilink-examportal_temp-data 2>$null
        Write-Host "🗑️  Volumes removed" -ForegroundColor Green
    }
    
    # Clean up unused Docker resources
    docker system prune -f
    Write-Host "✅ Cleanup completed" -ForegroundColor Green
}

# Function to run concurrency tests
function Test-Concurrency {
    Write-Host "🧪 Running SQLite concurrency tests..." -ForegroundColor Cyan
    
    $containerName = if ($Environment -eq "prod") { "ilink-nginx" } else { "ILink-Assessment" }
    
    docker exec $containerName python test_concurrency.py
    
    if ($LASTEXITCODE -eq 0) {
        Write-Host "✅ Concurrency tests passed!" -ForegroundColor Green
    } else {
        Write-Host "❌ Concurrency tests failed" -ForegroundColor Red
    }
}

# Main execution
try {
    Test-DockerRunning
    
    if ($Clean) {
        Clean-Application
        return
    }
    
    if ($Stop) {
        Stop-Application
        return
    }
    
    if ($Logs) {
        Show-Logs
        return
    }
    
    if ($Test) {
        Test-Concurrency
        return
    }
    
    Test-EnvFile
    
    if ($Build) {
        Build-Application
    }
    
    Start-Application
    
    Write-Host ""
    Write-Host "🎉 Deployment completed successfully!" -ForegroundColor Green
    Write-Host ""
    Write-Host "📖 Available commands:" -ForegroundColor Cyan
    Write-Host "  View logs:     ./deploy.ps1 -Logs" -ForegroundColor White
    Write-Host "  Stop app:      ./deploy.ps1 -Stop" -ForegroundColor White
    Write-Host "  Rebuild:       ./deploy.ps1 -Build" -ForegroundColor White
    Write-Host "  Production:    ./deploy.ps1 -Environment prod" -ForegroundColor White
    Write-Host "  Test:          ./deploy.ps1 -Test" -ForegroundColor White
    Write-Host "  Clean up:      ./deploy.ps1 -Clean" -ForegroundColor White
    Write-Host ""
    Write-Host "🔍 Features:" -ForegroundColor Cyan
    Write-Host "  ✅ SQLite concurrency safety with WAL mode" -ForegroundColor Green
    Write-Host "  ✅ Automatic retry logic for database conflicts" -ForegroundColor Green
    Write-Host "  ✅ Azure Storage integration" -ForegroundColor Green
    Write-Host "  ✅ Production-ready with NGINX (prod mode)" -ForegroundColor Green
    
}
catch {
    Write-Host "❌ Deployment failed: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}
