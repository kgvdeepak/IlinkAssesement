# Certificate Font Rendering Fix for Azure Container Apps

## Problem Description
The certificate generation was working correctly in the local Windows environment but displaying with very small text when deployed to Azure Container Apps. This was caused by the container environment not having access to Windows fonts that the certificate generator was trying to use.

## Root Cause
- **Local Environment**: Uses Windows fonts from `C:/Windows/Fonts/`
- **Container Environment**: Linux-based container without Windows fonts
- **Fallback Issue**: PIL was falling back to a basic default font with much smaller size

## Solution Implemented

### 1. Enhanced Dockerfile
- Added comprehensive font packages including Liberation, DejaVu, and Noto fonts
- Downloaded high-quality Google Fonts specifically for certificate generation:
  - Dancing Script (elegant script font)
  - Great Vibes (calligraphy style)
  - Sacramento (handwriting style)
  - Pacifico (friendly script)
  - Lobster (display font)
- Added font cache refresh and verification

### 2. Updated Certificate Generator
- **Cross-platform font detection**: Automatically detects Windows vs Linux environment
- **Improved font loading**: Systematic fallback from best to acceptable fonts
- **Consistent sizing**: Adjusted font sizes for container environments to match local rendering
- **Better error handling**: Comprehensive logging for font loading issues

### 3. Enhanced Startup Script
- **Font verification**: Checks font availability during container startup
- **Certificate testing**: Performs a quick certificate generation test
- **Detailed logging**: Provides diagnostic information for troubleshooting

### 4. Improved Error Handling
- Enhanced logging in certificate download route
- Better debugging information for font-related issues
- Graceful fallbacks if specific fonts aren't available

## Files Modified

1. **Dockerfile**: Added font installation and Google Fonts download
2. **app/utils/certificate_generator.py**: Cross-platform font handling
3. **scripts/start-with-sync.sh**: Added font verification and testing
4. **app/routes/exam.py**: Enhanced error handling and logging

## Testing

### Local Testing
```bash
# Test certificate generation locally
python test_certificate_fonts.py

# Expected output: Certificate generated successfully with proper size
```

### Docker Testing
```bash
# Build and test Docker image locally
./scripts/test-docker-build.sh  # Linux/Mac
.\scripts\test-docker-build.ps1  # Windows PowerShell

# Expected output: Fonts installed and certificate generation working
```

## Deployment Steps

1. **Build and push the updated container**:
   ```bash
   docker build -t your-registry/ilink-exam-portal:latest .
   docker push your-registry/ilink-exam-portal:latest
   ```

2. **Deploy to Azure Container Apps**:
   - Update the container image reference
   - Deploy the new version
   - Monitor startup logs for font verification messages

3. **Verify the fix**:
   - Complete an exam and download the certificate
   - Check that text is properly sized and positioned
   - Review application logs for any font-related warnings

## Expected Results

### Before Fix
- Certificate text appears very small
- Layout may be distorted
- Falls back to basic system fonts

### After Fix
- Certificate text matches local environment sizing
- Proper elegant fonts are used for names
- Consistent layout and positioning
- High-quality font rendering

## Monitoring

The startup script now provides detailed logging:

```
🎨 Verifying font installation for certificate generation...
Available fonts:
custom/DancingScript.ttf: Dancing Script
custom/GreatVibes.ttf: Great Vibes
...
✓ Certificate generation successful! Size: [size] bytes
```

## Troubleshooting

### If certificates still appear small:
1. Check container logs for font verification messages
2. Verify Google Fonts were downloaded successfully
3. Test certificate generation from the startup logs

### If fonts fail to load:
1. The system will fall back to DejaVu and Liberation fonts
2. While not as elegant, these provide consistent sizing
3. Check network connectivity for Google Fonts download

### Emergency Fallback:
If all custom fonts fail, the system uses system fonts with adjusted sizing to maintain readability.

## Performance Impact
- Minimal: Fonts are downloaded during container build (one-time cost)
- Font verification adds ~2-3 seconds to startup time
- No impact on runtime performance

## Security Considerations
- Fonts are downloaded from trusted sources (Google Fonts GitHub repository)
- No additional network dependencies at runtime
- Font verification is read-only operation
