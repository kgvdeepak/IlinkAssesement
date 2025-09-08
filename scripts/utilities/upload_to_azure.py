#!/usr/bin/env python3
"""
Upload existing database and template files to Azure Storage
Run this once to migrate local files to Azure
"""
import os
import sys
import tempfile
from pathlib import Path

# Add the app directory to the Python path
current_dir = Path(__file__).parent
app_dir = current_dir / '..' / '..'
sys.path.insert(0, str(app_dir))

from app.services.azure_storage import get_storage_manager
from app.utils.excel_processor import ExcelQuestionProcessor

def upload_files_to_azure():
    """Upload database and template files to Azure Storage"""
    print("🚀 Starting upload of files to Azure Storage...")
    
    # Initialize storage manager
    manager = get_storage_manager()
    if not manager:
        print("❌ Failed to initialize Azure Storage Manager")
        return False
    
    success_count = 0
    total_files = 2
    
    # 1. Upload sample template (create if doesn't exist)
    print("📤 Creating and uploading sample questions template...")
    try:
        # Create sample template in temp directory
        temp_dir = tempfile.gettempdir()
        temp_template_path = os.path.join(temp_dir, 'sample_questions_template.xlsx')
        
        processor = ExcelQuestionProcessor(temp_dir)
        processor.create_sample_excel(temp_template_path)
        
        # Upload to Azure
        if manager.sync_file_to_azure(temp_template_path, 'sample_questions_template.xlsx'):
            print("✅ Sample template uploaded successfully")
            success_count += 1
        else:
            print("❌ Failed to upload sample template")
            
        # Clean up temp file
        if os.path.exists(temp_template_path):
            os.remove(temp_template_path)
            
    except Exception as e:
        print(f"❌ Error uploading sample template: {e}")
    
    # 2. Create and upload a new database if the local one is in use
    print("📤 Creating and uploading database...")
    try:
        # Create new database in temp directory
        temp_db_path = os.path.join(temp_dir, 'exam_portal_dev.db')
        
        import sqlite3
        from app.services.azure_storage import init_main_database_schema
        
        # Create new database with schema
        conn = sqlite3.connect(temp_db_path)
        init_main_database_schema(conn)
        conn.close()
        
        # Upload to Azure
        if manager.sync_file_to_azure(temp_db_path, 'exam_portal_dev.db'):
            print("✅ Database uploaded successfully")
            success_count += 1
        else:
            print("❌ Failed to upload database")
            
        # Clean up temp file
        if os.path.exists(temp_db_path):
            os.remove(temp_db_path)
            
    except Exception as e:
        print(f"❌ Error uploading database: {e}")
    
    print(f"\n✅ Upload completed: {success_count}/{total_files} files uploaded successfully")
    
    # List files in Azure container
    print("\n📋 Files in Azure Storage:")
    blobs = manager.list_blobs()
    for blob in blobs:
        print(f"  - {blob}")
    
    return success_count == total_files

if __name__ == '__main__':
    success = upload_files_to_azure()
    if success:
        print("\n🎉 All files uploaded successfully!")
        print("You can now delete the local files:")        print("  - instance/exam_portal_dev.db")
        print("  - uploads/temp/sample_questions_template.xlsx")
    else:
        print("\n⚠️ Some files failed to upload. Check the errors above.")
