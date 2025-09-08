#!/usr/bin/env python3
"""
Comprehensive Database Sync Validation Script
This script validates that all database operations are properly syncing to Azure Storage
"""

import os
import sys
import sqlite3
import tempfile
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app import create_app
from app.models import User, Exam, Question, ExamAttempt
from app.utils.db_sync import commit_and_sync
from app.services.azure_storage import (
    get_main_database_path,
    sync_main_database_to_azure_temp,
    ensure_file_available
)


def test_user_operations():
    """Test user create, update, delete operations with sync"""
    print("\n🧪 Testing User Operations...")
    
    try:
        app = create_app()
        with app.app_context():
            # Test user creation
            print("  📝 Testing user creation...")
            test_user = User(
                username="sync_test_user",
                email="sync_test@example.com",
                first_name="Sync",
                last_name="Test",
                role="student"
            )
            test_user.set_password("testpassword123")
            
            from app import db
            db.session.add(test_user)
            commit_and_sync("sync validation test - user creation")
            
            user_id = test_user.id
            print(f"    ✅ Created test user with ID: {user_id}")
            
            # Test user update
            print("  ✏️ Testing user update...")
            test_user.first_name = "Updated"
            commit_and_sync("sync validation test - user update")
            print("    ✅ Updated test user")
            
            # Test user deletion
            print("  🗑️ Testing user deletion...")
            db.session.delete(test_user)
            commit_and_sync("sync validation test - user deletion")
            print("    ✅ Deleted test user")
            
            return True
            
    except Exception as e:
        print(f"    ❌ User operations test failed: {e}")
        return False


def test_exam_operations():
    """Test exam and question operations with sync"""
    print("\n🧪 Testing Exam Operations...")
    
    try:
        app = create_app()
        with app.app_context():
            from app import db
            
            # Test exam creation
            print("  📝 Testing exam creation...")
            test_exam = Exam(
                title="Sync Test Exam",
                description="Test exam for sync validation",
                duration_minutes=60,
                total_marks=100,
                passing_marks=70,
                questions_to_show=10,
                created_by=1,  # Assuming admin user with ID 1 exists
                is_active=True
            )
            
            db.session.add(test_exam)
            commit_and_sync("sync validation test - exam creation")
            
            exam_id = test_exam.id
            print(f"    ✅ Created test exam with ID: {exam_id}")
            
            # Test question creation
            print("  📝 Testing question creation...")
            test_question = Question(
                exam_id=exam_id,
                question_text="What is 2+2?",
                option_a="3",
                option_b="4",
                option_c="5",
                option_d="6",
                correct_option="B",
                marks=10,
                question_order=1
            )
            
            db.session.add(test_question)
            commit_and_sync("sync validation test - question creation")
            
            question_id = test_question.id
            print(f"    ✅ Created test question with ID: {question_id}")
            
            # Clean up
            print("  🧹 Cleaning up test data...")
            db.session.delete(test_question)
            db.session.delete(test_exam)
            commit_and_sync("sync validation test - cleanup")
            print("    ✅ Cleaned up test data")
            
            return True
            
    except Exception as e:
        print(f"    ❌ Exam operations test failed: {e}")
        return False


def compare_local_vs_azure():
    """Compare local database with Azure Storage database"""
    print("\n🔍 Comparing Local vs Azure Database...")
    
    try:
        app = create_app()
        with app.app_context():
            # Get local database counts
            from app import db
            local_users = User.query.count()
            local_exams = Exam.query.count()
            local_questions = Question.query.count()
            local_attempts = ExamAttempt.query.count()
            
            print(f"  📊 Local Database Counts:")
            print(f"    Users: {local_users}")
            print(f"    Exams: {local_exams}")
            print(f"    Questions: {local_questions}")
            print(f"    Exam Attempts: {local_attempts}")
            
            # Download fresh copy from Azure
            temp_dir = tempfile.gettempdir()
            azure_db_path = os.path.join(temp_dir, 'sync_validation', 'exam_portal_dev.db')
            
            print(f"  📥 Downloading fresh copy from Azure...")
            success = ensure_file_available(azure_db_path, 'exam_portal_dev.db')
            
            if not success:
                print("    ❌ Could not download from Azure")
                return False
            
            # Connect to Azure database and count records
            conn = sqlite3.connect(azure_db_path)
            cursor = conn.cursor()
            
            # Check if tables exist and count records
            azure_counts = {}
            tables = ['users', 'exams', 'questions', 'exam_attempts']
            
            for table in tables:
                try:
                    cursor.execute(f"SELECT COUNT(*) FROM {table}")
                    count = cursor.fetchone()[0]
                    azure_counts[table] = count
                except sqlite3.OperationalError:
                    azure_counts[table] = 0
            
            conn.close()
            
            print(f"  📊 Azure Database Counts:")
            print(f"    Users: {azure_counts.get('users', 0)}")
            print(f"    Exams: {azure_counts.get('exams', 0)}")
            print(f"    Questions: {azure_counts.get('questions', 0)}")
            print(f"    Exam Attempts: {azure_counts.get('exam_attempts', 0)}")
            
            # Compare counts
            print(f"\n  🔄 Sync Status:")
            mismatches = 0
            
            comparisons = [
                ('Users', local_users, azure_counts.get('users', 0)),
                ('Exams', local_exams, azure_counts.get('exams', 0)),
                ('Questions', local_questions, azure_counts.get('questions', 0)),
                ('Exam Attempts', local_attempts, azure_counts.get('exam_attempts', 0))
            ]
            
            for name, local_count, azure_count in comparisons:
                if local_count == azure_count:
                    print(f"    ✅ {name}: Local({local_count}) = Azure({azure_count})")
                else:
                    print(f"    ⚠️ {name}: Local({local_count}) ≠ Azure({azure_count})")
                    mismatches += 1
            
            if mismatches == 0:
                print(f"\n  🎉 All databases are in sync!")
                return True
            else:
                print(f"\n  ⚠️ Found {mismatches} mismatches. Consider running manual sync.")
                return False
            
    except Exception as e:
        print(f"    ❌ Comparison failed: {e}")
        return False


