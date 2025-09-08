#!/usr/bin/env python3
"""
Add questions_shown column to exam_attempts table
"""
import sys
import os
sys.path.append(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))))

from app import create_app, db
from app.models import ExamAttempt

def add_questions_shown_column():
    """Add questions_shown column to exam_attempts table"""
    app = create_app()
    
    with app.app_context():
        try:
            # Check if column already exists
            inspector = db.inspect(db.engine)
            columns = [col['name'] for col in inspector.get_columns('exam_attempts')]
            
            if 'questions_shown' in columns:
                print("✅ Column 'questions_shown' already exists in exam_attempts table")
                return True
              # Add the column using raw SQL
            print("📝 Adding 'questions_shown' column to exam_attempts table...")
            with db.engine.connect() as conn:
                conn.execute(db.text("ALTER TABLE exam_attempts ADD COLUMN questions_shown TEXT"))
                conn.commit()
            
            print("✅ Successfully added 'questions_shown' column to exam_attempts table")
            return True
            
        except Exception as e:
            print(f"❌ Error adding column: {e}")
            return False

if __name__ == '__main__':
    success = add_questions_shown_column()
    if success:
        print("🎉 Database schema update completed successfully!")
    else:
        print("💥 Database schema update failed!")
        sys.exit(1)
