"""
Database synchronization utilities for Azure Storage
Provides automatic sync functionality for all database operations
"""

from functools import wraps
from flask import current_app
from app import db
from app.utils.helpers import sync_database_to_azure


class AzureSyncSession:
    """
    Wrapper for SQLAlchemy session that automatically syncs to Azure after commits
    """
    
    def __init__(self, session):
        self._session = session
        self._original_commit = session.commit
        
        # Replace the commit method with our sync-enabled version
        session.commit = self._sync_commit
    
    def _sync_commit(self):
        """Custom commit that syncs to Azure after successful commit (not in development mode)"""
        try:
            # Perform the original commit
            self._original_commit()
            
            # Check if we're in development mode - if so, skip sync back to Azure
            from flask import current_app
            import os
            config_name = os.environ.get('FLASK_CONFIG', 'development')
            if config_name == 'development' or current_app.config.get('DEBUG', False):
                print("🔧 Development mode: Skipping Azure sync after commit")
                return
            
            # Sync to Azure Storage after successful commit (production only)
            sync_database_to_azure("database commit")
            
        except Exception as e:
            # If commit fails, rollback and re-raise
            self._session.rollback()
            raise e
    
    def __getattr__(self, name):
        """Delegate all other attributes to the original session"""
        return getattr(self._session, name)


def enable_auto_sync():
    """
    Enable automatic Azure sync for the current database session
    Call this in routes where you want automatic syncing
    """
    if hasattr(db.session, '_azure_sync_enabled'):
        return  # Already enabled
    
    # Mark as enabled to prevent double-wrapping
    db.session._azure_sync_enabled = True
    
    # Store original commit method
    original_commit = db.session.commit
    
    def sync_commit():
        """Custom commit that syncs to Azure after successful commit (not in development mode)"""
        try:
            # Perform the original commit
            original_commit()
            
            # Check if we're in development mode - if so, skip sync back to Azure
            from flask import current_app
            import os
            config_name = os.environ.get('FLASK_CONFIG', 'development')
            if config_name == 'development' or current_app.config.get('DEBUG', False):
                print("🔧 Development mode: Skipping Azure sync after auto-commit")
                return
            
            # Sync to Azure Storage after successful commit (production only)
            sync_database_to_azure("auto-sync commit")
            
        except Exception as e:
            # If commit fails, rollback and re-raise
            db.session.rollback()
            raise e
    
    # Replace the commit method
    db.session.commit = sync_commit


def sync_after_commit(operation_description=None):
    """
    Decorator to automatically sync to Azure after a function that commits to database (not in development mode)
    """
    def decorator(func):
        @wraps(func)
        def wrapper(*args, **kwargs):
            try:
                # Execute the original function
                result = func(*args, **kwargs)
                
                # Check if we're in development mode - if so, skip sync back to Azure
                from flask import current_app
                import os
                config_name = os.environ.get('FLASK_CONFIG', 'development')
                if config_name == 'development' or current_app.config.get('DEBUG', False):
                    desc = operation_description or f"{func.__name__}"
                    print(f"🔧 Development mode: Skipping Azure sync for {desc}")
                    return result
                
                # Sync to Azure after successful execution (production only)
                desc = operation_description or f"{func.__name__}"
                sync_database_to_azure(desc)
                
                return result
            except Exception as e:
                # If function fails, ensure rollback and re-raise
                try:
                    db.session.rollback()
                except:
                    pass
                raise e
        return wrapper
    return decorator


def commit_and_sync(operation_description="database operation"):
    """
    Helper function to commit and sync in one call (not in development mode)
    Use this instead of db.session.commit() for manual control
    """
    try:
        from flask import current_app
        import os
        
        db.session.commit()
        
        # Check if we're in development mode - if so, skip sync back to Azure
        config_name = os.environ.get('FLASK_CONFIG', 'development')
        if config_name == 'development' or current_app.config.get('DEBUG', False):
            print(f"🔧 Development mode: Skipping Azure sync for {operation_description}")
            return True
        
        # Sync to Azure Storage after successful commit (production only)
        sync_database_to_azure(operation_description)
        return True
    except Exception as e:
        db.session.rollback()
        print(f"❌ Error in commit_and_sync: {e}")
        raise e


def rollback_session():
    """
    Helper function to rollback the current session
    """
    try:
        db.session.rollback()
    except Exception as e:
        print(f"❌ Error in rollback: {e}")
