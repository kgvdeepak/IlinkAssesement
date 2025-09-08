@echo off
REM ILink Exam Portal ACR Deployment Script (Windows Batch)
REM This script builds and pushes the Docker image to Azure Container Registry

setlocal enabledelayedexpansion

REM Default values
set ACR_NAME=ilinkexamportalacr
set IMAGE_NAME=ilink-exam-portal
set TAG=latestportal
set VERSION=
set SKIP_BUILD=false
set SKIP_PUSH=false
set FORCE=false

echo.
echo 🚀 ILink Exam Portal ACR Deployment
echo ACR: %ACR_NAME%
echo Image: %IMAGE_NAME%
echo Tag: %TAG%
echo.

REM Check if Azure CLI is installed
az version >nul 2>&1
if errorlevel 1 (
    echo ❌ Azure CLI is not installed. Please install it first.
    echo Download from: https://docs.microsoft.com/en-us/cli/azure/install-azure-cli
    exit /b 1
)
echo ✅ Azure CLI is available

REM Check if Docker is running
docker version >nul 2>&1
if errorlevel 1 (
    echo ❌ Docker is not running. Please start Docker Desktop.
    exit /b 1
)
echo ✅ Docker is running

REM Check Azure login status
az account show >nul 2>&1
if errorlevel 1 (
    echo ⚠️  Not logged in to Azure. Please login...
    az login
    if errorlevel 1 (
        echo ❌ Failed to login to Azure
        exit /b 1
    )
)
for /f "tokens=*" %%i in ('az account show --query user.name -o tsv 2^>nul') do set AZURE_USER=%%i
echo ✅ Logged in to Azure as: !AZURE_USER!

REM Login to ACR
echo.
echo 🔐 Logging in to ACR: %ACR_NAME%...
az acr login --name %ACR_NAME%
if errorlevel 1 (
    echo ❌ Failed to login to ACR: %ACR_NAME%
    echo Make sure the ACR exists and you have access permissions
    exit /b 1
)
echo ✅ Successfully logged in to ACR

REM Construct full image name
set FULL_IMAGE_NAME=%ACR_NAME%.azurecr.io/%IMAGE_NAME%:%TAG%

echo.
echo 📋 Deployment Summary:
echo   Registry: %ACR_NAME%.azurecr.io
echo   Image: %IMAGE_NAME%
echo   Tag: %TAG%
echo   Full Name: %FULL_IMAGE_NAME%

REM Confirm before proceeding
if /i not "%FORCE%"=="true" (
    echo.
    set /p CONFIRMATION=⚠️  This will build and push the image to ACR. Continue? (y/N): 
    if /i not "!CONFIRMATION!"=="y" (
        echo ❌ Deployment cancelled by user
        exit /b 0
    )
)

echo.
echo 🚀 Starting deployment...

REM Build image
if /i not "%SKIP_BUILD%"=="true" (
    echo.
    echo 🔨 Building Docker image: %FULL_IMAGE_NAME%...
    docker build -t %FULL_IMAGE_NAME% . --no-cache
    if errorlevel 1 (
        echo ❌ Failed to build Docker image
        exit /b 1
    )
    echo ✅ Successfully built Docker image
) else (
    echo ⏭️  Skipping build
)

REM Push image
if /i not "%SKIP_PUSH%"=="true" (
    echo.
    echo 📤 Pushing Docker image: %FULL_IMAGE_NAME%...
    docker push %FULL_IMAGE_NAME%
    if errorlevel 1 (
        echo ❌ Failed to push Docker image
        exit /b 1
    )
    echo ✅ Successfully pushed Docker image
) else (
    echo ⏭️  Skipping push
)

echo.
echo 🎉 Deployment completed successfully!
echo.
echo 📍 Image location:
echo   %FULL_IMAGE_NAME%
echo.
echo 💡 Next steps:
echo   • Update your Azure Container Apps or AKS deployment to use the new image
echo   • Verify the deployment in Azure Portal
echo   • Check application logs after deployment

endlocal
