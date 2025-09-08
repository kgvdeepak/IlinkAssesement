#!/usr/bin/env python3
"""
Database migration script to add exam_activities table
Run this script to update your database with the new activity tracking table
"""

import sys
import os

# Add the project root to the Python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from app import create_app, db
from app.models import ExamActivity

def create_exam_activities_table():
    """Create the exam_activities table"""
    app = create_app()
    
    with app.app_context():
        try:
            # Create the table
            db.create_all()
            print("✅ Successfully created exam_activities table")
            
            # Verify the table was created
            inspector = db.inspect(db.engine)
            tables = inspector.get_table_names()
            
            if 'exam_activities' in tables:
                print("✅ Table 'exam_activities' exists in database")
                
                # Show table columns
                columns = inspector.get_columns('exam_activities')
                print("\n📋 Table structure:")
                for col in columns:
                    print(f"  - {col['name']}: {col['type']}")
            else:
                print("❌ Table 'exam_activities' was not created")
                
        except Exception as e:
            print(f"❌ Error creating table: {e}")

if __name__ == "__main__":
    create_exam_activities_table()
