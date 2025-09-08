"""
Database Management CLI for Ilink Exam Portal
This script provides commands for database initialization, seeding, and management.
"""
import os
import sys
import click
from flask.cli import with_appcontext

# Add current directory to path for imports
sys.path.insert(0, os.path.dirname(__file__))

from app import create_app, db
from app.models import User, Exam, Question, ExamAttempt, Answer


def get_app():
    """Get or create Flask application"""
    return create_app(os.getenv('FLASK_CONFIG') or 'development')


@click.group()
def cli():
    """Database management commands for Ilink Exam Portal"""
    pass


@cli.command()
@click.option('--drop', is_flag=True, help='Drop existing tables before creating')
def init(drop):
    """Initialize the database tables"""
    app = get_app()
    with app.app_context():
        if drop:
            click.echo('Dropping existing tables...')
            db.drop_all()
        
        click.echo('Creating database tables...')
        db.create_all()
        click.echo('✅ Database tables created successfully!')


@cli.command()
@click.option('--admin-password', default='admin123', help='Password for admin user')
@click.option('--student-password', default='student123', help='Password for student user')
def seed(admin_password, student_password):
    """Seed the database with initial data"""
    app = get_app()
    with app.app_context():
        # Check if already seeded
        if User.query.filter_by(username='admin').first():
            click.echo('⚠️  Database already seeded. Use --force to override.')
            return
        
        click.echo('Seeding database with initial data...')        # Create admin user
        admin = User(
            username='admin',
            email='admin@ilink-systems.com',
            password_hash='',  # Empty for Azure AD users
            first_name='Admin',
            last_name='User',
            role='admin'
        )
        db.session.add(admin)
        click.echo('👤 Admin user created')
        
        # Create sample student
        student = User(
            username='student',
            email='student@ilink-systems.com',
            password_hash='',  # Empty for Azure AD users
            first_name='John',
            last_name='Doe',
            role='student'
        )
        db.session.add(student)
        click.echo('👤 Sample student created')
        
        # Create sample exam
        exam = Exam(
            title='Sample Python Quiz',
            description='A basic Python programming quiz for beginners',
            duration_minutes=30,
            total_marks=50,
            passing_marks=30,
            is_active=True
        )
        db.session.add(exam)
        db.session.flush()  # Get the exam ID
        
        # Add sample questions
        questions_data = [
            {
                'text': 'What is the correct way to create a function in Python?',
                'options': ['function myFunc():', 'def myFunc():', 'create myFunc():', 'func myFunc():'],
                'correct': 'B'
            },
            {
                'text': 'Which of the following is used to define a block of code in Python?',
                'options': ['Brackets []', 'Parentheses ()', 'Indentation', 'Quotation marks'],
                'correct': 'C'
            },
            {
                'text': 'What is the output of: print(2 ** 3)?',
                'options': ['6', '8', '9', '23'],
                'correct': 'B'
            },
            {
                'text': 'Which method is used to add an element to a list?',
                'options': ['add()', 'append()', 'insert()', 'push()'],
                'correct': 'B'
            },
            {
                'text': 'What does the len() function do?',
                'options': ['Returns the last element', 'Returns the length', 'Returns the first element', 'Removes an element'],
                'correct': 'B'
            }
        ]
        
        for i, q in enumerate(questions_data, 1):
            question = Question(
                exam_id=exam.id,
                question_text=q['text'],
                option_a=q['options'][0],
                option_b=q['options'][1],
                option_c=q['options'][2],
                option_d=q['options'][3],
                correct_option=q['correct'],
                marks=10,
                question_order=i
            )
            db.session.add(question)
        
        db.session.commit()
        click.echo('📝 Sample exam and questions created')
        click.echo('✅ Database seeded successfully!')
        
        # Display credentials
        click.echo('\n🔑 Default Credentials:')
        click.echo(f'   Admin: username=admin, password={admin_password}')
        click.echo(f'   Student: username=student, password={student_password}')