def force_full_sync():
    """Force a complete sync of current database to Azure"""
    print("\n🚀 Forcing Full Database Sync...")
    
    try:
        app = create_app()
        with app.app_context():
            db_path = get_main_database_path()
            print(f"  📁 Local database: {db_path}")
            
            success = sync_main_database_to_azure_temp(db_path)
            
            if success:
                print("  ✅ Full sync completed successfully!")
                return True
            else:
                print("  ❌ Full sync failed!")
                return False
                
    except Exception as e:
        print(f"  ❌ Full sync failed: {e}")
        return False


def check_sync_implementation():
    """Check if all routes are using sync-enabled operations"""
    print("\n🔍 Checking Sync Implementation...")
    
    # Check key files for proper sync usage
    files_to_check = [
        'app/routes/auth.py',
        'app/routes/admin.py', 
        'app/routes/exam.py'
    ]
    
    all_good = True
    
    for file_path in files_to_check:
        full_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), file_path)
        
        if os.path.exists(full_path):
            with open(full_path, 'r') as f:
                content = f.read()
                
            # Check for problematic patterns
            old_commits = content.count('db.session.commit()')
            sync_commits = content.count('commit_and_sync(')
            
            print(f"  📄 {file_path}:")
            
            if old_commits > 0:
                print(f"    ⚠️ Found {old_commits} old-style commits")
                all_good = False
            
            if sync_commits > 0:
                print(f"    ✅ Found {sync_commits} sync-enabled commits")
            else:
                print(f"    ℹ️ No sync commits found (might be normal)")
        else:
            print(f"  ❌ File not found: {file_path}")
            all_good = False
    
    if all_good:
        print(f"\n  🎉 All files are using sync-enabled operations!")
    else:
        print(f"\n  ⚠️ Some files still have old-style commits. Please update them.")
    
    return all_good


def main():
    """Main validation function"""
    print("=" * 80)
    print("COMPREHENSIVE DATABASE SYNC VALIDATION")
    print("=" * 80)
    
    results = []
    
    # Run all tests
    results.append(("Sync Implementation Check", check_sync_implementation()))
    results.append(("User Operations Test", test_user_operations()))
    results.append(("Exam Operations Test", test_exam_operations()))
    results.append(("Local vs Azure Comparison", compare_local_vs_azure()))
    
    # Show results summary
    print("\n" + "=" * 80)
    print("VALIDATION RESULTS")
    print("=" * 80)
    
    passed = 0
    total = len(results)
    
    for test_name, success in results:
        status = "✅ PASS" if success else "❌ FAIL"
        print(f"{status} {test_name}")
        if success:
            passed += 1
    
    print(f"\nOverall: {passed}/{total} tests passed")
    
    if passed == total:
        print("🎉 All tests passed! Your sync system is working correctly.")
    else:
        print("⚠️ Some tests failed. Consider running force_full_sync.")
        
        user_input = input("\nWould you like to force a full sync now? (y/n): ")
        if user_input.lower() in ['y', 'yes']:
            force_full_sync()
            print("\n🔄 Re-running comparison after sync...")
            compare_local_vs_azure()
    
    print("\n" + "=" * 80)


if __name__ == "__main__":
    main()
