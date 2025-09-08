#!/usr/bin/env python3
"""
Create admin user in Azure Storage database
"""
import os
import sys
from pathlib import Path
import tempfile
import sqlite3
from werkzeug.security import generate_password_hash

# Add the app directory to the Python path
current_dir = Path(__file__).parent
app_dir = current_dir / '..' / '..'
sys.path.insert(0, str(app_dir))

from app.services.azure_storage import get_storage_manager, get_main_database_path

def create_admin_user():
    """Create admin user in Azure Storage database"""
    print("🚀 Creating admin user in Azure Storage database...")
    
    try:
        # Get the database path (downloads from Azure if needed)
        db_path = get_main_database_path()
        print(f"📍 Using database: {db_path}")
        
        # Connect to the database
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check if users table exists
        cursor.execute("SELECT name FROM sqlite_master WHERE type='table' AND name='users';")
        if not cursor.fetchone():
            print("❌ Users table doesn't exist. Creating it...")
            # Create users table with correct schema
            cursor.execute('''
                CREATE TABLE users (
                    id INTEGER NOT NULL PRIMARY KEY AUTOINCREMENT,
                    username VARCHAR(80) NOT NULL UNIQUE,
                    email VARCHAR(120) NOT NULL UNIQUE,
                    password_hash VARCHAR(255) NOT NULL,
                    role VARCHAR(20) DEFAULT 'user',
                    first_name VARCHAR(50),
                    last_name VARCHAR(50),
                    is_active BOOLEAN DEFAULT 1,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            print("✅ Users table created")
        
        # Check if admin user already exists
        cursor.execute("SELECT id FROM users WHERE username = ?", ('admin',))
        existing_admin = cursor.fetchone()
        
        if existing_admin:
            print("⚠️ Admin user already exists, updating password...")
            # Update existing admin user
            password_hash = generate_password_hash('admin123')
            cursor.execute('''
                UPDATE users 
                SET password_hash = ?, role = 'admin', is_active = 1
                WHERE username = ?
            ''', (password_hash, 'admin'))
        else:
            print("👤 Creating new admin user...")
            # Create new admin user
            password_hash = generate_password_hash('admin123')
            cursor.execute('''
                INSERT INTO users (username, email, password_hash, role, first_name, last_name, is_active)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            ''', ('admin', 'admin@example.com', password_hash, 'admin', 'Admin', 'User', True))
        
        conn.commit()
        
        # Verify the user was created
        cursor.execute("SELECT id, username, email, role FROM users WHERE username = ?", ('admin',))
        admin_user = cursor.fetchone()
        
        if admin_user:
            print(f"✅ Admin user created/updated successfully:")
            print(f"   ID: {admin_user[0]}")
            print(f"   Username: {admin_user[1]}")
            print(f"   Email: {admin_user[2]}")
            print(f"   Role: {admin_user[3]}")
        
        conn.close()
        
        # Upload the updated database back to Azure Storage
        print("📤 Syncing updated database to Azure Storage...")
        manager = get_storage_manager()
        if manager and manager.sync_file_to_azure(db_path, 'exam_portal_dev.db'):
            print("✅ Database successfully synced to Azure Storage")
        else:
            print("❌ Failed to sync database to Azure Storage")
        
        # List all users in database
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        cursor.execute("SELECT id, username, email, role, is_active FROM users")
        all_users = cursor.fetchall()
        conn.close()
        
        print(f"\n📋 All users in database ({len(all_users)} total):")
        for user in all_users:
            print(f"   - ID: {user[0]}, Username: {user[1]}, Email: {user[2]}, Role: {user[3]}, Active: {user[4]}")
        
        return True
        
    except Exception as e:
        print(f"❌ Error creating admin user: {e}")
        return False

if __name__ == '__main__':
    success = create_admin_user()
    if success:
        print("\n🎉 Admin user setup completed!")
        print("Login credentials:")
        print("  Username: admin")
        print("  Password: admin123")
    else:
        print("\n⚠️ Admin user setup failed. Check the errors above.")
