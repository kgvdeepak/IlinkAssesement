#!/bin/bash

# Azure Container Apps Deployment Hook
# This script runs after the container is deployed to ensure Azure Storage sync

echo "🚀 Running post-deployment synchronization..."

# Set environment variables if not already set
export FLASK_APP=run.py
export FLASK_CONFIG=production

# Run Azure Storage sync
echo "🔄 Syncing database to Azure Storage..."
python manage_db.py sync-azure

# Verify application health
echo "🏥 Checking application health..."
curl -f http://localhost:5000/health || echo "⚠️  Health check endpoint not available"

echo "✅ Post-deployment tasks completed!"
