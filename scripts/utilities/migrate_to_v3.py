"""
Migration script to add new columns for time-based exam activation and Option E support
This migration adds:
1. active_from and active_until columns to the Exam table for time-based activation
2. use_time_restrictions column to the Exam table for scheduling control
3. option_e column to the Question table for 5-option support
"""
import os
import sys
import sqlite3
import shutil
import tempfile
from datetime import datetime

# Add app to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from app import create_app, db
from app.services.azure_storage import sync_main_database_to_azure, get_storage_manager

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
    """Add new columns to the exams and questions tables"""
    db_path = 'instance/exam_portal_dev.db'
    
    if not os.path.exists(db_path):
        print("❌ Database file not found. Please run 'python manage_db.py init' first.")
        return False
    
    try:
        conn = sqlite3.connect(db_path)
        cursor = conn.cursor()
        
        # Check exams table columns
        cursor.execute("PRAGMA table_info(exams)")
        exam_columns = [column[1] for column in cursor.fetchall()]
        
        # Check questions table columns
        cursor.execute("PRAGMA table_info(questions)")
        question_columns = [column[1] for column in cursor.fetchall()]
        
        migrations_needed = []
          # Check for exam table migrations
        if 'active_from' not in exam_columns:
            migrations_needed.append("ALTER TABLE exams ADD COLUMN active_from DATETIME")
        
        if 'active_until' not in exam_columns:
            migrations_needed.append("ALTER TABLE exams ADD COLUMN active_until DATETIME")
        
        if 'use_time_restrictions' not in exam_columns:
            migrations_needed.append("ALTER TABLE exams ADD COLUMN use_time_restrictions BOOLEAN DEFAULT 0")
        
        # Check for questions table migrations
        if 'option_e' not in question_columns:
            migrations_needed.append("ALTER TABLE questions ADD COLUMN option_e TEXT")
        
        if not migrations_needed:
            print("✅ Database is already up to date!")
            return True
          # Execute migrations
        print(f"🔄 Found {len(migrations_needed)} migration(s) to apply...")
        
        for migration in migrations_needed:
            print(f"   Executing: {migration}")
            cursor.execute(migration)
        
        conn.commit()
        print("✅ Migration completed successfully!")
        
        # Set use_time_restrictions based on existing data
        print("🔄 Setting up use_time_restrictions field based on existing exam data...")
        
        # Set use_time_restrictions = True for exams that have time restrictions
        cursor.execute("""
            UPDATE exams 
            SET use_time_restrictions = 1 
            WHERE active_from IS NOT NULL OR active_until IS NOT NULL
        """)
        
        # Set use_time_restrictions = False for exams without time restrictions
        cursor.execute("""
            UPDATE exams 
            SET use_time_restrictions = 0 
            WHERE active_from IS NULL AND active_until IS NULL
        """)
        
        conn.commit()
        print("✅ use_time_restrictions field configured successfully!")
        
        return True
        
    except sqlite3.Error as e:
        print(f"❌ Database error: {e}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False
    finally:
        conn.close()

def sync_to_azure():
    """Sync the migrated database to Azure Storage"""
    print("🔄 Syncing migrated database to Azure Storage...")
    
    try:
        # Check if Azure Storage manager is available
        manager = get_storage_manager()
        if not manager:
            print("⚠️  Azure Storage manager not available. Skipping Azure sync.")
            print("   Migration completed locally. Manual Azure sync may be needed.")
            return False
        
        # Sync the main database to Azure
        db_path = os.path.join(os.path.dirname(__file__), '..', '..', 'instance', 'exam_portal_dev.db')
        success = sync_main_database_to_azure(db_path)
        
        if success:
            print("✅ Database successfully synced to Azure Storage!")
            print("   Azure storage is now up to date with the migration changes.")
            return True
        else:
            print("❌ Failed to sync database to Azure Storage")
            print("   Migration completed locally, but Azure sync failed.")
            print("   Please manually sync or check Azure storage configuration.")
            return False
            
    except Exception as e:
        print(f"❌ Error during Azure sync: {e}")
        print("   Migration completed locally, but Azure sync failed.")
        print("   Please manually sync or check Azure storage configuration.")
        return False

def download_and_update_azure_storage():
    """Download database from Azure, apply migration, and upload back"""
    print("🔄 Downloading database from Azure Storage for migration...")
    
    try:
        manager = get_storage_manager()
        if not manager:
            print("⚠️  Azure Storage manager not available. Using local database only.")
            return False
        
        # Create instance directory if it doesn't exist
        instance_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'instance')
        os.makedirs(instance_dir, exist_ok=True)
        
        local_db_path = os.path.join(instance_dir, 'exam_portal_dev.db')
        
        # Download current database from Azure
        print("   📥 Downloading exam_portal_dev.db from Azure...")
        azure_download_success = manager.sync_file_from_azure('exam_portal_dev.db', local_db_path)
        
        if azure_download_success:
            print("   ✅ Database downloaded from Azure Storage")
        else:
            print("   ⚠️  Could not download from Azure, using local database if available")
        
        return True
        
    except Exception as e:
        print(f"   ❌ Error during Azure download: {e}")
        return False

