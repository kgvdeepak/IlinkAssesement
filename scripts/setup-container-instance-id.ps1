# Container Instance ID Setup Script for Azure Container Apps (PowerShell)
# This script helps configure the CONTAINER_INSTANCE_ID environment variable

Write-Host "=== Container Instance ID Setup for Azure Container Apps ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "This script helps you configure the CONTAINER_INSTANCE_ID environment variable"
Write-Host "to prevent session bleeding between container instances."
Write-Host ""

# Check if we're running in Azure Container Apps
if ($env:CONTAINER_APP_NAME -or $env:WEBSITE_SITE_NAME) {
    Write-Host "✅ Detected Azure Container App environment" -ForegroundColor Green
    
    # Generate a unique instance ID if not set
    if (-not $env:CONTAINER_INSTANCE_ID) {
        # Use a combination of hostname and a random string for uniqueness
        $hostname = $env:COMPUTERNAME
        if (-not $hostname) { $hostname = "unknown" }
        $randomId = [System.Guid]::NewGuid().ToString().Split('-')[0]
        $env:CONTAINER_INSTANCE_ID = "$hostname-$randomId"
        Write-Host "🆔 Generated Container Instance ID: $env:CONTAINER_INSTANCE_ID" -ForegroundColor Yellow
    } else {
        Write-Host "🆔 Using existing Container Instance ID: $env:CONTAINER_INSTANCE_ID" -ForegroundColor Yellow
    }
} else {
    Write-Host "🔧 Local development environment detected" -ForegroundColor Blue
    if (-not $env:CONTAINER_INSTANCE_ID) {
        $env:CONTAINER_INSTANCE_ID = "dev-local"
        Write-Host "🆔 Using development Container Instance ID: $env:CONTAINER_INSTANCE_ID" -ForegroundColor Yellow
    }
}

Write-Host ""
Write-Host "=== Setup Complete ===" -ForegroundColor Cyan
Write-Host ""
Write-Host "To configure this in Azure Container Apps:" -ForegroundColor White
Write-Host "1. Go to Azure Portal > Container Apps > Your App > Configuration"
Write-Host "2. Add environment variable:"
Write-Host "   Name: CONTAINER_INSTANCE_ID"
Write-Host "   Value: `$(hostname)-`$([System.Guid]::NewGuid().ToString().Split('-')[0])"
Write-Host ""
Write-Host "Or use Azure CLI:" -ForegroundColor White
Write-Host "az containerapp update \\" -ForegroundColor Gray
Write-Host "  --name your-app-name \\" -ForegroundColor Gray
Write-Host "  --resource-group your-resource-group \\" -ForegroundColor Gray
Write-Host "  --set-env-vars CONTAINER_INSTANCE_ID=`"`$(hostname)-`$([System.Guid]::NewGuid().ToString().Split('-')[0])`"" -ForegroundColor Gray
Write-Host ""
