#!/usr/bin/env python3
"""
Check Azure Database Users Script
This script downloads the database from Azure Storage and shows all users.
"""

import os
import sys
import sqlite3
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.services.azure_storage import (
    get_storage_manager,
    ensure_file_available
)
import tempfile


def check_azure_users():
    """Check users in Azure Storage database"""
    print("🔍 Checking users in Azure Storage database...")
    
    try:
        # Download database from Azure to a temporary location
        temp_dir = tempfile.gettempdir()
        azure_db_path = os.path.join(temp_dir, 'azure_check', 'exam_portal_dev.db')
        
        print(f"📥 Downloading database from Azure to: {azure_db_path}")
        
        # Ensure we have the latest version from Azure
        success = ensure_file_available(azure_db_path, 'exam_portal_dev.db')
        
        if not success:
            print("❌ Could not download database from Azure Storage")
            return False
        
        if not os.path.exists(azure_db_path):
            print("❌ Database file not found after download")
            return False
        
        # Connect to the database and check users
        conn = sqlite3.connect(azure_db_path)
        cursor = conn.cursor()
        
        # Check if users table exists and what it's called
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name LIKE '%user%';")
        user_tables = cursor.fetchall()
        
        print(f"📋 Found user-related tables: {[table[0] for table in user_tables]}")
        
        # Try different possible table names
        table_names = ['users', 'user', 'User']
        
        for table_name in table_names:
            try:
                cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
                count = cursor.fetchone()[0]
                print(f"\n👥 Found {count} users in table '{table_name}':")
                
                cursor.execute(f"SELECT id, username, email, role, created_at FROM {table_name} ORDER BY created_at")
                users = cursor.fetchall()
                
                for user in users:
                    user_id, username, email, role, created_at = user
                    print(f"   {user_id}: {username} ({email}) - {role} - Created: {created_at}")
                
                conn.close()
                return True
                
            except sqlite3.OperationalError as e:
                if "no such table" in str(e).lower():
                    continue
                else:
                    raise e
        
        print("❌ No users table found in the database")
        conn.close()
        return False
        
    except Exception as e:
        print(f"❌ Error checking Azure users: {e}")
        return False


def check_all_tables():
    """Check all tables in Azure database"""
    print("\n🗃️ Checking all tables in Azure Storage database...")
    
    try:
        temp_dir = tempfile.gettempdir()
        azure_db_path = os.path.join(temp_dir, 'azure_check', 'exam_portal_dev.db')
        
        if not os.path.exists(azure_db_path):
            print("❌ Database file not available. Run check_azure_users() first.")
            return False
        
        conn = sqlite3.connect(azure_db_path)
        cursor = conn.cursor()
        
        # Get all tables
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table';")
        tables = cursor.fetchall()
        
        print(f"📊 Database contains {len(tables)} tables:")
        
        for table in tables:
            table_name = table[0]
            cursor.execute(f"SELECT COUNT(*) FROM {table_name}")
            count = cursor.fetchone()[0]
            print(f"   - {table_name}: {count} records")
        
        conn.close()
        return True
        
    except Exception as e:
        print(f"❌ Error checking tables: {e}")
        return False


if __name__ == "__main__":
    print("=" * 60)
    print("AZURE DATABASE USER CHECKER")
    print("=" * 60)
    
    # Check users in Azure database
    success = check_azure_users()
    
    if success:
        # Also show all tables
        check_all_tables()
    
    print("\n" + "=" * 60)
    if success:
        print("✅ Azure database check completed!")
    else:
        print("❌ Could not check Azure database")
    print("=" * 60)
