"""
Migration script to add new columns to the Exam table for question pool functionality
"""
import os
import sys
import sqlite3
import shutil
from datetime import datetime

# Add app to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from app import create_app, db

def backup_database():
    """Create a backup of the current database"""
    db_path = 'instance/exam_portal_dev.db'
    if os.path.exists(db_path):
        backup_path = f'instance/exam_portal_dev_backup_{datetime.now().strftime("%Y%m%d_%H%M%S")}.db'
        shutil.copy2(db_path, backup_path)
        print(f"✅ Database backed up to: {backup_path}")
        return True
    return False

def migrate_database():
    """Add new columns to the exams table"""
    db_path = 'instance/exam_portal_dev.db'
    
    if not os.path.exists(db_path):
        print("❌ Database file not found. Please run 'python manage_db.py init' first.")
        return False
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check if columns already exist
        cursor.execute("PRAGMA table_info(exams)")
        columns = [column[1] for column in cursor.fetchall()]
        
        migrations_needed = []
        
        if 'questions_to_show' not in columns:
            migrations_needed.append("ALTER TABLE exams ADD COLUMN questions_to_show INTEGER DEFAULT 10")
        
        if 'shuffle_questions' not in columns:
            migrations_needed.append("ALTER TABLE exams ADD COLUMN shuffle_questions BOOLEAN DEFAULT 1")
        
        if not migrations_needed:
            print("✅ Database is already up to date!")
            return True
        
        print(f"🔄 Running {len(migrations_needed)} migrations...")
        
        for migration in migrations_needed:
            print(f"  - {migration}")
            cursor.execute(migration)
        
        # Update existing exams to have reasonable defaults
        cursor.execute("""
            UPDATE exams 
            SET questions_to_show = (
                SELECT COUNT(*) FROM questions WHERE questions.exam_id = exams.id
            ) 
            WHERE questions_to_show IS NULL OR questions_to_show = 0
        """)
        
        conn.commit()
        conn.close()
        
        print("✅ Database migration completed successfully!")
        return True
        
    except Exception as e:
        print(f"❌ Migration failed: {e}")
        return False

def main():
    """Main migration function"""
    print("🚀 Starting database migration to v2...")
    
    # Create backup
    if backup_database():
        print("📁 Backup created successfully")
    
    # Run migration
    if migrate_database():
        print("✨ Migration completed! Your database now supports:")
        print("  - Question pool functionality")
        print("  - Random question selection")
        print("  - Question shuffling")
        print("  - Auto-calculated marks")
    else:
        print("💥 Migration failed. Please check the error above.")

if __name__ == '__main__':
    main()
