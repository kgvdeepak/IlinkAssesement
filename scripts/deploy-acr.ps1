#!/usr/bin/env powershell

# ILink Exam Portal ACR Deployment Script
# This script builds and pushes the Docker image to Azure Container Registry

param(
    [Parameter()]
    [string]$ACRName = "ilinkexamportalacr",
    
    [Parameter()]
    [string]$ImageName = "ilink-exam-portal",
      [Parameter()]
    [string]$Tag = "latestportal",
    
    [Parameter()]
    [string]$Version = "",
    
    [Parameter()]
    [switch]$SkipBuild = $false,
    
    [Parameter()]
    [switch]$SkipPush = $false,
    
    [Parameter()]
    [switch]$Force = $false
)

$ErrorActionPreference = "Stop"

Write-Host "🚀 ILink Exam Portal ACR Deployment" -ForegroundColor Green
Write-Host "ACR: $ACRName" -ForegroundColor Yellow
Write-Host "Image: $ImageName" -ForegroundColor Yellow
Write-Host "Tag: $Tag" -ForegroundColor Yellow

# Function to check if Azure CLI is installed
function Test-AzureCLI {
    try {
        az version | Out-Null
        Write-Host "✅ Azure CLI is available" -ForegroundColor Green
        return $true
    }
    catch {
        Write-Host "❌ Azure CLI is not installed. Please install it first." -ForegroundColor Red
        Write-Host "Download from: https://docs.microsoft.com/en-us/cli/azure/install-azure-cli" -ForegroundColor Cyan
        exit 1
    }
}

# Function to check if Docker is running
function Test-DockerRunning {
    try {
        docker version | Out-Null
        Write-Host "✅ Docker is running" -ForegroundColor Green
        return $true
    }
    catch {
        Write-Host "❌ Docker is not running. Please start Docker Desktop." -ForegroundColor Red
        exit 1
    }
}

# Function to check Azure login status
function Test-AzureLogin {
    try {
        $account = az account show 2>$null | ConvertFrom-Json
        if ($account) {
            Write-Host "✅ Logged in to Azure as: $($account.user.name)" -ForegroundColor Green
            return $true
        }
    }
    catch {
        # Fall through to login prompt
    }
    
    Write-Host "⚠️  Not logged in to Azure. Please login..." -ForegroundColor Yellow
    try {
        az login
        Write-Host "✅ Successfully logged in to Azure" -ForegroundColor Green
        return $true
    }
    catch {
        Write-Host "❌ Failed to login to Azure" -ForegroundColor Red
        exit 1
    }
}

# Function to login to ACR
function Connect-ACR {
    param($ACRName)
    
    Write-Host "🔐 Logging in to ACR: $ACRName..." -ForegroundColor Blue
    try {
        az acr login --name $ACRName
        Write-Host "✅ Successfully logged in to ACR" -ForegroundColor Green
        return $true
    }
    catch {
        Write-Host "❌ Failed to login to ACR: $ACRName" -ForegroundColor Red
        Write-Host "Make sure the ACR exists and you have access permissions" -ForegroundColor Yellow
        exit 1
    }
}

# Function to build Docker image
function Build-DockerImage {
    param($FullImageName)
    
    Write-Host "🔨 Building Docker image: $FullImageName..." -ForegroundColor Blue
    
    # Change to project root directory
    $projectRoot = Split-Path -Parent $PSScriptRoot
    Push-Location $projectRoot
    
    try {
        # Build the image
        docker build -t $FullImageName . --no-cache
        
        if ($LASTEXITCODE -eq 0) {
            Write-Host "✅ Successfully built Docker image" -ForegroundColor Green
        } else {
            throw "Docker build failed with exit code $LASTEXITCODE"
        }
    }
    catch {
        Write-Host "❌ Failed to build Docker image: $_" -ForegroundColor Red
        Pop-Location
        exit 1
    }
    finally {
        Pop-Location
    }
}

