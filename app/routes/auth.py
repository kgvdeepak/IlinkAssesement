"""
Azure AD Authentication routes
"""
from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, session, current_app
from flask_login import login_user, logout_user, login_required, current_user
from urllib.parse import urlparse
from app import db
from app.models import User
from app.services.azure_auth import AzureAuthService
from app.utils.db_sync import commit_and_sync

auth_bp = Blueprint('auth', __name__)


@auth_bp.route('/login')
def login():
    """Redirect to Azure AD login"""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    # Check if security is disabled for development mode
    from app.utils.decorators import is_security_disabled
    if is_security_disabled():
        # In development with disabled security, redirect to regular login instead of Azure
        return redirect(url_for('regular_auth.regular_login'))
    
    try:
        azure_auth = AzureAuthService()
        auth_url = azure_auth.get_auth_url()
        return redirect(auth_url)
    except Exception as e:
        flash(f'Error initiating Azure AD login: {str(e)}', 'error')
        return render_template('auth/login.html')


@auth_bp.route('/callback')
def callback():
    """Handle Azure AD callback"""
    from flask import current_app
    
    try:
        current_app.logger.info("Azure AD callback initiated")
        current_app.logger.info(f"Request args: {dict(request.args)}")
        
        auth_code = request.args.get('code')
        if not auth_code:
            error = request.args.get('error_description', 'Authorization failed')
            error_code = request.args.get('error', 'unknown')
            current_app.logger.error(f"No authorization code received. Error: {error_code} - {error}")
            flash(f'Login failed: {error}', 'error')
            return redirect(url_for('main.index'))
        
        current_app.logger.info(f"Authorization code received: {auth_code[:20]}...")
        azure_auth = AzureAuthService()
        
        # Exchange code for token
        current_app.logger.info("Exchanging authorization code for token")
        token_result = azure_auth.get_token_from_code(auth_code)
        
        if not token_result:
            current_app.logger.error("No token result received")
            flash('Failed to get access token from Azure AD', 'error')
            return redirect(url_for('main.index'))
        
        if 'error' in token_result:
            current_app.logger.error(f"Token error: {token_result.get('error')} - {token_result.get('error_description')}")
            flash(f'Token error: {token_result.get("error_description", "Unknown error")}', 'error')
            return redirect(url_for('main.index'))
        
        if 'access_token' not in token_result:
            current_app.logger.error(f"No access token in result: {list(token_result.keys())}")
            flash('Failed to get access token from Azure AD', 'error')
            return redirect(url_for('main.index'))
        
        current_app.logger.info("Access token received successfully")
        
        # Get user info from Microsoft Graph
        current_app.logger.info("Getting user information from Microsoft Graph")
        user_info = azure_auth.get_user_info(token_result['access_token'])
        if not user_info:
            current_app.logger.error("Failed to get user information from Microsoft Graph")
            flash('Failed to get user information from Azure AD', 'error')
            return redirect(url_for('main.index'))
        
        current_app.logger.info(f"User info received: {user_info.get('mail') or user_info.get('userPrincipalName')}")
        
        # Check if user is authorized
        email = user_info.get('mail') or user_info.get('userPrincipalName')
        current_app.logger.info(f"Checking authorization for user: {email}")
        
        if not azure_auth.is_user_authorized(email):
            current_app.logger.warning(f"User not authorized: {email}")
            flash('You are not authorized to access this system', 'error')
            return redirect(url_for('main.index'))        
        current_app.logger.info(f"User authorized: {email}")
        
        # Create or update user
        current_app.logger.info("Creating or updating user account")
        user = azure_auth.create_or_update_user(user_info)
        if not user:
            current_app.logger.error("Failed to create or update user account")
            flash('Failed to create or update user account', 'error')
            return redirect(url_for('main.index'))
        
        current_app.logger.info(f"User account ready: {user.email} (Role: {user.role})")
        
        # Login the user with Flask-Login
        current_app.logger.info("Logging in user with Flask-Login")
        login_user(user, remember=True)
        
        # PRODUCTION-SAFE SESSION CREATION
        import os
        is_production = (os.environ.get('WEBSITE_SITE_NAME') or 
                        os.environ.get('CONTAINER_APP_NAME') or 
                        os.environ.get('AZURE_CLIENT_ID'))
        
        if is_production:
            # Simple session creation for production - avoid complex validation
            current_app.logger.info("Production environment - using simple session creation")
            
            # Store minimal session information with container instance ID
            session['azure_user_info'] = user_info
            session['user_id'] = user.id
            session['user_email'] = user.email
            session['session_created'] = datetime.utcnow().isoformat()
            session['is_authenticated'] = True
            session['container_instance_id'] = current_app.config['CONTAINER_INSTANCE_ID']
            
            # Create a basic session record without complex validation
            import uuid
            from app.models import UserSession
            user_session = UserSession(
                user_id=user.id,
                ip_address=request.environ.get('HTTP_X_FORWARDED_FOR', request.remote_addr),
                user_agent=request.headers.get('User-Agent', ''),
                session_token=str(uuid.uuid4()),
                is_active=True
            )
            db.session.add(user_session)
            session['user_session_id'] = user_session.id
            
        else:
            # Enhanced session creation for development
            current_app.logger.info("Development environment - using enhanced session creation")
            
            # Create secure session with proper isolation
            from app.utils.session_security import SessionSecurityManager
            secure_session = SessionSecurityManager.create_secure_session(user, request)
            
            if not secure_session:
                current_app.logger.error("Failed to create secure session")
                flash('Failed to create secure session', 'error')
                return redirect(url_for('main.index'))
            
            # Store enhanced session information
            session['azure_user_info'] = user_info
            session['user_session_id'] = secure_session.id
            session['session_created'] = datetime.utcnow().isoformat()
            session['user_id'] = user.id
            session['user_email'] = user.email
            session['session_token'] = secure_session.session_token
            session['container_instance_id'] = current_app.config['CONTAINER_INSTANCE_ID']
            session['session_fingerprint'] = SessionSecurityManager.generate_session_fingerprint(
                user.id,
                request.environ.get('HTTP_X_FORWARDED_FOR', request.remote_addr),
                request.headers.get('User-Agent', '')
            )
        
        current_app.logger.info(f"Session created for user {user.email} (Production: {is_production})")
        
        # Ensure database changes are committed
        try:
            db.session.commit()
            current_app.logger.info("Session committed to database")
        except Exception as e:
            current_app.logger.error(f"Failed to commit session: {e}")
            db.session.rollback()
            flash('Failed to establish session', 'error')
            return redirect(url_for('main.index'))
          # Redirect to appropriate dashboard
        next_page = request.args.get('next')
        if not next_page or urlparse(next_page).netloc != '':
            if user.role == 'admin':
                # Give admins a choice between taking test or admin dashboard
                next_page = url_for('admin.admin_choice')
            else:
                # Students go directly to exam dashboard
                next_page = url_for('exam.dashboard')
        
        current_app.logger.info(f"Redirecting user to: {next_page}")
        flash(f'Welcome, {user.display_name}!', 'success')
        
        # PRODUCTION-SAFE: Add a small delay to ensure session is fully committed
        if is_production:
            import time
            time.sleep(0.1)  # 100ms delay to ensure session is ready
        
        return redirect(next_page)
        
    except Exception as e:
        current_app.logger.error(f"Callback error: {str(e)}", exc_info=True)
        flash(f'Login failed: {str(e)}', 'error')
        return redirect(url_for('main.index'))


