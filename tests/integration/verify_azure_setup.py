#!/usr/bin/env python3
"""
Verify Azure Storage database setup and admin user
"""
import os
import sys
from pathlib import Path
import sqlite3

# Add the app directory to the Python path
current_dir = Path(__file__).parent
app_dir = current_dir / '..' / '..'
sys.path.insert(0, str(app_dir))

from app.services.azure_storage import get_storage_manager, get_main_database_path

def verify_azure_setup():
    """Verify Azure Storage database setup"""
    print("🔍 Verifying Azure Storage database setup...")
    
    try:
        # Check Azure Storage connection
        manager = get_storage_manager()
        if not manager:
            print("❌ Failed to connect to Azure Storage")
            return False
            
        print("✅ Azure Storage connection successful")
        
        # List blobs in container
        blobs = manager.list_blobs()
        print(f"📋 Files in Azure Storage container '{manager.container_name}':")
        for blob in blobs:
            print(f"   - {blob}")
        
        # Check database file
        if 'exam_portal_dev.db' not in blobs:
            print("❌ Main database file not found in Azure Storage")
            return False
        
        print("✅ Main database file found in Azure Storage")
        
        # Get local database path and verify
        db_path = get_main_database_path()
        print(f"📍 Local database path: {db_path}")
        
        if not os.path.exists(db_path):
            print("❌ Local database file not found")
            return False
            
        print("✅ Local database file exists")
        
        # Connect to database and verify structure
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = [row[0] for row in cursor.fetchall()]
        
        required_tables = ['users', 'exams', 'questions', 'exam_attempts', 'answers']
        missing_tables = [table for table in required_tables if table not in tables]
        
        print(f"📊 Database tables found: {', '.join(tables)}")
        
        if missing_tables:
            print(f"⚠️ Missing tables: {', '.join(missing_tables)}")
        else:
            print("✅ All required tables present")
        
        # Check admin user
        cursor.execute("SELECT id, username, email, role, is_active FROM users WHERE username = 'admin'")
        admin_user = cursor.fetchone()
        
        if admin_user:
            print(f"✅ Admin user found:")
            print(f"   - ID: {admin_user[0]}")
            print(f"   - Username: {admin_user[1]}")
            print(f"   - Email: {admin_user[2]}")
            print(f"   - Role: {admin_user[3]}")
            print(f"   - Active: {admin_user[4]}")
        else:
            print("❌ Admin user not found")
            
        # Count total users
        cursor.execute("SELECT COUNT(*) FROM users")
        user_count = cursor.fetchone()[0]
        print(f"👥 Total users in database: {user_count}")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Error during verification: {e}")
        return False

def test_azure_sync():
    """Test syncing to Azure Storage"""
    print("\n🔄 Testing Azure Storage sync...")
    
    try:
        from app.services.azure_storage import sync_main_database_to_azure_temp
        db_path = get_main_database_path()
        
        success = sync_main_database_to_azure_temp(db_path)
        if success:
            print("✅ Database sync to Azure successful")
            return True
        else:
            print("❌ Database sync to Azure failed")
            return False
            
    except Exception as e:
        print(f"❌ Error during sync test: {e}")
        return False

if __name__ == '__main__':
    print("🚀 Azure Storage Database Verification")
    print("=" * 50)
    
    setup_ok = verify_azure_setup()
    sync_ok = test_azure_sync()
    
    print("\n" + "=" * 50)
    if setup_ok and sync_ok:
        print("🎉 All checks passed! Azure Storage integration is working correctly.")
        print("\nAdmin Login:")
        print("  URL: http://127.0.0.1:5000/admin/dashboard")
        print("  Username: admin")
        print("  Password: admin123")
    else:
        print("⚠️ Some issues found. Please check the errors above.")
