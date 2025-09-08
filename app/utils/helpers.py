"""
Utility helpers for the application
"""
import os
import secrets
from PIL import Image
from flask import current_app
from datetime import datetime, timedelta


def save_picture(form_picture, folder):
    """Save uploaded picture with random filename"""
    random_hex = secrets.token_hex(8)
    _, f_ext = os.path.splitext(form_picture.filename)
    picture_fn = random_hex + f_ext
    picture_path = os.path.join(current_app.root_path, 'static', folder, picture_fn)
    
    # Create directory if it doesn't exist
    os.makedirs(os.path.dirname(picture_path), exist_ok=True)
    
    # Resize image
    output_size = (800, 600)
    img = Image.open(form_picture)
    img.thumbnail(output_size)
    img.save(picture_path)
    
    return picture_fn


def sync_database_to_azure(operation_description="database operation"):
    """
    Helper function to sync the main database to Azure Storage after database operations.
    In development mode, this function does nothing (download-only mode).
    """
    try:
        from flask import has_request_context, current_app
        
        # Check if we have a Flask application context
        if not has_request_context():
            try:
                if not current_app:
                    print(f"⏭️ Skipping sync for {operation_description} (no Flask context)")
                    return True
            except RuntimeError:
                print(f"⏭️ Skipping sync for {operation_description} (no Flask context)")
                return True
        
        # Check if we're in development mode - if so, skip sync back to Azure
        config_name = os.environ.get('FLASK_CONFIG', 'development')
        if config_name == 'development' or current_app.config.get('DEBUG', False):
            print(f"🔧 Development mode: Skipping sync for {operation_description} (download-only mode)")
            return True
        
        from app.services.azure_storage import sync_main_database_to_azure_temp, get_main_database_path
        from app.services.sync_manager import _sync_manager
        
        # Force immediate sync for critical operations like user registration
        is_critical_operation = any(keyword in operation_description.lower() for keyword in 
                                  ['user registration', 'password reset', 'user creation', 'registration'])
        
        # Use sync manager to prevent too frequent syncs, EXCEPT for critical operations
        if is_critical_operation or _sync_manager.should_sync_to_azure():
            db_path = get_main_database_path()
            success = sync_main_database_to_azure_temp(db_path)
            if success:
                print(f"✅ Synced {operation_description} to Azure Storage")
                return True
            else:
                print(f"❌ Failed to sync {operation_description} to Azure Storage")
                return False
        else:
            print(f"⏭️ Skipping sync for {operation_description} (too recent)")
            return True
    except Exception as e:
        print(f"⚠️ Warning: Could not sync {operation_description} to Azure: {e}")
        return False


def format_datetime(dt):
    """Format datetime for display"""
    if dt is None:
        return ''
    # Convert UTC time to local time (IST = UTC+5:30)
    local_dt = convert_utc_to_local(dt)
    return local_dt.strftime('%Y-%m-%d %H:%M:%S')


def convert_utc_to_local(utc_dt):
    """Convert UTC datetime to local time (IST = UTC+5:30)"""
    if utc_dt is None:
        return None
    
    # Add 5 hours and 30 minutes to convert to IST
    local_dt = utc_dt + timedelta(hours=5, minutes=30)
    return local_dt


def format_duration(seconds):
    """Format duration in seconds to human readable format"""
    if seconds is None:
        return ''
    
    hours = seconds // 3600
    minutes = (seconds % 3600) // 60
    seconds = seconds % 60
    
    if hours > 0:
        return f"{int(hours)}h {int(minutes)}m {int(seconds)}s"
    elif minutes > 0:
        return f"{int(minutes)}m {int(seconds)}s"
    else:
        return f"{int(seconds)}s"
