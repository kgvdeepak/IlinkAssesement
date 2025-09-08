#!/usr/bin/env python3
"""
Add sample student users for testing dashboard
"""
import os
import sys
from pathlib import Path

# Add the app directory to the Python path
current_dir = Path(__file__).parent
app_dir = current_dir / '..' / '..'
sys.path.insert(0, str(app_dir))

def add_sample_students():
    """Add sample student users to the database"""
    print("👥 Adding sample student users...")
    
    try:
        from app import create_app, db
        from app.models import User
        
        # Create app context
        app = create_app()
        
        with app.app_context():
            # Sample student data
            sample_students = [
                {
                    'username': 'john.doe',
                    'email': 'john.doe@example.com',
                    'first_name': 'John',
                    'last_name': 'Doe',
                    'password': 'student123'
                },
                {
                    'username': 'jane.smith',
                    'email': 'jane.smith@example.com',
                    'first_name': 'Jane',
                    'last_name': 'Smith',
                    'password': 'student123'
                },
                {
                    'username': 'mike.wilson',
                    'email': 'mike.wilson@example.com',
                    'first_name': 'Mike',
                    'last_name': 'Wilson',
                    'password': 'student123'
                },
                {
                    'username': 'sarah.johnson',
                    'email': 'sarah.johnson@example.com',
                    'first_name': 'Sarah',
                    'last_name': 'Johnson',
                    'password': 'student123'
                },
                {
                    'username': 'david.brown',
                    'email': 'david.brown@example.com',
                    'first_name': 'David',
                    'last_name': 'Brown',
                    'password': 'student123'
                }
            ]
            
            added_count = 0
            
            for student_data in sample_students:
                # Check if user already exists
                existing_user = User.query.filter_by(username=student_data['username']).first()
                if existing_user:
                    print(f"   👤 User {student_data['username']} already exists, skipping...")
                    continue
                
                # Create new student user
                student = User(
                    username=student_data['username'],
                    email=student_data['email'],
                    first_name=student_data['first_name'],
                    last_name=student_data['last_name'],
                    role='student',
                    is_active=True
                )
                student.set_password(student_data['password'])
                
                db.session.add(student)
                added_count += 1
                print(f"   ✅ Added student: {student_data['first_name']} {student_data['last_name']} ({student_data['username']})")
            
            db.session.commit()
            
            # Show final counts
            total_students = User.query.filter_by(role='student').count()
            total_admins = User.query.filter_by(role='admin').count()
            
            print(f"\n📊 Final user counts:")
            print(f"   Students: {total_students}")
            print(f"   Admins: {total_admins}")
            print(f"   Total: {total_students + total_admins}")
            
            print(f"\n✅ Added {added_count} new student users!")
            
            return True
            
    except Exception as e:
        print(f"❌ Error adding sample students: {e}")
        return False

if __name__ == '__main__':
    print("🚀 Adding Sample Student Users")
    print("=" * 40)
    
    success = add_sample_students()
    if success:
        print("\n🎉 Sample students added successfully!")
        print("All students have password: student123")
    else:
        print("\n⚠️ Failed to add sample students.")
