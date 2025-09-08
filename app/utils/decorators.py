"""
Utility decorators for the application
"""
from functools import wraps
from flask import abort, current_app
from flask_login import current_user


def is_security_disabled():
    """Helper to check if security is disabled in config (for local dev)"""
    try:
        return getattr(current_app.config, 'DISABLE_SECURITY', False) or current_app.config.get('DISABLE_SECURITY', False)
    except Exception:
        return False


def admin_required(f):
    """Decorator to require admin role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if is_security_disabled():
            return f(*args, **kwargs)
        if not current_user.is_authenticated or current_user.role != 'admin':
            abort(403)
        return f(*args, **kwargs)
    return decorated_function


def student_required(f):
    """Decorator to require student role"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if is_security_disabled():
            return f(*args, **kwargs)
        if not current_user.is_authenticated or current_user.role != 'student':
            abort(403)
        return f(*args, **kwargs)
    return decorated_function


def authenticated_required(f):
    """Decorator to require any authenticated user (student or admin)"""
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if is_security_disabled():
            return f(*args, **kwargs)
        if not current_user.is_authenticated:
            abort(401)
        return f(*args, **kwargs)
    return decorated_function
