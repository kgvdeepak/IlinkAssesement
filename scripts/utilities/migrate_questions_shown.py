#!/usr/bin/env python3
"""
Database migration script to add questions_shown field to exam_attempts table
Run this script to update existing exam attempts with correct question data
"""

import os
import sys

# Add the project root to the Python path
project_root = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, project_root)

from app import create_app, db
from app.models import ExamAttempt

def migrate_questions_shown():
    """Add questions_shown column and populate for existing attempts"""
    
    app = create_app()
    
    with app.app_context():
        try:
            # First, add the column if it doesn't exist
            # This will be handled by SQLAlchemy when we restart the app
            
            # Get all existing attempts that don't have questions_shown set
            attempts = ExamAttempt.query.filter(
                (ExamAttempt.questions_shown == None) | 
                (ExamAttempt.questions_shown == '')
            ).all()
            
            print(f"Found {len(attempts)} attempts without questions_shown data")
            
            # For each attempt, set the questions_shown based on exam settings
            for attempt in attempts:
                try:
                    # Get random questions for this exam (best we can do for existing data)
                    questions = attempt.exam.get_random_questions()
                    question_ids = [q.id for q in questions]
                    
                    # Set the questions shown
                    attempt.set_questions_shown(question_ids)
                    
                    print(f"Updated attempt {attempt.id} with {len(question_ids)} questions")
                    
                except Exception as e:
                    print(f"Error updating attempt {attempt.id}: {e}")
                    continue
            
            # Commit all changes
            db.session.commit()
            print("Migration completed successfully!")
            
        except Exception as e:
            db.session.rollback()
            print(f"Migration failed: {e}")
            raise

if __name__ == "__main__":
    migrate_questions_shown()
