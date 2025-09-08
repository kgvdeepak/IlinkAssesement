"""
Flask application factory and configuration
"""
from flask import Flask
from flask_sqlalchemy import SQLAlchemy
from flask_migrate import Migrate
from flask_login import LoginManager
from flask_wtf.csrf import CSRFProtect
import os
from datetime import timedelta

# Initialize extensions
db = SQLAlchemy()
migrate = Migrate()
login_manager = LoginManager()
csrf = CSRFProtect()


@login_manager.user_loader
def load_user(user_id):
    """Load user for Flask-Login with session validation"""
    from app.models import User
    from flask import session, current_app
    
    try:
        user = User.query.get(int(user_id))
        if user:
            # Additional security check: validate session data consistency
            stored_user_id = session.get('user_id')
            stored_email = session.get('user_email')
            
            if stored_user_id and stored_user_id != user.id:
                current_app.logger.error(f"CRITICAL: User ID mismatch in session. Session: {stored_user_id}, Loaded: {user.id}")
                return None
                
            if stored_email and stored_email != user.email:
                current_app.logger.error(f"CRITICAL: Email mismatch in session. Session: {stored_email}, Loaded: {user.email}")
                return None
        
        return user
    except Exception as e:
        current_app.logger.error(f"Error loading user {user_id}: {str(e)}")
        return None


def create_app(config_name=None):
    """Application factory pattern"""
    app = Flask(__name__)
      # Load configuration
    if config_name is None:
        config_name = os.environ.get('FLASK_ENV', 'development')
    
    from app.config import config
    app.config.from_object(config[config_name])
      # Override database URI to use Azure Storage
    try:
        from app.services.azure_storage import get_main_database_path, ensure_latest_database_from_azure
        
        # Ensure we have the latest database from Azure on startup (critical for cold starts)
        print("🚀 Cold start: Fetching latest data from Azure Storage...")
        ensure_latest_database_from_azure(force_download=True)
        
        db_path = get_main_database_path()
        app.config['SQLALCHEMY_DATABASE_URI'] = f'sqlite:///{db_path}'
        print(f"✅ Using Azure Storage database: {db_path}")
    except Exception as e:
        print(f"⚠️ Could not configure Azure Storage database: {e}")
        print("Using default database configuration")
      # Initialize extensions
    db.init_app(app)
    migrate.init_app(app, db)
    login_manager.init_app(app)
    csrf.init_app(app)
    
    # Create database tables if they don't exist
    with app.app_context():
        db.create_all()
        
        # Sync database to Azure Storage after creation (only in production)
        config_name = os.environ.get('FLASK_CONFIG', 'development')
        if config_name != 'development' and not app.config.get('DEBUG', False):
            try:
                from app.services.azure_storage import sync_main_database_to_azure_temp, get_main_database_path
                db_path = get_main_database_path()
                sync_main_database_to_azure_temp(db_path)
                print("✅ Database synced to Azure Storage")
            except Exception as e:
                print(f"Warning: Could not sync database to Azure: {e}")
        else:
            print("🔧 Development mode: Skipping initial database sync to Azure")
    
    # Create upload directories
    upload_folder = app.config.get('UPLOAD_FOLDER')
    if upload_folder and not os.path.exists(upload_folder):
        os.makedirs(upload_folder)
    
    temp_folder = os.path.join(upload_folder, 'temp') if upload_folder else None
    if temp_folder and not os.path.exists(temp_folder):
        os.makedirs(temp_folder)
      # Configure login manager
    login_manager.login_view = 'auth.login'
    login_manager.login_message = 'Please log in to access this page.'
    login_manager.login_message_category = 'info'
      # SECURITY ENHANCEMENT: Add session validation middleware with error safety
    @app.before_request
    def validate_session_before_request():
        """Validate session integrity before each request - PRODUCTION SAFE"""
        try:
            from app.utils.session_middleware import session_validation_middleware
            return session_validation_middleware()
        except Exception as e:
            # ULTIMATE SAFETY: If middleware completely fails, just log and continue
            try:
                app.logger.error(f"Session middleware import/execution error: {str(e)}")
            except:
                pass  # Even logging can fail
            return  # Always return None to continue with request
      # Register blueprints
    from app.routes.auth import auth_bp
    from app.routes.regular_auth import regular_auth_bp
    from app.routes.exam import exam_bp
    from app.routes.admin import admin_bp
    from app.routes.main import main_bp
    
    app.register_blueprint(main_bp)
    app.register_blueprint(auth_bp, url_prefix='/auth')
    app.register_blueprint(regular_auth_bp, url_prefix='/auth')
    app.register_blueprint(exam_bp, url_prefix='/exam')
    app.register_blueprint(admin_bp, url_prefix='/admin')# Register Jinja2 filters
    @app.template_filter('local_time')
    def local_time_filter(dt):
        """Convert UTC datetime to local time (UTC+5:30 for IST)"""
        if dt is None:
            return ""
        local_dt = dt + timedelta(hours=5, minutes=30)
        return local_dt.strftime('%Y-%m-%d %H:%M')
    
    @app.template_filter('local_time_friendly')
    def local_time_friendly_filter(dt):
        """Convert UTC datetime to user-friendly local time (UTC+5:30 for IST)"""
        if dt is None:
            return ""
        local_dt = dt + timedelta(hours=5, minutes=30)
        return local_dt.strftime('%d %b %Y, %I:%M %p')
    
    # Register context processors
    @app.context_processor
    def utility_processor():
        """Make utility functions and objects available to templates"""
        from datetime import timedelta
        return {
            'timedelta': timedelta
        }
    
    return app
