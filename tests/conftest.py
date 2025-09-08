"""
Test configuration and fixtures
"""
import pytest
from app import create_app, db
from app.models import User, Exam, Question


@pytest.fixture
def app():
    """Create and configure a new app instance for each test."""
    app = create_app('testing')
    
    with app.app_context():
        db.create_all()
        yield app
        db.drop_all()


@pytest.fixture
def client(app):
    """A test client for the app."""
    return app.test_client()


@pytest.fixture
def runner(app):
    """A test runner for the app's Click commands."""
    return app.test_cli_runner()


@pytest.fixture
def admin_user(app):
    """Create an admin user for testing."""
    with app.app_context():
        user = User(
            username='admin',
            email='admin@test.com',
            first_name='Admin',
            last_name='User',
            role='admin'
        )
        user.set_password('password')
        db.session.add(user)
        db.session.commit()
        return user


@pytest.fixture
def student_user(app):
    """Create a student user for testing."""
    with app.app_context():
        user = User(
            username='student',
            email='student@test.com',
            first_name='Student',
            last_name='User',
            role='student'
        )
        user.set_password('password')
        db.session.add(user)
        db.session.commit()
        return user


@pytest.fixture
def sample_exam(app, admin_user):
    """Create a sample exam for testing."""
    with app.app_context():
        exam = Exam(
            title='Sample Exam',
            description='This is a sample exam',
            duration_minutes=60,
            total_marks=100,
            passing_marks=60,
            is_active=True
        )
        db.session.add(exam)
        db.session.commit()
        
        # Add sample questions
        questions = [
            Question(
                exam_id=exam.id,
                question_text='What is 2 + 2?',
                option_a='3',
                option_b='4',
                option_c='5',
                option_d='6',
                correct_option='B',
                marks=10,
                question_order=1
            ),
            Question(
                exam_id=exam.id,
                question_text='What is the capital of France?',
                option_a='London',
                option_b='Berlin',
                option_c='Paris',
                option_d='Madrid',
                correct_option='C',
                marks=10,
                question_order=2
            )
        ]
        
        for question in questions:
            db.session.add(question)
        
        db.session.commit()
        return exam
