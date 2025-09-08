@echo off
echo ================================================
echo  Session Bleeding Fix - Local Testing Server
echo ================================================
echo.

REM Set environment variables for testing
set FLASK_ENV=development
set CONTAINER_INSTANCE_ID=local-test-server
set FLASK_DEBUG=1

echo Setting up test environment...
echo - FLASK_ENV: %FLASK_ENV%
echo - CONTAINER_INSTANCE_ID: %CONTAINER_INSTANCE_ID%
echo - FLASK_DEBUG: %FLASK_DEBUG%
echo.

echo Starting Flask development server...
echo.
echo 📝 To test session bleeding fix:
echo 1. Login with a user account
echo 2. Open new command prompt
echo 3. Run: set CONTAINER_INSTANCE_ID=different-container
echo 4. Run: python run.py (on different port)
echo 5. Try to access the app - should redirect to login
echo.
echo Press Ctrl+C to stop the server
echo.

python run.py
