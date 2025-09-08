"""
Azure Storage Database and Template Update Script
This script:
1. Downloads exam_portal_dev.db from Azure Storage
2. Applies migration (adds new fields)
3. Uploads updated database back to Azure
4. Downloads sample_questions_template.xlsx from Azure Storage
5. Updates Excel template with Option E support
6. Uploads updated template back to Azure
"""
import os
import sys
import sqlite3
import shutil
import tempfile
from datetime import datetime
import pandas as pd
import openpyxl
from openpyxl.styles import Font, PatternFill, Alignment

# Add app to path for imports
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..', '..'))

from app import create_app, db
from app.services.azure_storage import get_storage_manager, sync_main_database_to_azure
from app.utils.excel_processor import ExcelQuestionProcessor

def download_database_from_azure():
    """Download the current database from Azure Storage"""
    print("📥 Downloading exam_portal_dev.db from Azure Storage...")
    
    try:
        manager = get_storage_manager()
        if not manager:
            print("❌ Azure Storage manager not available")
            return False
        
        # Create local instance directory if it doesn't exist
        instance_dir = os.path.join(os.path.dirname(__file__), '..', '..', 'instance')
        os.makedirs(instance_dir, exist_ok=True)
        
        local_db_path = os.path.join(instance_dir, 'exam_portal_dev.db')
        
        # Backup existing local database if it exists
        if os.path.exists(local_db_path):
            backup_path = f"{local_db_path}.backup_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
            shutil.copy2(local_db_path, backup_path)
            print(f"   📁 Backed up existing local database to: {backup_path}")
        
        # Download from Azure
        success = manager.sync_file_from_azure('exam_portal_dev.db', local_db_path)
        
        if success:
            print(f"✅ Database downloaded successfully to: {local_db_path}")
            return local_db_path
        else:
            print("❌ Failed to download database from Azure Storage")
            return False
            
    except Exception as e:
        print(f"❌ Error downloading database: {e}")
        return False

def apply_migration_to_database(db_path):
    """Apply the v3 migration to the downloaded database"""
    print("🔄 Applying migration to downloaded database...")
    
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
        
        # Check for questions table migrations
        if 'option_e' not in question_columns:
            migrations_needed.append("ALTER TABLE questions ADD COLUMN option_e TEXT")
        
        if not migrations_needed:
            print("✅ Database is already up to date!")
            return True
        
        # Execute migrations
        print(f"   🔄 Applying {len(migrations_needed)} migration(s)...")
        
        for migration in migrations_needed:
            print(f"      Executing: {migration}")
            cursor.execute(migration)
        
        conn.commit()
        print("✅ Migration applied successfully!")
        
        return True
        
    except sqlite3.Error as e:
        print(f"❌ Database error: {e}")
        return False
    except Exception as e:
        print(f"❌ Unexpected error: {e}")
        return False
    finally:
        conn.close()

def upload_database_to_azure(db_path):
    """Upload the updated database back to Azure Storage"""
    print("📤 Uploading updated database to Azure Storage...")
    
    try:
        success = sync_main_database_to_azure(db_path)
        
        if success:
            print("✅ Database uploaded successfully to Azure Storage!")
            return True
        else:
            print("❌ Failed to upload database to Azure Storage")
            return False
            
    except Exception as e:
        print(f"❌ Error uploading database: {e}")
        return False

def download_excel_template_from_azure():
    """Download the Excel template from Azure Storage"""
    print("📥 Downloading sample_questions_template.xlsx from Azure Storage...")
    
    try:
        manager = get_storage_manager()
        if not manager:
            print("❌ Azure Storage manager not available")
            return False
        
        # Create temporary file for Excel template
        temp_dir = tempfile.mkdtemp()
        local_excel_path = os.path.join(temp_dir, 'sample_questions_template.xlsx')
        
        # Try to download existing template
        success = manager.sync_file_from_azure('sample_questions_template.xlsx', local_excel_path)
        
        if success:
            print(f"✅ Excel template downloaded successfully to: {local_excel_path}")
            return local_excel_path
        else:
            print("⚠️  Template not found in Azure Storage, will create new one")
            return None
            
    except Exception as e:
        print(f"❌ Error downloading Excel template: {e}")
        return None

def create_updated_excel_template():
    """Create updated Excel template with Option E support"""
    print("📊 Creating updated Excel template with Option E support...")
    
    try:
        # Create temporary file for new template
        temp_dir = tempfile.mkdtemp()
        template_path = os.path.join(temp_dir, 'sample_questions_template_updated.xlsx')
        
        # Use the ExcelQuestionProcessor to create sample with Option E
        processor = ExcelQuestionProcessor(temp_dir)
        processor.create_sample_excel(template_path)
        
        print(f"✅ Updated Excel template created at: {template_path}")
        return template_path
        
    except Exception as e:
        print(f"❌ Error creating Excel template: {e}")
        return None