@cli.command()
@click.option('--force', is_flag=True, help='Force seed even if data exists')
@click.option('--admin-password', default='admin123', help='Password for admin user')
@click.option('--student-password', default='student123', help='Password for student user')
def force_seed(force, admin_password, student_password):
    """Force seed the database (overwrites existing data)"""
    app = get_app()
    with app.app_context():
        if force or click.confirm('This will delete all existing data. Continue?'):
            click.echo('Clearing existing data...')
            db.drop_all()
            db.create_all()
            
            # Call seed function
            ctx = click.get_current_context()
            ctx.invoke(seed, admin_password=admin_password, student_password=student_password)


@cli.command()
def reset():
    """Reset the database (drop and recreate all tables)"""
    app = get_app()
    with app.app_context():
        if click.confirm('This will delete ALL data. Are you sure?'):
            click.echo('Dropping all tables...')
            db.drop_all()
            click.echo('Creating fresh tables...')
            db.create_all()
            click.echo('✅ Database reset completed!')


@cli.command()
def status():
    """Show database status and statistics"""
    app = get_app()
    with app.app_context():
        try:
            users = User.query.count()
            exams = Exam.query.count()
            questions = Question.query.count()
            attempts = ExamAttempt.query.count()
            
            click.echo('📊 Database Status:')
            click.echo(f'   Users: {users}')
            click.echo(f'   Exams: {exams}')
            click.echo(f'   Questions: {questions}')
            click.echo(f'   Exam Attempts: {attempts}')
            
            # Check if seeded
            admin = User.query.filter_by(username='admin').first()
            if admin:
                click.echo('✅ Database is seeded with default data')
            else:
                click.echo('⚠️  Database not seeded. Run: python manage_db.py seed')
                
        except Exception as e:
            click.echo(f'❌ Database connection failed: {str(e)}')
            click.echo('💡 Try running: python manage_db.py init')


@cli.command()
def setup():
    """Complete setup: initialize and seed database"""
    click.echo('🚀 Setting up Ilink Exam Portal Database...')
    
    app = get_app()
    with app.app_context():
        # Initialize
        click.echo('1. Initializing database...')
        db.create_all()
        
        # Seed if not already done
        if not User.query.filter_by(username='admin').first():
            click.echo('2. Seeding with initial data...')
            ctx = click.get_current_context()
            ctx.invoke(seed)
        else:
            click.echo('2. Database already seeded, skipping...')
        
        click.echo('\n🎉 Setup completed successfully!')
        click.echo('🌐 You can now run: python run.py')


@cli.command()
def migrate_multichoice():
    """Migrate existing database to support multi-choice questions"""
    app = get_app()
    with app.app_context():
        click.echo('Starting multi-choice migration...')
        
        # Add question_type column to questions table if it doesn't exist
        try:
            with db.engine.connect() as conn:
                conn.execute(db.text("ALTER TABLE questions ADD COLUMN question_type VARCHAR(20) DEFAULT 'single_choice'"))
                conn.commit()
            click.echo('✅ Added question_type column to questions table')
        except Exception as e:
            if 'already exists' in str(e) or 'duplicate column' in str(e).lower():
                click.echo('⚠️  question_type column already exists')
            else:
                click.echo(f'❌ Error adding question_type column: {e}')
        
        # Extend correct_option column length if needed
        try:
            with db.engine.connect() as conn:
                conn.execute(db.text("ALTER TABLE questions MODIFY COLUMN correct_option VARCHAR(10)"))
                conn.commit()
            click.echo('✅ Extended correct_option column length')
        except Exception as e:
            if 'already exists' in str(e) or 'nothing to alter' in str(e).lower():
                click.echo('⚠️  correct_option column already has correct length')
            else:
                click.echo(f'❌ Error modifying correct_option column: {e}')
        
        # Extend selected_option column length in answers table
        try:
            with db.engine.connect() as conn:
                conn.execute(db.text("ALTER TABLE answers MODIFY COLUMN selected_option VARCHAR(10)"))
                conn.commit()
            click.echo('✅ Extended selected_option column length in answers table')
        except Exception as e:
            if 'already exists' in str(e) or 'nothing to alter' in str(e).lower():
                click.echo('⚠️  selected_option column already has correct length')
            else:
                click.echo(f'❌ Error modifying selected_option column: {e}')
        
        # Update existing questions to have default question_type if NULL
        try:
            with db.engine.connect() as conn:
                result = conn.execute(db.text("UPDATE questions SET question_type = 'single_choice' WHERE question_type IS NULL"))
                conn.commit()
                if result.rowcount > 0:
                    click.echo(f'✅ Updated {result.rowcount} questions with default question_type')
                else:
                    click.echo('⚠️  No questions needed question_type update')
        except Exception as e:
            click.echo(f'❌ Error updating question types: {e}')
        
        click.echo('✅ Multi-choice migration completed!')


