# Azure AD App Registration Update Script
# This script adds localhost redirect URI to your Azure AD app registration

# Azure AD App Details
$ClientId = "028f0668-24da-431f-a75f-239ce4043f7e"
$TenantId = "a8e5d571-43e8-4c3c-96be-344156cf6887"

Write-Host "Azure AD App Registration Update Script" -ForegroundColor Green
Write-Host "=======================================" -ForegroundColor Green
Write-Host ""

Write-Host "This script will help you add localhost redirect URI to your Azure AD app." -ForegroundColor Yellow
Write-Host ""

Write-Host "Option 1: Manual Configuration (Recommended)" -ForegroundColor Cyan
Write-Host "=============================================" -ForegroundColor Cyan
Write-Host "1. Open browser and go to: https://portal.azure.com"
Write-Host "2. Navigate to: Azure Active Directory > App registrations"
Write-Host "3. Find your app with Client ID: $ClientId"
Write-Host "4. Click on the app name to open it"
Write-Host "5. Go to 'Authentication' in the left menu"
Write-Host "6. Under 'Redirect URIs', click 'Add URI'"
Write-Host "7. Add this new URI: http://localhost:5000/auth/callback"
Write-Host "8. Click 'Save'"
Write-Host ""

Write-Host "Option 2: Using Azure CLI (Advanced)" -ForegroundColor Cyan
Write-Host "====================================" -ForegroundColor Cyan
Write-Host "If you have Azure CLI installed, run these commands:" -ForegroundColor Yellow
Write-Host ""
Write-Host "az login" -ForegroundColor Gray
Write-Host "az ad app update --id $ClientId --add-reply-urls http://localhost:5000/auth/callback" -ForegroundColor Gray
Write-Host ""

Write-Host "Current Configuration:" -ForegroundColor Magenta
Write-Host "=====================" -ForegroundColor Magenta
Write-Host "Client ID: $ClientId"
Write-Host "Tenant ID: $TenantId"
Write-Host "Production URI: https://ilinkexam.redhill-8f94919a.westus2.azurecontainerapps.io/auth/callback"
Write-Host "Development URI: http://localhost:5000/auth/callback (NEEDS TO BE ADDED)"
Write-Host ""

Write-Host "After adding the redirect URI:" -ForegroundColor Green
Write-Host "=============================" -ForegroundColor Green
Write-Host "1. Your local application should work without redirect URI errors"
Write-Host "2. Test by accessing: http://localhost:5000"
Write-Host "3. Try logging in with your Azure AD credentials"
Write-Host ""

Write-Host "Troubleshooting:" -ForegroundColor Red
Write-Host "===============" -ForegroundColor Red
Write-Host "- If you still get redirect URI errors, double-check the URI is exactly: http://localhost:5000/auth/callback"
Write-Host "- Make sure there are no extra spaces or characters"
Write-Host "- Wait a few minutes after saving for changes to propagate"
Write-Host ""

# Ask if user wants to open Azure portal
$openPortal = Read-Host "Would you like to open Azure Portal now? (y/n)"
if ($openPortal -eq "y" -or $openPortal -eq "Y") {
    $portalUrl = "https://portal.azure.com/#view/Microsoft_AAD_RegisteredApps/ApplicationMenuBlade/~/Authentication/appId/$ClientId"
    Start-Process $portalUrl
    Write-Host "Opening Azure Portal..." -ForegroundColor Green
}

Write-Host ""
Write-Host "Press Enter to continue..." -ForegroundColor Yellow
Read-Host
