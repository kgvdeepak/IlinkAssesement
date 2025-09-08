# Session Bleeding Fix - Container Instance ID Solution

## Problem
Users were seeing other users' login sessions (like Yogesh's login appearing for someone else) when accessing the assessment tool. This is a **session bleeding** issue that occurs in Azure Container Apps due to:

1. Multiple container instances running simultaneously
2. Sessions stored in browser cookies being shared across instances
3. No server-side session isolation between container instances

## Solution Implemented
**Container Instance ID Validation** - A minimal fix that prevents session bleeding by:

1. **Unique Instance Identification**: Each container instance gets a unique ID
2. **Session Tagging**: All sessions are tagged with their container instance ID
3. **Cross-Instance Validation**: Sessions are rejected if they come from a different container instance

## Changes Made

### 1. Configuration (`app/config.py`)
- Added `CONTAINER_INSTANCE_ID` configuration
- Automatically generates unique ID if not provided via environment variable

### 2. Session Creation (`app/routes/auth.py`, `app/routes/regular_auth.py`)
- Added `container_instance_id` to all new sessions
- Both Azure AD and regular login routes updated

### 3. Session Validation (`app/utils/session_middleware.py`)
- Added container instance validation before processing requests
- Immediate logout and session clear if container mismatch detected
- Implemented in both production and development middleware

### 4. Container Startup (`scripts/start-with-sync.sh`)
- Automatic generation of unique container instance ID on startup
- Uses hostname + random UUID for uniqueness

### 5. Setup Scripts
- `scripts/setup-container-instance-id.sh` (Linux/Bash)
- `scripts/setup-container-instance-id.ps1` (Windows/PowerShell)

## How It Works

1. **Container Startup**: Each container instance generates a unique ID like `container-abc123`
2. **User Login**: Session stores both user data AND the container instance ID
3. **Request Processing**: Every request validates that the session's container ID matches the current container
4. **Mismatch Detection**: If IDs don't match, user is immediately logged out and session cleared

## Deployment Steps

### Option A: Automatic (Recommended)
The startup script automatically generates a unique ID for each container instance. No manual configuration needed.

### Option B: Manual Configuration
Set the environment variable in Azure Container Apps:

```bash
az containerapp update \
  --name your-app-name \
  --resource-group your-resource-group \
  --set-env-vars CONTAINER_INSTANCE_ID=$(uuidgen | cut -d'-' -f1)
```

Or in Azure Portal:
1. Go to Container Apps → Your App → Configuration
2. Add environment variable:
   - Name: `CONTAINER_INSTANCE_ID`
   - Value: Any unique string (e.g., `instance-001`)

## Benefits

✅ **Immediate Fix**: Stops session bleeding immediately  
✅ **Zero Infrastructure Cost**: No additional services required  
✅ **Minimal Code Changes**: Only a few lines of validation code  
✅ **Low Risk**: Graceful handling of mismatched sessions  
✅ **Production Safe**: No disruptive redirects or errors  

## User Experience

- **Normal Operation**: Users won't notice any difference
- **Session Mismatch**: User is gracefully redirected to login page
- **No Error Messages**: Clean logout without confusing error messages

## Monitoring

The fix includes comprehensive logging:
- Container instance ID generation
- Session creation with instance ID
- Container mismatch detection
- Forced logouts due to session bleeding

Check application logs for messages like:
```
Generated Container Instance ID: container-abc123
Session container mismatch: user@example.com
CRITICAL: Session container mismatch detected!
```

## Future Improvements

This is a **minimal fix** for immediate resolution. For long-term scalability, consider:

1. **Redis Sessions**: Implement Redis-based session storage
2. **Database Sessions**: Use SQLAlchemy session storage
3. **Session Affinity**: Configure Azure Container Apps with session affinity

## Security Impact

This fix **improves security** by:
- Preventing unauthorized access to other users' sessions
- Ensuring session isolation between container instances
- Adding an additional layer of session validation
- Providing audit trails for session mismatches