@cli.command()
def sync_azure():
    """Sync database to Azure Storage (production only)"""
    config_name = os.environ.get('FLASK_CONFIG', 'development')
    
    if config_name == 'development':
        click.echo('🔧 Development mode detected: Skipping Azure Storage sync')
        click.echo('💡 In development mode, only download from Azure is enabled')
        click.echo('   Changes made locally will not sync back to Azure Storage')
        return
    
    click.echo('🔄 Syncing database to Azure Storage...')
    
    try:
        from app.services.azure_storage import sync_main_database_to_azure, get_storage_manager
        
        # Check if Azure Storage is configured
        manager = get_storage_manager()
        if not manager:
            click.echo('❌ Azure Storage not configured. Check environment variables.')
            click.echo('   Required: AZURE_STORAGE_CONNECTION_STRING')
            return
        
        # Sync the database
        success = sync_main_database_to_azure()
        
        if success:
            click.echo('✅ Database successfully synced to Azure Storage!')
        else:
            click.echo('❌ Failed to sync database to Azure Storage')
            
    except ImportError:
        click.echo('❌ Azure Storage module not available')
    except Exception as e:
        click.echo(f'❌ Error syncing to Azure: {str(e)}')


@cli.command()
def deploy_setup():
    """Complete deployment setup: initialize, seed, and sync to Azure"""
    click.echo('🚀 Setting up Ilink Exam Portal for Deployment...')
    
    app = get_app()
    with app.app_context():
        # Run migration first (if needed)
        click.echo('1. Checking for database migrations...')
        try:
            from scripts.utilities.migrate_to_v3 import migrate_database
            migrate_database()
        except Exception as e:
            click.echo(f'⚠️  Migration check failed: {str(e)}')
            click.echo('   Continuing with setup...')
        
        # Initialize
        click.echo('2. Initializing database...')
        db.create_all()
        
        # Seed if not already done
        if not User.query.filter_by(username='admin').first():
            click.echo('3. Seeding with initial data...')
            ctx = click.get_current_context()
            ctx.invoke(seed)
        else:
            click.echo('3. Database already seeded, skipping...')
        
        # Sync to Azure Storage (skip in development mode)
        config_name = os.environ.get('FLASK_CONFIG', 'development')
        if config_name != 'development':
            click.echo('4. Syncing to Azure Storage...')
            ctx = click.get_current_context()
            ctx.invoke(sync_azure)
        else:
            click.echo('4. Development mode detected: Skipping Azure Storage sync...')
        
        click.echo('\n🎉 Deployment setup completed successfully!')
        if config_name == 'development':
            click.echo('🔧 Development mode: Database changes will not sync to Azure')
        else:
            click.echo('🌐 Application is ready for deployment')


@cli.command()
def download_azure():
    """Download latest database from Azure Storage (useful in development)"""
    click.echo('📥 Downloading latest database from Azure Storage...')
    
    try:
        from app.services.azure_storage import ensure_latest_database_from_azure, get_storage_manager
        
        # Check if Azure Storage is configured
        manager = get_storage_manager()
        if not manager:
            click.echo('❌ Azure Storage not configured. Check environment variables.')
            click.echo('   Required: AZURE_STORAGE_CONNECTION_STRING')
            return
        
        # Force download the latest database
        success = ensure_latest_database_from_azure(force_download=True)
        
        if success:
            click.echo('✅ Latest database successfully downloaded from Azure Storage!')
            click.echo('🔧 Your local database is now up-to-date with production data')
        else:
            click.echo('❌ Failed to download database from Azure Storage')
            
    except ImportError:
        click.echo('❌ Azure Storage module not available')
    except Exception as e:
        click.echo(f'❌ Error downloading from Azure: {str(e)}')


if __name__ == '__main__':
    cli()