def enhance_excel_template(template_path):
    """Enhance the Excel template with better formatting and Option E"""
    print("✨ Enhancing Excel template with better formatting...")
    
    try:
        # Load the workbook
        wb = openpyxl.load_workbook(template_path)
        ws = wb.active
        
        # Define styles
        header_font = Font(bold=True, color="FFFFFF")
        header_fill = PatternFill(start_color="366092", end_color="366092", fill_type="solid")
        header_alignment = Alignment(horizontal="center", vertical="center")
        
        # Style the header row
        for col in range(1, ws.max_column + 1):
            cell = ws.cell(row=1, column=col)
            cell.font = header_font
            cell.fill = header_fill
            cell.alignment = header_alignment
        
        # Adjust column widths
        column_widths = {
            'A': 50,  # Question
            'B': 25,  # Option 1
            'C': 25,  # Option 2
            'D': 25,  # Option 3
            'E': 25,  # Option 4
            'F': 25,  # Option 5 (NEW)
            'G': 15,  # Single/Multi
            'H': 15,  # Answer
            'I': 40   # Explanation
        }
        
        for col_letter, width in column_widths.items():
            ws.column_dimensions[col_letter].width = width
        
        # Add a note about Option E
        note_row = ws.max_row + 2
        ws.cell(row=note_row, column=1, value="Note: Option 5 (Option E) is optional and can be left blank if not needed.")
        note_cell = ws.cell(row=note_row, column=1)
        note_cell.font = Font(italic=True, color="666666")
        
        # Add examples showing Option E usage
        example_row = note_row + 2
        ws.cell(row=example_row, column=1, value="Example with 5 options:")
        ws.cell(row=example_row + 1, column=1, value="Which are programming languages?")
        ws.cell(row=example_row + 1, column=2, value="Python")
        ws.cell(row=example_row + 1, column=3, value="HTML")
        ws.cell(row=example_row + 1, column=4, value="JavaScript")
        ws.cell(row=example_row + 1, column=5, value="CSS")
        ws.cell(row=example_row + 1, column=6, value="Java")
        ws.cell(row=example_row + 1, column=7, value="multiple")
        ws.cell(row=example_row + 1, column=8, value="A,C,E")
        ws.cell(row=example_row + 1, column=9, value="Python, JavaScript, and Java are programming languages.")
        
        # Save the enhanced template
        wb.save(template_path)
        print("✅ Excel template enhanced with formatting and examples")
        
        return True
        
    except Exception as e:
        print(f"❌ Error enhancing Excel template: {e}")
        return False

def upload_excel_template_to_azure(template_path):
    """Upload the updated Excel template to Azure Storage"""
    print("📤 Uploading updated Excel template to Azure Storage...")
    
    try:
        manager = get_storage_manager()
        if not manager:
            print("❌ Azure Storage manager not available")
            return False
        
        success = manager.sync_file_to_azure(template_path, 'sample_questions_template.xlsx')
        
        if success:
            print("✅ Excel template uploaded successfully to Azure Storage!")
            return True
        else:
            print("❌ Failed to upload Excel template to Azure Storage")
            return False
            
    except Exception as e:
        print(f"❌ Error uploading Excel template: {e}")
        return False

def main():
    """Main function to update Azure Storage with new schema and template"""
    print("🚀 Starting Azure Storage Update Process...")
    print("   - Download exam_portal_dev.db from Azure")
    print("   - Apply migration (add new fields)")
    print("   - Upload updated database to Azure")
    print("   - Download/create Excel template")
    print("   - Update template with Option E")
    print("   - Upload updated template to Azure")
    print()
    
    overall_success = True
    
    # Step 1: Download and update database
    print("=" * 60)
    print("PHASE 1: DATABASE UPDATE")
    print("=" * 60)
    
    db_path = download_database_from_azure()
    if db_path:
        if apply_migration_to_database(db_path):
            if upload_database_to_azure(db_path):
                print("✅ Database update completed successfully!")
            else:
                print("❌ Database upload failed")
                overall_success = False
        else:
            print("❌ Database migration failed")
            overall_success = False
    else:
        print("❌ Database download failed")
        overall_success = False
    
    print()
    
    # Step 2: Download and update Excel template
    print("=" * 60)
    print("PHASE 2: EXCEL TEMPLATE UPDATE")
    print("=" * 60)
    
    # Try to download existing template, or create new one
    template_path = download_excel_template_from_azure()
    
    if not template_path:
        # Create new template if download failed
        template_path = create_updated_excel_template()
    
    if template_path:
        if enhance_excel_template(template_path):
            if upload_excel_template_to_azure(template_path):
                print("✅ Excel template update completed successfully!")
            else:
                print("❌ Excel template upload failed")
                overall_success = False
        else:
            print("❌ Excel template enhancement failed")
            overall_success = False
        
        # Clean up temporary file
        try:
            os.remove(template_path)
            shutil.rmtree(os.path.dirname(template_path))
        except:
            pass
    else:
        print("❌ Excel template creation failed")
        overall_success = False
    
    print()
    print("=" * 60)
    print("SUMMARY")
    print("=" * 60)
    
    if overall_success:
        print("🎉 Azure Storage update completed successfully!")
        print("💡 What was updated:")
        print("   📁 exam_portal_dev.db - Added active_from, active_until, option_e fields")
        print("   📊 sample_questions_template.xlsx - Added Option E support and examples")
        print("   🔄 All changes are now available in Azure Storage")
        print()
        print("🚀 Next steps:")
        print("   1. Your Azure Storage now has the latest schema")
        print("   2. Deploy your application - it will use the updated database")
        print("   3. Users can download the new Excel template with Option E support")
    else:
        print("❌ Some operations failed. Please check the errors above.")
        print("💡 You may need to:")
        print("   1. Check Azure Storage credentials")
        print("   2. Verify network connectivity")
        print("   3. Run individual steps manually if needed")

if __name__ == '__main__':
    main()
