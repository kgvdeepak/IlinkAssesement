# Azure Deployment and Azure AD Migration Guide
## iLink Internal Exam Certification Assessment - Migration to Ultrasist

### Table of Contents
1. [Prerequisites](#prerequisites)
2. [Azure Resource Creation](#azure-resource-creation)
3. [Storage Account Setup](#storage-account-setup)
4. [Docker Image Creation](#docker-image-creation)
5. [Azure Container Registry Setup](#azure-container-registry-setup)
6. [Container App Deployment](#container-app-deployment)
7. [Azure AD Migration (iLink → Ultrasist)](#azure-ad-migration)
8. [Code Changes Required](#code-changes-required)
9. [Azure Portal Configuration Steps](#azure-portal-configuration-steps)
10. [Post-Deployment Configuration](#post-deployment-configuration)

---

## Prerequisites

### Required Files to Upload to Storage Account:
1. **exam_portal_dev.db** - Located at: `instance/exam_portal_dev.db`
2. **sample_questions_template.xlsx** - You need to create this file or locate the existing template

### Required Azure CLI Tools:
```powershell
# Install Azure CLI
winget install Microsoft.AzureCLI

# Install Docker Desktop
winget install Docker.DockerDesktop
```

---

## Azure Resource Creation

### 1. Resource Group Creation
```powershell
# Login to Azure
az login

# Set subscription (replace with your subscription ID)
az account set --subscription "your-subscription-id"

# Create resource group
az group create --name "rg-ultrasist-examportal" --location "East US"
```

---

## Storage Account Setup

### 1. Create Storage Account via Azure Portal

**Steps:**
1. Navigate to [Azure Portal](https://portal.azure.com)
2. Click **"Create a resource"** → **"Storage account"**
3. Fill in the details:
   - **Subscription:** Your subscription
   - **Resource group:** `rg-ultrasist-examportal`
   - **Storage account name:** `stultrasistexamportal` (must be globally unique)
   - **Region:** East US
   - **Performance:** Standard
   - **Replication:** LRS (Locally-redundant storage)
4. Click **"Review + create"** → **"Create"**

### 2. Create Container and Upload Files

**Steps:**
1. Navigate to your storage account
2. Go to **"Containers"** in the left menu
3. Click **"+ Container"**
4. Create container named: `examportaldata`
5. Set **Public access level:** Private
6. Upload files:
   - Navigate to the container
   - Click **"Upload"**
   - Upload `exam_portal_dev.db` from your `instance/` folder
   - Upload `sample_questions_template.xlsx` (create this file if missing)

### 3. Get Connection String
1. In your storage account, go to **"Access keys"**
2. Copy **"Connection string"** from Key1

---

## Docker Image Creation

### 1. Review and Update Dockerfile
**File Path:** `./Dockerfile`

```dockerfile
FROM python:3.11-slim

WORKDIR /app

# Install system dependencies
RUN apt-get update && apt-get install -y \
    gcc \
    && rm -rf /var/lib/apt/lists/*

# Copy requirements first for better caching
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Copy application code
COPY . .

# Create necessary directories
RUN mkdir -p instance logs data uploads/temp flask_session

# Set environment variables
ENV FLASK_APP=run.py
ENV FLASK_ENV=production
ENV PYTHONPATH=/app

# Expose port
EXPOSE 5000

# Create startup script
COPY scripts/container-startup.sh /app/startup.sh
RUN chmod +x /app/startup.sh

# Run the application
CMD ["/app/startup.sh"]
```

### 2. Create/Update Container Startup Script
**File Path:** `./scripts/container-startup.sh`

```bash
#!/bin/bash

# Download database from Azure Storage if it doesn't exist locally
if [ ! -f "/app/instance/exam_portal_dev.db" ]; then
    echo "Downloading database from Azure Storage..."
    # You'll need to implement Azure Storage download logic here
    # This should be done via the Azure Storage service in your Flask app
fi

# Start the Flask application
python run.py
```

### 3. Build Docker Image Locally
```powershell
# Navigate to project directory
cd "d:\Python\iLink Internal Exam Certification Assessment"

# Build the Docker image
docker build -t ilink-examportal:latest .

# Test the image locally (optional)
docker run -p 5000:5000 -e FLASK_ENV=development ilink-examportal:latest
```

---

## Azure Container Registry Setup

### 1. Create ACR via Azure CLI
```powershell
# Create Azure Container Registry
az acr create --resource-group "rg-ultrasist-examportal" --name "acrultrasistexamportal" --sku Standard --admin-enabled false

# Get ACR login server
az acr show --name "acrultrasistexamportal" --query loginServer --output tsv
```

### 2. Push Docker Image to ACR
```powershell
# Login to ACR
az acr login --name "acrultrasistexamportal"

# Tag the image for ACR
docker tag ilink-examportal:latest acrultrasistexamportal.azurecr.io/ilink-examportal:latest

# Push the image to ACR
docker push acrultrasistexamportal.azurecr.io/ilink-examportal:latest
```

---

## Container App Deployment

### 1. Deploy Infrastructure using Azure Developer CLI (AZD)
```powershell
# Install azd
winget install Microsoft.AzureDeveloperCLI

# Initialize AZD (if not already done)
azd init

# Deploy infrastructure and application
azd up
```

### 2. Manual Container App Creation (Alternative)
If AZD doesn't work, create manually:

```powershell
# Create Container Apps environment
az containerapp env create --name "env-ultrasist-examportal" --resource-group "rg-ultrasist-examportal" --location "East US"

# Create managed identity for ACR access
az identity create --name "id-ultrasist-examportal" --resource-group "rg-ultrasist-examportal"

# Assign ACR pull role to managed identity
$IDENTITY_ID = az identity show --name "id-ultrasist-examportal" --resource-group "rg-ultrasist-examportal" --query principalId --output tsv
az role assignment create --assignee $IDENTITY_ID --role "AcrPull" --scope "/subscriptions/YOUR-SUBSCRIPTION-ID/resourceGroups/rg-ultrasist-examportal/providers/Microsoft.ContainerRegistry/registries/acrultrasistexamportal"

# Create Container App
az containerapp create `
  --name "app-ultrasist-examportal" `
  --resource-group "rg-ultrasist-examportal" `
  --environment "env-ultrasist-examportal" `
  --image "acrultrasistexamportal.azurecr.io/ilink-examportal:latest" `
  --target-port 5000 `
  --ingress external `
  --registry-server "acrultrasistexamportal.azurecr.io" `
  --registry-identity "id-ultrasist-examportal" `
  --cpu 0.5 --memory 1.0Gi
```

---

## Azure AD Migration (iLink → Ultrasist)

### Current Configuration Analysis
Based on your current code in `app/config.py`:

**Current iLink Azure AD Settings:**
- **Tenant ID:** `a8e5d571-43e8-4c3c-96be-344156cf6887`
- **Client ID:** `028f0668-24da-431f-a75f-239ce4043f7e`
- **Client Secret:** `sYV8Q~lrO3HVXKkpC9HqBUO.BWyH4LzsT~3bKbi9`

### Required Changes for Ultrasist Migration

#### 1. Azure Portal - Ultrasist Azure AD Setup

**Steps to perform in Azure Portal (Ultrasist tenant):**

1. **Navigate to Azure Active Directory**
   - Login to [Azure Portal](https://portal.azure.com) with Ultrasist credentials
   - Go to **"Azure Active Directory"**

2. **Register New Application**
   - Click **"App registrations"** → **"+ New registration"**
   - **Name:** `Ultrasist Exam Portal`
   - **Supported account types:** Accounts in this organizational directory only (Ultrasist only - Single tenant)
   - **Redirect URI:** 
     - Type: Web
     - URL: `https://YOUR-CONTAINER-APP-URL/auth/callback`
   - Click **"Register"**

3. **Configure Authentication**
   - In your new app registration, go to **"Authentication"**
   - Under **"Redirect URIs"**, add:
     - `https://YOUR-CONTAINER-APP-URL/auth/callback`
   - Under **"Front-channel logout URL":**
     - `https://YOUR-CONTAINER-APP-URL/auth/logout`
   - Under **"Post-logout redirect URIs"**, add:
     - `https://YOUR-CONTAINER-APP-URL`
   - **Supported account types:** Single tenant
   - **Allow public client flows:** No

4. **API Permissions**
   - Go to **"API permissions"**
   - Click **"+ Add a permission"** → **"Microsoft Graph"** → **"Delegated permissions"**
   - Add permissions:
     - `User.Read` (basic profile information)
     - `openid` (sign in)
     - `profile` (basic profile)
     - `email` (email address)
   - Click **"Grant admin consent for Ultrasist"**

5. **Create Client Secret**
   - Go to **"Certificates & secrets"**
   - Click **"+ New client secret"**
   - **Description:** `Exam Portal Secret`
   - **Expires:** 12 months (or as per your security policy)
   - Click **"Add"**
   - **IMPORTANT:** Copy the secret value immediately (you won't see it again)

6. **Collect Information**
   - Go to **"Overview"** and collect:
     - **Application (client) ID**
     - **Directory (tenant) ID**
     - **Client Secret** (from step 5)

---

## Code Changes Required

### 1. Update Configuration File
**File Path:** `app/config.py`

**Current Code (Lines 28-39):**
```python
    # Azure AD Configuration
    AZURE_AD_CLIENT_ID = os.environ.get('AZURE_AD_CLIENT_ID', '028f0668-24da-431f-a75f-239ce4043f7e')
    AZURE_AD_CLIENT_SECRET = os.environ.get('AZURE_AD_CLIENT_SECRET', 'sYV8Q~lrO3HVXKkpC9HqBUO.BWyH4LzsT~3bKbi9')
    AZURE_AD_TENANT_ID = os.environ.get('AZURE_AD_TENANT_ID', 'a8e5d571-43e8-4c3c-96be-344156cf6887')
    
    # Base URL for the application
    BASE_URL = os.environ.get('BASE_URL', 'https://ilinkexam.redhill-8f94919a.westus2.azurecontainerapps.io')
```

**New Code:**
```python
    # Azure AD Configuration - Ultrasist
    AZURE_AD_CLIENT_ID = os.environ.get('AZURE_AD_CLIENT_ID', 'NEW_ULTRASIST_CLIENT_ID')
    AZURE_AD_CLIENT_SECRET = os.environ.get('AZURE_AD_CLIENT_SECRET', 'NEW_ULTRASIST_CLIENT_SECRET')
    AZURE_AD_TENANT_ID = os.environ.get('AZURE_AD_TENANT_ID', 'NEW_ULTRASIST_TENANT_ID')
    
    # Base URL for the application - Update with your Container App URL
    BASE_URL = os.environ.get('BASE_URL', 'https://YOUR-CONTAINER-APP-URL')
```

### 2. Update Azure Storage Configuration
**File Path:** `app/config.py` (Lines 24-26)

**Current Code:**
```python
    AZURE_STORAGE_CONNECTION_STRING = os.environ.get('AZURE_STORAGE_CONNECTION_STRING', 
        'DefaultEndpointsProtocol=https;AccountName=ilinkassessment;AccountKey=1migKMKwoKgpGgpUg9+f1N1r2S98clmd2wl0enHVVnoV3ELC2GuQ1XrGh6DxLZAF/o2BA48JaS6g+AStsdaFqw==;EndpointSuffix=core.windows.net')
    AZURE_CONTAINER_NAME = os.environ.get('AZURE_CONTAINER_NAME', 'ilinkcopilot')
```

**New Code:**
```python
    AZURE_STORAGE_CONNECTION_STRING = os.environ.get('AZURE_STORAGE_CONNECTION_STRING', 
        'YOUR_NEW_STORAGE_ACCOUNT_CONNECTION_STRING')
    AZURE_CONTAINER_NAME = os.environ.get('AZURE_CONTAINER_NAME', 'examportaldata')
```

### 3. Update Production Configuration
**File Path:** `app/config.py` (Lines 71-75)

**Current Code:**
```python
    # Force production base URL
    BASE_URL = os.environ.get('BASE_URL', 'https://ilinkexam.redhill-8f94919a.westus2.azurecontainerapps.io')
    AZURE_AD_REDIRECT_URI = os.environ.get('AZURE_AD_REDIRECT_URI', f'{BASE_URL}/auth/callback')
    AZURE_AD_POST_LOGOUT_REDIRECT_URI = os.environ.get('AZURE_AD_POST_LOGOUT_REDIRECT_URI', BASE_URL)
```

**New Code:**
```python
    # Force production base URL
    BASE_URL = os.environ.get('BASE_URL', 'https://YOUR-CONTAINER-APP-URL')
    AZURE_AD_REDIRECT_URI = os.environ.get('AZURE_AD_REDIRECT_URI', f'{BASE_URL}/auth/callback')
    AZURE_AD_POST_LOGOUT_REDIRECT_URI = os.environ.get('AZURE_AD_POST_LOGOUT_REDIRECT_URI', BASE_URL)
```

### 4. Update Infrastructure Files
**File Path:** `infra/main.bicep` (Lines 11-12)

**Current Code:**
```bicep
var resourcePrefix = 'ilink'
var containerAppName = '${resourcePrefix}-${resourceToken}-app'
```

**New Code:**
```bicep
var resourcePrefix = 'ultrasist'
var containerAppName = '${resourcePrefix}-${resourceToken}-app'
```

### 5. Update Azure YAML Configuration
**File Path:** `azure.yaml` (Line 1)

**Current Code:**
```yaml
name: ilink-examportal
```

**New Code:**
```yaml
name: ultrasist-examportal
```

### 6. Update Session Cookie Name
**File Path:** `app/config.py` (Line 16)

**Current Code:**
```python
    SESSION_COOKIE_NAME = 'ilink_exam_session'  # Custom session cookie name
```

**New Code:**
```python
    SESSION_COOKIE_NAME = 'ultrasist_exam_session'  # Custom session cookie name
```

### 7. Update Azure Storage Service (if exists)
**File Path:** `app/services/azure_storage.py`

Check this file and update any hardcoded references to the old storage account name or container name.

### 8. Environment Variables Update
Create/update environment variables in your Container App:

```powershell
# Set environment variables for Container App
az containerapp update --name "app-ultrasist-examportal" --resource-group "rg-ultrasist-examportal" --set-env-vars `
  "AZURE_AD_CLIENT_ID=YOUR_NEW_CLIENT_ID" `
  "AZURE_AD_CLIENT_SECRET=YOUR_NEW_CLIENT_SECRET" `
  "AZURE_AD_TENANT_ID=YOUR_NEW_TENANT_ID" `
  "AZURE_STORAGE_CONNECTION_STRING=YOUR_NEW_STORAGE_CONNECTION_STRING" `
  "BASE_URL=https://YOUR-CONTAINER-APP-URL" `
  "FLASK_ENV=production"
```

---

## Azure Portal Configuration Steps

### 1. Storage Account Configuration

**Detailed Steps:**

1. **Create Storage Account**
   - Portal Home → Create a resource → Storage account
   - Basics:
     - Subscription: Select your subscription
     - Resource group: `rg-ultrasist-examportal`
     - Storage account name: `stultrasistexamportal` (globally unique)
     - Region: East US
     - Performance: Standard
     - Replication: Locally-redundant storage (LRS)
   - Networking: Public endpoint (all networks)
   - Data protection: Use defaults
   - Encryption: Use defaults
   - Tags: Add if needed
   - Review + create → Create

2. **Configure Containers**
   - Navigate to Storage account → Containers
   - Create new container: `examportaldata`
   - Public access level: Private
   - Upload files: `exam_portal_dev.db`, `sample_questions_template.xlsx`

3. **Get Connection String**
   - Storage account → Access keys → Show → Copy Connection string

### 2. Container Registry Configuration

**Detailed Steps:**

1. **Create Container Registry**
   - Portal Home → Create a resource → Container Registry
   - Basics:
     - Subscription: Select your subscription
     - Resource group: `rg-ultrasist-examportal`
     - Registry name: `acrultrasistexamportal`
     - Location: East US
     - SKU: Standard
   - Networking: Public access
   - Encryption: Default
   - Review + create → Create

2. **Configure Access**
   - Container Registry → Access control (IAM)
   - Add role assignment → AcrPull → Assign to managed identity

### 3. Container Apps Configuration

**Detailed Steps:**

1. **Create Container Apps Environment**
   - Portal Home → Create a resource → Container Apps Environment
   - Basics:
     - Subscription: Select your subscription
     - Resource group: `rg-ultrasist-examportal`
     - Environment name: `env-ultrasist-examportal`
     - Region: East US
   - Monitoring: Create new Log Analytics workspace
   - Review + create → Create

2. **Create Container App**
   - Portal Home → Create a resource → Container App
   - Basics:
     - Subscription: Select your subscription
     - Resource group: `rg-ultrasist-examportal`
     - Container app name: `app-ultrasist-examportal`
     - Region: East US
     - Container Apps Environment: Select created environment
   - Container:
     - Image source: Container registry
     - Registry: `acrultrasistexamportal.azurecr.io`
     - Image: `ilink-examportal:latest`
     - CPU and Memory: 0.5 CPU cores, 1 Gi memory
   - Ingress:
     - Ingress: Enabled
     - Ingress type: HTTP
     - Ingress traffic: Accept traffic from anywhere
     - Target port: 5000
   - Review + create → Create

---

## Post-Deployment Configuration

### 1. Update Azure AD App Registration

After Container App deployment:

1. **Get Container App URL**
   ```powershell
   az containerapp show --name "app-ultrasist-examportal" --resource-group "rg-ultrasist-examportal" --query properties.configuration.ingress.fqdn
   ```

2. **Update Azure AD App Registration**
   - Go to Azure AD → App registrations → Your app
   - Authentication → Update redirect URIs with actual Container App URL
   - Update post-logout redirect URIs

### 2. Test the Application

1. **Access the Application**
   - Navigate to your Container App URL
   - Test Azure AD login functionality
   - Verify storage account integration
   - Test file upload/download functionality

### 3. Monitor and Troubleshoot

1. **Check Container App Logs**
   ```powershell
   az containerapp logs show --name "app-ultrasist-examportal" --resource-group "rg-ultrasist-examportal" --follow
   ```

2. **Monitor Application Insights**
   - Portal → Application Insights → Your instance
   - Check for errors, performance metrics

---

## Summary of Required Information

### For Azure AD App Registration:
- **Application (client) ID:** `[To be provided after registration]`
- **Directory (tenant) ID:** `[To be provided after registration]`
- **Client Secret:** `[To be provided after registration]`
- **Redirect URI:** `https://YOUR-CONTAINER-APP-URL/auth/callback`
- **Post-logout redirect URI:** `https://YOUR-CONTAINER-APP-URL`

### Required Permissions:
- `User.Read` (Microsoft Graph)
- `openid`
- `profile`
- `email`

### Azure Resources Created:
- Resource Group: `rg-ultrasist-examportal`
- Storage Account: `stultrasistexamportal`
- Container Registry: `acrultrasistexamportal`
- Container Apps Environment: `env-ultrasist-examportal`
- Container App: `app-ultrasist-examportal`
- Managed Identity: `id-ultrasist-examportal`

This completes the comprehensive migration from iLink to Ultrasist Azure AD tenant with all required Azure resources and code changes.
