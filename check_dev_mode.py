#!/usr/bin/env python3
"""
Check Development Mode Status
This script shows whether the application is in development mode and explains the sync behavior.
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from app import create_app

def check_dev_mode():
    """Check if the application is in development mode"""
    print("=" * 60)
    print("ILINK EXAM PORTAL - DEVELOPMENT MODE STATUS")
    print("=" * 60)
    
    # Check environment variables
    flask_config = os.environ.get('FLASK_CONFIG', 'development')
    flask_env = os.environ.get('FLASK_ENV', 'development')
    
    print(f"📋 Environment Configuration:")
    print(f"   FLASK_CONFIG: {flask_config}")
    print(f"   FLASK_ENV: {flask_env}")
    print()
    
    # Create app to check config
    app = create_app(flask_config)
    
    with app.app_context():
        debug_mode = app.config.get('DEBUG', False)
        is_dev_mode = flask_config == 'development' or debug_mode
        
        print(f"🔧 Application Mode:")
        print(f"   Debug Mode: {debug_mode}")
        print(f"   Development Mode: {is_dev_mode}")
        print()
        
        print(f"🗃️  Azure Storage Sync Behavior:")
        if is_dev_mode:
            print("   ✅ Download from Azure: ENABLED")
            print("   ❌ Upload to Azure: DISABLED")
            print("   📝 Mode: Download-only (Development)")
            print()
            print("   💡 In development mode:")
            print("      - Database is downloaded from Azure on startup")
            print("      - Local changes are NOT synced back to Azure")
            print("      - Use 'python manage_db.py download-azure' to get latest data")
        else:
            print("   ✅ Download from Azure: ENABLED")
            print("   ✅ Upload to Azure: ENABLED")
            print("   📝 Mode: Full sync (Production)")
            print()
            print("   💡 In production mode:")
            print("      - Database is downloaded from Azure on startup")
            print("      - Local changes are automatically synced back to Azure")
            print("      - Use 'python manage_db.py sync-azure' to manually sync")
        
        print()
        print("=" * 60)
        
        # Check Azure Storage configuration
        azure_connection = os.environ.get('AZURE_STORAGE_CONNECTION_STRING')
        if azure_connection:
            print("🌩️  Azure Storage: CONFIGURED")
        else:
            print("⚠️  Azure Storage: NOT CONFIGURED")
            print("   Set AZURE_STORAGE_CONNECTION_STRING environment variable")
        
        print("=" * 60)

if __name__ == "__main__":
    check_dev_mode()