@auth_bp.route('/logout')
@login_required
def logout():
    """Smart logout - routes Azure AD users to Microsoft logout, regular users to direct logout"""
    try:
        current_app.logger.info(f"Logout initiated for user: {current_user.email} (Azure: {current_user.is_azure_user})")
        
        # Check if user is Azure AD user or regular user
        if current_user.is_azure_user:
            # Azure AD user - go through Microsoft logout flow
            current_app.logger.info("Azure AD user - redirecting to Microsoft logout")
            
            # Update user session record
            session_id = session.get('user_session_id')
            if session_id:
                from app.models import UserSession
                user_session = UserSession.query.get(session_id)
                if user_session:
                    user_session.logout_time = datetime.utcnow()
                    user_session.is_active = False
                    db.session.commit()
            
            azure_auth = AzureAuthService()
            logout_url = azure_auth.logout_user()
            logout_user()
            flash('You have been logged out.', 'info')
            return redirect(logout_url)
        else:
            # Regular user - direct logout without Azure AD
            current_app.logger.info("Regular user - performing direct logout")
            
            # Get session info before clearing
            stored_user_id = session.get('user_id')
            stored_token = session.get('user_session_token')
            
            # Invalidate session securely
            from app.utils.session_security import SessionSecurityManager
            SessionSecurityManager.invalidate_session(stored_user_id, stored_token)
            
            logout_user()
            flash('You have been logged out successfully.', 'info')
            return redirect(url_for('main.index'))
            
    except Exception as e:
        current_app.logger.error(f"Logout error: {str(e)}")
        logout_user()
        flash('You have been logged out.', 'info')
        return redirect(url_for('main.index'))


@auth_bp.route('/logout/callback')
def logout_callback():
    """Handle Azure AD post-logout redirect"""
    try:
        # Clear any remaining session data
        session.clear()
        
        # Set a success message
        flash('You have been logged out successfully.', 'info')
        
        # Redirect to home page with logout success parameter
        return redirect(url_for('main.index', logout='success'))
    except Exception as e:
        # Even if there's an error, ensure user is redirected to home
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