# Function to push Docker image
function Push-DockerImage {
    param($FullImageName)
    
    Write-Host "📤 Pushing Docker image: $FullImageName..." -ForegroundColor Blue
    
    try {
        docker push $FullImageName
        
        if ($LASTEXITCODE -eq 0) {
            Write-Host "✅ Successfully pushed Docker image" -ForegroundColor Green
        } else {
            throw "Docker push failed with exit code $LASTEXITCODE"
        }
    }
    catch {
        Write-Host "❌ Failed to push Docker image: $_" -ForegroundColor Red
        exit 1
    }
}

# Function to tag image with version
function Add-VersionTag {
    param($FullImageName, $VersionTag)
    
    Write-Host "🏷️  Tagging image with version: $VersionTag..." -ForegroundColor Blue
    
    try {
        $versionImageName = $FullImageName -replace ":$Tag", ":$VersionTag"
        docker tag $FullImageName $versionImageName
        
        if ($LASTEXITCODE -eq 0) {
            Write-Host "✅ Successfully tagged image: $versionImageName" -ForegroundColor Green
            return $versionImageName
        } else {
            throw "Docker tag failed with exit code $LASTEXITCODE"
        }
    }
    catch {
        Write-Host "❌ Failed to tag Docker image: $_" -ForegroundColor Red
        exit 1
    }
}

# Main execution
try {
    Write-Host "`n🔍 Pre-flight checks..." -ForegroundColor Cyan
    
    # Check prerequisites
    Test-AzureCLI
    Test-DockerRunning
    Test-AzureLogin
    Connect-ACR -ACRName $ACRName
    
    # Construct full image name
    $FullImageName = "$ACRName.azurecr.io/$ImageName`:$Tag"
    
    Write-Host "`n📋 Deployment Summary:" -ForegroundColor Cyan
    Write-Host "  Registry: $ACRName.azurecr.io" -ForegroundColor White
    Write-Host "  Image: $ImageName" -ForegroundColor White
    Write-Host "  Tag: $Tag" -ForegroundColor White
    Write-Host "  Full Name: $FullImageName" -ForegroundColor White
    
    if ($Version) {
        Write-Host "  Version Tag: $Version" -ForegroundColor White
    }
    
    # Confirm before proceeding (unless Force is used)
    if (-not $Force) {
        Write-Host "`n⚠️  This will build and push the image to ACR. Continue? (y/N): " -ForegroundColor Yellow -NoNewline
        $confirmation = Read-Host
        if ($confirmation -ne 'y' -and $confirmation -ne 'Y') {
            Write-Host "❌ Deployment cancelled by user" -ForegroundColor Red
            exit 0
        }
    }
    
    Write-Host "`n🚀 Starting deployment..." -ForegroundColor Cyan
    
    # Build image
    if (-not $SkipBuild) {
        Build-DockerImage -FullImageName $FullImageName
    } else {
        Write-Host "⏭️  Skipping build (--SkipBuild specified)" -ForegroundColor Yellow
    }
    
    # Add version tag if specified
    $versionImageName = $null
    if ($Version) {
        $versionImageName = Add-VersionTag -FullImageName $FullImageName -VersionTag $Version
    }
    
    # Push images
    if (-not $SkipPush) {
        Push-DockerImage -FullImageName $FullImageName
        
        if ($versionImageName) {
            Push-DockerImage -FullImageName $versionImageName
        }
    } else {
        Write-Host "⏭️  Skipping push (--SkipPush specified)" -ForegroundColor Yellow
    }
    
    Write-Host "`n🎉 Deployment completed successfully!" -ForegroundColor Green
    Write-Host "`n📍 Image locations:" -ForegroundColor Cyan
    Write-Host "  Latest: $FullImageName" -ForegroundColor White
    
    if ($versionImageName) {
        Write-Host "  Version: $versionImageName" -ForegroundColor White
    }
    
    Write-Host "`n💡 Next steps:" -ForegroundColor Cyan
    Write-Host "  • Update your Azure Container Apps or AKS deployment to use the new image" -ForegroundColor White
    Write-Host "  • Verify the deployment in Azure Portal" -ForegroundColor White
    Write-Host "  • Check application logs after deployment" -ForegroundColor White
    
}
catch {
    Write-Host "`n❌ Deployment failed: $_" -ForegroundColor Red
    exit 1
}