def update_excel_template_in_azure():
    """Create and upload updated Excel template with Option E to Azure"""
    print("📊 Updating Excel template in Azure Storage...")
    
    try:
        manager = get_storage_manager()
        if not manager:
            print("   ⚠️  Azure Storage manager not available. Skipping template update.")
            return False
        
        # Create temporary directory for template
        import tempfile
        temp_dir = tempfile.mkdtemp()
        template_path = os.path.join(temp_dir, 'sample_questions_template.xlsx')
        
        # Use ExcelQuestionProcessor to create updated template
        from app.utils.excel_processor import ExcelQuestionProcessor
        processor = ExcelQuestionProcessor(temp_dir)
        processor.create_sample_excel(template_path)
        
        # Upload to Azure
        success = manager.sync_file_to_azure(template_path, 'sample_questions_template.xlsx')
        
        # Clean up
        try:
            os.remove(template_path)
            os.rmdir(temp_dir)
        except:
            pass
        
        if success:
            print("   ✅ Excel template updated in Azure Storage with Option E support")
            return True
        else:
            print("   ❌ Failed to update Excel template in Azure Storage")
            return False
            
    except Exception as e:
        print(f"   ❌ Error updating Excel template: {e}")
        return False

def main():
    """Main migration function"""
    print("🚀 Starting migration to v3...")
    print("   - Downloading current database from Azure Storage")
    print("   - Adding time-based exam activation fields")
    print("   - Adding exam scheduling control checkbox")
    print("   - Adding Option E support")
    print("   - Updating Excel template with Option E")
    print("   - Syncing all changes back to Azure Storage")
    print()
    
    # Step 1: Download current database from Azure
    azure_download_success = download_and_update_azure_storage()
    
    # Step 2: Create backup of current state
    if backup_database():
        print()
    
    # Step 3: Run migration on database
    migration_success = migrate_database()
    
    if migration_success:
        print()
        
        # Step 4: Update Excel template in Azure
        template_success = update_excel_template_in_azure()
        
        # Step 5: Sync updated database back to Azure Storage
        azure_sync_success = sync_to_azure()
        
        print()
        if azure_sync_success and template_success:
            print("🎉 Migration completed successfully and synced to Azure!")
            print("📊 Excel template updated with Option E support!")
        elif azure_sync_success:
            print("🎉 Migration completed successfully and synced to Azure!")
            print("⚠️  Excel template update failed - manual update may be needed.")
        else:
            print("🎉 Migration completed successfully (local only)!")
            print("⚠️  Azure sync failed - manual sync may be required.")
        
        print("💡 New features available:")
        print("   - Exams can now be scheduled with active_from/active_until dates")
        print("   - Checkbox to enable/disable time-based scheduling added")
        print("   - Questions can now have an optional 5th option (E)")
        
        if azure_sync_success:
            print("   - All database changes are now available in Azure Storage")
        else:
            print("   - Database changes are available locally, Azure sync pending")
            
        if template_success:
            print("   - Updated Excel template with Option E is available in Azure Storage")
        else:
            print("   - Excel template update pending")
            
    else:
        print()
        print("❌ Migration failed. Please check the error messages above.")
        print("💡 If issues persist, restore from backup and try again.")

if __name__ == '__main__':
    main()
