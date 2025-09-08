"""
Azure AD Authentication routes (OpenID Connect - No admin approval needed)
SECURITY ENHANCED: Proper session isolation and validation
"""
from flask import Blueprint, render_template, redirect, url_for, flash, request, session, current_app
from flask_login import login_user, logout_user, login_required, current_user
from urllib.parse import urlparse
import secrets
from datetime import datetime
from app import db
from app.models import User, UserSession
from app.services.azure_auth_openid import AzureAuthServiceOpenID
from app.utils.db_sync import commit_and_sync
from app.utils.session_security import SessionSecurityManager
from app.utils.session_middleware import require_valid_session

auth_bp = Blueprint('auth', __name__)


def _create_user_session(user, request):
    """Create a new SECURE user session record with proper isolation"""
    try:
        # Use the enhanced session security manager
        new_session = SessionSecurityManager.create_secure_session(user, request)
        current_app.logger.info(f"Secure session created for user {user.email}")
        return new_session
        
    except Exception as e:
        current_app.logger.error(f"CRITICAL: Failed to create secure session for user {user.email}: {str(e)}")
        raise e


@auth_bp.route('/login')
def login():
    """Redirect to Azure AD login"""
    # Clear any existing flash messages to prevent logout message persistence
    session.pop('_flashes', None) if '_flashes' in session else None
    
    if current_user.is_authenticated:
        # If already authenticated, redirect based on role
        if current_user.role == 'admin':
            return redirect(url_for('admin.admin_choice'))
        else:
            return redirect(url_for('exam.dashboard'))
    
    try:
        azure_auth = AzureAuthServiceOpenID()
        auth_url = azure_auth.get_auth_url()
        return redirect(auth_url)
    except Exception as e:
        flash(f'Error initiating Azure AD login: {str(e)}', 'error')
        return render_template('auth/login.html')


@auth_bp.route('/callback')
def callback():
    """Handle Azure AD callback"""
    try:
        auth_code = request.args.get('code')
        if not auth_code:
            error = request.args.get('error_description', 'Authorization failed')
            flash(f'Login failed: {error}', 'error')
            return redirect(url_for('main.index'))
        
        azure_auth = AzureAuthServiceOpenID()
        
        # Exchange code for token
        token_result = azure_auth.get_token_from_code(auth_code)
        if not token_result:
            flash('Failed to get access token from Azure AD', 'error')
            return redirect(url_for('main.index'))
        
        # Get user info from token claims (no API call needed)
        user_info = azure_auth.get_user_info_from_token(token_result)
        if not user_info:
            flash('Failed to get user information from Azure AD token', 'error')
            return redirect(url_for('main.index'))
        
        # Check if user is authorized
        email = user_info.get('mail') or user_info.get('userPrincipalName')
        if not azure_auth.is_user_authorized(email):
            flash('You are not authorized to access this system', 'error')
            return redirect(url_for('main.index'))
        
        # Create or update user
        user = azure_auth.create_or_update_user(user_info)
        if not user:
            flash('Failed to create or update user account', 'error')
            return redirect(url_for('main.index'))        # Login the user
        login_user(user, remember=True)
        
        # Clear any old flash messages before setting welcome message
        session.pop('_flashes', None) if '_flashes' in session else None
        
        # Store user info in session for future use (SECURE)
        session['azure_user_info'] = user_info
        
        # Store user login session with ENHANCED SECURITY
        _create_user_session(user, request)
        
        # Additional security validation with retry logic
        validation_attempts = 0
        max_attempts = 3
        
        while validation_attempts < max_attempts:
            try:
                if SessionSecurityManager.validate_session_integrity():
                    break  # Session is valid
                else:
                    current_app.logger.warning(f"Session validation failed attempt {validation_attempts + 1} for {user.email}")
                    validation_attempts += 1
                    if validation_attempts >= max_attempts:
                        current_app.logger.error(f"CRITICAL: Session validation failed after {max_attempts} attempts for {user.email}")
                        logout_user()
                        session.clear()
                        flash('Session creation failed. Please try logging in again.', 'error')
                        return redirect(url_for('main.index'))
                    
                    # Wait a moment and try again
                    import time
                    time.sleep(0.5)
                    
            except Exception as e:
                current_app.logger.warning(f"Session validation error attempt {validation_attempts + 1} for {user.email}: {str(e)}")
                validation_attempts += 1
                if validation_attempts >= max_attempts:
                    current_app.logger.error(f"CRITICAL: Session validation exception after {max_attempts} attempts for {user.email}")
                    logout_user()
                    session.clear()
                    flash('Session creation failed. Please try logging in again.', 'error')
                    return redirect(url_for('main.index'))
                
                # Wait a moment and try again
                import time
                time.sleep(0.5)
        
        # Redirect to appropriate dashboard based on role
        next_page = request.args.get('next')
        if not next_page or urlparse(next_page).netloc != '':
            if user.role == 'admin':
                # For admin users, show choice page first
                next_page = url_for('admin.admin_choice')
            else:
                # For students, go directly to exam dashboard
                next_page = url_for('exam.dashboard')
        
        flash(f'Welcome, {user.display_name}!', 'success')
        return redirect(next_page)
        
    except Exception as e:
        flash(f'Login failed: {str(e)}', 'error')
        return redirect(url_for('main.index'))


@auth_bp.route('/logout')
@login_required
@require_valid_session
def logout():
    """User logout with secure session cleanup"""
    try:
        # Get session info before clearing
        stored_user_id = session.get('user_id')
        stored_token = session.get('user_session_token')
        
        current_app.logger.info(f"Logout initiated for user {current_user.email}")
        
        # Invalidate session securely
        SessionSecurityManager.invalidate_session(stored_user_id, stored_token)
        
        azure_auth = AzureAuthServiceOpenID()
        logout_url = azure_auth.logout_user()
        logout_user()
        
        # Don't flash here - redirect to Azure logout which will redirect to post_logout
        return redirect(logout_url)
    except Exception as e:
        current_app.logger.error(f"Logout error for user {current_user.email}: {str(e)}")
        logout_user()
        session.clear()
        return redirect(url_for('auth.post_logout'))


@auth_bp.route('/post-logout')
def post_logout():
    """Handle post-logout redirect from Azure AD"""
    # Clear any remaining session data
    session.clear()
    # Use a URL parameter instead of flash message to avoid persistence
    return redirect(url_for('main.index', logout='success'))


@auth_bp.route('/logout-confirm')
def logout_confirm():
    """Logout confirmation page - clears old flash messages"""
    # Clear any old flash messages that might be persisting
    session.pop('_flashes', None) if '_flashes' in session else None
    return redirect(url_for('main.index'))


# Legacy routes - redirect to Azure AD login
@auth_bp.route('/register')
def register():
    """Redirect to Azure AD login for registration"""
    flash('Please use your organization account to sign in.', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/forgot-password')
def forgot_password():
    """Redirect to Azure AD for password reset"""
    flash('Please contact your IT administrator for password reset.', 'info')
    return redirect(url_for('auth.login'))


@auth_bp.route('/reset-password')
@auth_bp.route('/reset-password-direct/<email>')
def reset_password(email=None):
    """Redirect to Azure AD for password reset"""
    flash('Please contact your IT administrator for password reset.', 'info')
    return redirect(url_for('auth.login'))
