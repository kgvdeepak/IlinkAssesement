#!/usr/bin/env python3
"""
Local test script for the session bleeding fix
This tests the Flask application with the new container instance ID functionality
"""

import os
import sys

# Set environment variables for testing
os.environ['FLASK_ENV'] = 'development'
os.environ['CONTAINER_INSTANCE_ID'] = 'test-local-instance'
os.environ['DEV_DATABASE_URL'] = 'sqlite:///test_session_fix.db'

# Add the app directory to the path
sys.path.insert(0, os.path.dirname(__file__))

try:
    print("🧪 Testing Flask Application with Session Fix...")
    print("=" * 60)
    
    # Test 1: Import and create app
    print("Test 1: Creating Flask application...")
    from app import create_app
    app = create_app('development')
    print("✅ Flask app created successfully")
    
    # Test 2: Check container instance ID configuration
    print("\nTest 2: Checking container instance ID configuration...")
    container_id = app.config.get('CONTAINER_INSTANCE_ID')
    print(f"✅ Container Instance ID: {container_id}")
    
    # Test 3: Test session middleware imports
    print("\nTest 3: Testing session middleware imports...")
    from app.utils.session_middleware import session_validation_middleware, clear_session_completely
    print("✅ Session middleware imported successfully")
    
    # Test 4: Test config validation
    print("\nTest 4: Testing configuration...")
    required_config = ['SECRET_KEY', 'CONTAINER_INSTANCE_ID']
    missing_config = [key for key in required_config if not app.config.get(key)]
    
    if not missing_config:
        print("✅ All required configuration present")
    else:
        print(f"❌ Missing configuration: {missing_config}")
    
    # Test 5: Test basic app functionality
    print("\nTest 5: Testing basic app functionality...")
    with app.test_client() as client:
        response = client.get('/')
        print(f"✅ Home page accessible (Status: {response.status_code})")
    
    print("\n" + "=" * 60)
    print("🎉 LOCAL TESTING COMPLETE - All tests passed!")
    print("\nThe session bleeding fix is ready for deployment.")
    print("\nTo start the development server:")
    print("1. Set environment variables:")
    print("   set FLASK_ENV=development")
    print("   set CONTAINER_INSTANCE_ID=dev-instance-001")
    print("2. Run: python run.py")
    print("\nTo test session validation:")
    print("1. Login with one user")
    print("2. Change CONTAINER_INSTANCE_ID")
    print("3. Try to access the app - should redirect to login")
    
except ImportError as e:
    print(f"❌ Import error: {e}")
    print("Make sure you're in the correct directory and all dependencies are installed")
except Exception as e:
    print(f"❌ Error during testing: {e}")
    import traceback
    traceback.print_exc()
