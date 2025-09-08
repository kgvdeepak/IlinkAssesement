"""
Database seeding script - DEPRECATED
Use manage_db.py instead for all database operations.

This file is kept for backward compatibility.
"""
import os
import sys

print("⚠️  DEPRECATED: This script is deprecated.")
print("📝 Please use the new unified database manager instead:")
print("")
print("   python manage_db.py seed")
print("")
print("🚀 For complete setup:")
print("   python manage_db.py setup")
print("")

# For backward compatibility, redirect to the new script
if __name__ == '__main__':
    import subprocess
    print("🔄 Redirecting to manage_db.py seed...")
    try:
        subprocess.run([sys.executable, "manage_db.py", "seed"], check=True)
    except subprocess.CalledProcessError:
        print("❌ Failed to run manage_db.py. Please run it manually:")
        print("   python manage_db.py seed")
