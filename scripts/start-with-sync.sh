#!/bin/bash

# Container startup script with Azure Storage sync and font verification
# This ensures the database is always synced and fonts are available when the container starts

echo "🚀 Starting iLink Exam Portal with Azure Storage sync..."

# Generate unique container instance ID for session isolation
if [ -z "$CONTAINER_INSTANCE_ID" ]; then
    HOSTNAME=$(hostname 2>/dev/null || echo "container")
    RANDOM_ID=$(cat /proc/sys/kernel/random/uuid 2>/dev/null | cut -d'-' -f1 || echo $RANDOM)
    export CONTAINER_INSTANCE_ID="${HOSTNAME}-${RANDOM_ID}"
    echo "🆔 Generated Container Instance ID: $CONTAINER_INSTANCE_ID"
else
    echo "🆔 Using existing Container Instance ID: $CONTAINER_INSTANCE_ID"
fi

# Set environment variables
export FLASK_APP=run.py
export FLASK_CONFIG=production

# Font verification for certificate generation
echo "🎨 Verifying font installation for certificate generation..."
if [ -n "$WEBSITE_SITE_NAME" ] || [ -n "$CONTAINER_APP_NAME" ]; then
    echo "Running in Azure Container App environment"
    
    # Check font availability
    echo "Available fonts:"
    fc-list | grep -i -E "(dancing|great|sacramento|pacifico|lobster|dejavu|liberation)" | head -5
    
    # Verify custom fonts directory
    if [ -d "/usr/share/fonts/truetype/custom" ]; then
        echo "✓ Custom fonts directory found:"
        ls -la /usr/share/fonts/truetype/custom/ | head -5
    else
        echo "⚠️  Custom fonts directory not found - using system defaults"
    fi
    
    # Quick certificate generation test
    echo "Testing certificate generation..."
    python3 -c "
import sys, os
sys.path.append('/app')
os.chdir('/app')
try:
    from app.utils.certificate_generator import CertificateGenerator
    generator = CertificateGenerator()
    cert_data = generator.generate_certificate('Test User', 'Sample Exam')
    size = len(cert_data.getvalue())
    print(f'✓ Certificate generation successful! Size: {size} bytes')
except Exception as e:
    print(f'⚠️  Certificate generation test failed: {e}')
    print('Application will continue, but certificates may not render optimally')
" || echo "⚠️  Certificate test failed, continuing anyway..."
fi

# Run any pending migrations and sync to Azure
echo "🔄 Running migration check and Azure sync..."
python manage_db.py deploy-setup

# Start the Flask application with Gunicorn for production
echo "🌐 Starting Flask application with Gunicorn..."
exec gunicorn --bind 0.0.0.0:5000 --workers 4 --worker-class sync --timeout 120 --keep-alive 5 --max-requests 1000 --preload run:app
