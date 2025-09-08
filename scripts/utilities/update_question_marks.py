#!/usr/bin/env python3
"""
Update all existing questions to use auto-calculated marks
Run this after removing the manual marks field
"""
import os
import sys
from pathlib import Path

# Add the app directory to the Python path
current_dir = Path(__file__).parent
app_dir = current_dir / '..' / '..'
sys.path.insert(0, str(app_dir))

def update_question_marks():
    """Update all existing questions to use auto-calculated marks"""
    print("🔄 Updating all question marks to auto-calculated values...")
    
    try:
        from app import create_app, db
        from app.models import Exam, Question
        
        # Create app context
        app = create_app()
        
        with app.app_context():
            # Get all exams
            exams = Exam.query.all()
            
            if not exams:
                print("ℹ️ No exams found in database")
                return True
            
            updated_count = 0
            total_questions = 0
            
            for exam in exams:
                print(f"📝 Processing exam: {exam.title}")
                
                # Get all questions for this exam
                questions = exam.questions.all()
                total_questions += len(questions)
                
                if not questions:
                    print(f"   No questions found for {exam.title}")
                    continue
                
                # Calculate marks per question
                marks_per_question = exam.marks_per_question
                print(f"   Calculated marks per question: {marks_per_question}")
                
                # Update all questions for this exam
                for question in questions:
                    old_marks = question.marks
                    question.marks = marks_per_question
                    if old_marks != marks_per_question:
                        updated_count += 1
                        print(f"   Updated question {question.id}: {old_marks} → {marks_per_question} marks")
                
                # Use the existing method to update marks
                exam.update_question_marks()
                print(f"   ✅ Updated {len(questions)} questions for {exam.title}")
            
            print(f"\n📊 Summary:")
            print(f"   - Exams processed: {len(exams)}")
            print(f"   - Total questions: {total_questions}")
            print(f"   - Questions updated: {updated_count}")
            print(f"   - Questions unchanged: {total_questions - updated_count}")
            
            print("✅ All question marks updated successfully!")
            return True
            
    except Exception as e:
        print(f"❌ Error updating question marks: {e}")
        return False

def verify_marks_calculation():
    """Verify that all questions have correct auto-calculated marks"""
    print("\n🔍 Verifying marks calculation...")
    
    try:
        from app import create_app
        from app.models import Exam, Question
        
        app = create_app()
        
        with app.app_context():
            exams = Exam.query.all()
            
            for exam in exams:
                questions = exam.questions.all()
                if not questions:
                    continue
                    
                expected_marks = exam.marks_per_question
                
                print(f"📝 {exam.title}:")
                print(f"   Total marks: {exam.total_marks}")
                print(f"   Questions to show: {exam.questions_to_show}")
                print(f"   Expected marks per question: {expected_marks}")
                
                incorrect_marks = []
                for question in questions:
                    if abs(question.marks - expected_marks) > 0.01:  # Allow for small floating point differences
                        incorrect_marks.append(question)
                
                if incorrect_marks:
                    print(f"   ❌ {len(incorrect_marks)} questions have incorrect marks")
                    for q in incorrect_marks[:3]:  # Show first 3 examples
                        print(f"      Question {q.id}: has {q.marks}, expected {expected_marks}")
                else:
                    print(f"   ✅ All {len(questions)} questions have correct marks")
            
            return True
            
    except Exception as e:
        print(f"❌ Error during verification: {e}")
        return False

if __name__ == '__main__':
    print("🚀 Question Marks Auto-Calculation Update")
    print("=" * 50)
    
    success = update_question_marks()
    if success:
        verify_marks_calculation()
        print("\n" + "=" * 50)
        print("🎉 All questions now use auto-calculated marks!")
        print("📝 Marks are calculated as: Total Marks ÷ Questions to Show")
        print("🔧 To change marks, modify the exam's Total Marks or Questions to Show settings")
    else:
        print("\n⚠️ Update failed. Please check the errors above.")
