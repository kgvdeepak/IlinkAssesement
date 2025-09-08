# Azure AD Integration Setup Script for iLink Exam Portal
# This script will install dependencies and set up Azure AD authentication

Write-Host "🚀 Setting up Azure AD Authentication for iLink Exam Portal" -ForegroundColor Green
Write-Host "============================================================" -ForegroundColor Green

# Check if Python is available
try {
    $pythonVersion = python --version 2>&1
    Write-Host "✅ Python found: $pythonVersion" -ForegroundColor Green
} catch {
    Write-Host "❌ Python not found. Please install Python 3.8 or higher." -ForegroundColor Red
    exit 1
}

# Install/Update Python dependencies
Write-Host "`n📦 Installing Python dependencies..." -ForegroundColor Yellow
try {
    pip install -r requirements.txt
    Write-Host "✅ Dependencies installed successfully" -ForegroundColor Green
} catch {
    Write-Host "❌ Failed to install dependencies: $($_.Exception.Message)" -ForegroundColor Red
    exit 1
}

# Run database migration
Write-Host "`n🔄 Running database migration for Azure AD..." -ForegroundColor Yellow
try {
    python scripts/migrate_to_azure_ad.py
    Write-Host "✅ Database migration completed" -ForegroundColor Green
} catch {
    Write-Host "❌ Database migration failed: $($_.Exception.Message)" -ForegroundColor Red
    Write-Host "⚠️  Please check the migration script and try again" -ForegroundColor Yellow
}

Write-Host "`n🎉 Azure AD Integration Setup Complete!" -ForegroundColor Green
Write-Host "============================================" -ForegroundColor Green

Write-Host "`n📋 Azure AD Configuration:" -ForegroundColor Cyan
Write-Host "   Display Name: iLink Internal Exam & Certification Assessment" -ForegroundColor White
Write-Host "   Client ID: 028f0668-24da-431f-a75f-239ce4043f7e" -ForegroundColor White
Write-Host "   Tenant ID: a8e5d571-43e8-4c3c-96be-344156cf6887" -ForegroundColor White
Write-Host "   Redirect URI: https://ilinkexam.redhill-8f94919a.westus2.azurecontainerapps.io/auth/callback" -ForegroundColor White

Write-Host "`n🔑 Key Changes:" -ForegroundColor Yellow
Write-Host "   ✅ Removed username/password authentication" -ForegroundColor White
Write-Host "   ✅ Integrated Azure AD (Microsoft) authentication" -ForegroundColor White
Write-Host "   ✅ Users now identified by email address" -ForegroundColor White
Write-Host "   ✅ Automatic user creation from Azure AD" -ForegroundColor White
Write-Host "   ✅ Updated branding to 'iLink Internal Exam & Certification Assessment'" -ForegroundColor White

Write-Host "`n🚀 Next Steps:" -ForegroundColor Yellow
Write-Host "   1. Set environment variables for production:" -ForegroundColor White
Write-Host "      - AZURE_AD_CLIENT_ID" -ForegroundColor Gray
Write-Host "      - AZURE_AD_CLIENT_SECRET" -ForegroundColor Gray  
Write-Host "      - AZURE_AD_TENANT_ID" -ForegroundColor Gray
Write-Host "      - AZURE_AD_REDIRECT_URI" -ForegroundColor Gray
Write-Host "   2. Test the application with Azure AD login" -ForegroundColor White
Write-Host "   3. Configure user roles as needed via admin panel" -ForegroundColor White

Write-Host "`n▶️  To start the application, run:" -ForegroundColor Green
Write-Host "   python run.py" -ForegroundColor Cyan

Write-Host "`n⚠️  Important Notes:" -ForegroundColor Yellow
Write-Host "   - Users must have access to the configured Azure AD tenant" -ForegroundColor White
Write-Host "   - First-time users will be created automatically with 'student' role" -ForegroundColor White
Write-Host "   - Admin users need to be promoted manually via database or admin panel" -ForegroundColor White
