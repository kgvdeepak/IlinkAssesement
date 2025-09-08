#!/usr/bin/env python3
"""
Manual Database Sync Script
This script forces a sync of the local database to Azure Storage.
Use this to sync existing data that wasn't automatically synced.
"""

import os
import sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.azure_storage import (
    sync_main_database_to_azure_temp, 
    get_main_database_path,
    get_storage_manager
)
from app import create_app
from app.models import User


def manual_sync():
    """Manually sync the current database to Azure Storage"""
    print("🔄 Starting manual database sync to Azure Storage...")
    
    try:
        # Create app context
        app = create_app()
        
        with app.app_context():
            # Get current database path
            db_path = get_main_database_path()
            print(f"📁 Local database path: {db_path}")
            
            # Check if database exists
            if not os.path.exists(db_path):
                print(f"❌ Database file not found at {db_path}")
                return False
            
            # Show current users in database
            users = User.query.all()
            print(f"👥 Found {len(users)} users in local database:")
            for user in users:
                print(f"   - {user.username} ({user.email}) - {user.role}")
            
            # Force sync to Azure
            print("\n🚀 Syncing to Azure Storage...")
            success = sync_main_database_to_azure_temp(db_path)
            
            if success:
                print("✅ Database successfully synced to Azure Storage!")
                print("\n🔍 You can now check Azure Storage for the updated users table.")
                return True
            else:
                print("❌ Failed to sync database to Azure Storage")
                return False
                
    except Exception as e:
        print(f"❌ Error during manual sync: {e}")
        return False


def check_azure_connection():
    """Test Azure Storage connection"""
    print("🔗 Testing Azure Storage connection...")
    
    try:
        manager = get_storage_manager()
        if manager:
            # Try to list blobs in container
            container_client = manager.blob_service_client.get_container_client(manager.container_name)
            blobs = list(container_client.list_blobs())
            print(f"✅ Connected to Azure Storage. Found {len(blobs)} files in container '{manager.container_name}':")
            for blob in blobs:
                print(f"   - {blob.name} ({blob.size} bytes)")
            return True
        else:
            print("❌ Could not create Azure Storage manager")
            return False
    except Exception as e:
        print(f"❌ Azure Storage connection failed: {e}")
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("MANUAL DATABASE SYNC TO AZURE STORAGE")
    print("=" * 60)
    
    # First check Azure connection
    if not check_azure_connection():
        print("\n❌ Cannot proceed without Azure Storage connection")
        sys.exit(1)
    
    print("\n" + "=" * 60)
    
    # Perform manual sync
    success = manual_sync()
    
    print("\n" + "=" * 60)
    if success:
        print("🎉 Manual sync completed successfully!")
        print("\nNext steps:")
        print("1. Check Azure Storage container 'ilinkcopilot'")
        print("2. Look for 'exam_portal_dev.db' file")
        print("3. Your Test3 user should now be visible in Azure Storage")
    else:
        print("💥 Manual sync failed!")
        print("Please check the error messages above.")
    
    print("=" * 60)
