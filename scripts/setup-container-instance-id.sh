#!/bin/bash

# Container Instance ID Setup Script for Azure Container Apps
# This script helps configure the CONTAINER_INSTANCE_ID environment variable

echo "=== Container Instance ID Setup for Azure Container Apps ==="
echo ""
echo "This script helps you configure the CONTAINER_INSTANCE_ID environment variable"
echo "to prevent session bleeding between container instances."
echo ""

# Check if we're running in Azure Container Apps
if [ ! -z "$CONTAINER_APP_NAME" ] || [ ! -z "$WEBSITE_SITE_NAME" ]; then
    echo "✅ Detected Azure Container App environment"
    
    # Generate a unique instance ID if not set
    if [ -z "$CONTAINER_INSTANCE_ID" ]; then
        # Use a combination of hostname and a random string for uniqueness
        HOSTNAME=$(hostname 2>/dev/null || echo "unknown")
        RANDOM_ID=$(cat /proc/sys/kernel/random/uuid 2>/dev/null | cut -d'-' -f1 || echo $RANDOM)
        export CONTAINER_INSTANCE_ID="${HOSTNAME}-${RANDOM_ID}"
        echo "🆔 Generated Container Instance ID: $CONTAINER_INSTANCE_ID"
    else
        echo "🆔 Using existing Container Instance ID: $CONTAINER_INSTANCE_ID"
    fi
else
    echo "🔧 Local development environment detected"
    if [ -z "$CONTAINER_INSTANCE_ID" ]; then
        export CONTAINER_INSTANCE_ID="dev-local"
        echo "🆔 Using development Container Instance ID: $CONTAINER_INSTANCE_ID"
    fi
fi

echo ""
echo "=== Setup Complete ==="
echo ""
echo "To configure this in Azure Container Apps:"
echo "1. Go to Azure Portal > Container Apps > Your App > Configuration"
echo "2. Add environment variable:"
echo "   Name: CONTAINER_INSTANCE_ID"
echo "   Value: \$(hostname)-\$(uuidgen | cut -d'-' -f1)"
echo ""
echo "Or use Azure CLI:"
echo "az containerapp update \\"
echo "  --name your-app-name \\"
echo "  --resource-group your-resource-group \\"
echo "  --set-env-vars CONTAINER_INSTANCE_ID=\$(hostname)-\$(uuidgen | cut -d'-' -f1)"
echo ""
