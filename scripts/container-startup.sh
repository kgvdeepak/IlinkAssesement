#!/bin/bash
set -e

echo "Starting iLink Exam Portal with font verification..."

# Check if we're in a container environment
if [ -n "$WEBSITE_SITE_NAME" ] || [ -n "$CONTAINER_APP_NAME" ]; then
    echo "Running in Azure Container App environment"
    
    # Verify font installation
    echo "Verifying font installation..."
    fc-list | head -10
    
    # Check specific font directories
    echo "Checking font directories:"
    if [ -d "/usr/share/fonts/truetype/custom" ]; then
        echo "Custom fonts directory exists:"
        ls -la /usr/share/fonts/truetype/custom/ | head -10
    else
        echo "Warning: Custom fonts directory not found"
    fi
    
    # Test certificate generation capability
    echo "Testing certificate generation capability..."
    python3 -c "
import sys
sys.path.append('/app')
try:
    from app.utils.certificate_generator import CertificateGenerator
    generator = CertificateGenerator()
    cert_data = generator.generate_certificate('Test User', 'Test Exam')
    print('✓ Certificate generation test successful!')
except Exception as e:
    print(f'✗ Certificate generation test failed: {e}')
    import traceback
    traceback.print_exc()
"
fi

# Continue with normal startup
echo "Starting application..."
exec "$@"
