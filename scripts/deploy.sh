#!/bin/bash
# Docker Deployment Script for Azure-Only Exam Portal

set -e

echo "🚀 Deploying Ilink Exam Portal with Azure Storage"
echo "=================================================="

# Check if .env.docker exists
if [ ! -f ".env.docker" ]; then
    echo "❌ .env.docker file not found!"
    echo "💡 Please copy .env.docker.template to .env.docker and configure your settings"
    exit 1
fi

# Check if Azure connection string is set
if ! grep -q "AZURE_STORAGE_CONNECTION_STRING=DefaultEndpointsProtocol" .env.docker; then
    echo "❌ Azure Storage connection string not configured in .env.docker"
    echo "💡 Please set your Azure Storage connection string"
    exit 1
fi

echo "✅ Environment configuration found"

# Stop existing containers
echo "🔄 Stopping existing containers..."
docker-compose --env-file .env.docker down || true

# Build the image
echo "🏗️  Building Docker image..."
docker-compose --env-file .env.docker build --no-cache

# Start the services
echo "🚀 Starting services..."
docker-compose --env-file .env.docker up -d

# Wait for health check
echo "⏳ Waiting for application to be ready..."
sleep 10

# Check if container is running
if docker-compose --env-file .env.docker ps | grep -q "Up"; then
    echo "✅ Application deployed successfully!"
    echo "🌐 Access your app at: http://localhost:5001"
    echo "📊 Check logs with: docker-compose --env-file .env.docker logs -f"
    echo "🛑 Stop with: docker-compose --env-file .env.docker down"
else
    echo "❌ Deployment failed. Check logs:"
    docker-compose --env-file .env.docker logs
    exit 1
fi
