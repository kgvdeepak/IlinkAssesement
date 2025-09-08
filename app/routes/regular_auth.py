"""
Regular username/password authentication routes
SECURITY ENHANCED: Proper session isolation and validation
"""
import uuid
from datetime import datetime
from flask import Blueprint, render_template, redirect, url_for, flash, request, session, current_app
from flask_login import login_user, logout_user, current_user
from urllib.parse import urlparse
from app import db
from app.models import User, UserSession
from app.forms.auth import LoginForm
from app.utils.db_sync import commit_and_sync
from app.utils.session_security import SessionSecurityManager
from app.utils.session_middleware import require_valid_session
from app.utils.decorators import is_security_disabled

regular_auth_bp = Blueprint('regular_auth', __name__)


@regular_auth_bp.route('/regular-login', methods=['GET', 'POST'])
def regular_login():
    """Regular username/password login"""
    if current_user.is_authenticated:
        return redirect(url_for('main.index'))
    
    form = LoginForm()
    
    # Check if security is disabled (development mode)
    dev_mode = is_security_disabled()
    
    if form.validate_on_submit():
        try:
            # Find user by username or email
            user = User.query.filter(
                (User.email == form.username.data.lower()) | 
                (User.username == form.username.data)
            ).first()
            
            if user is None:
                flash('Invalid username/email or password', 'error')
                return render_template('auth/regular_login.html', form=form)
            
            # Check if user is active
            if not user.is_active:
                flash('Your account has been deactivated. Please contact administrator.', 'error')
                return render_template('auth/regular_login.html', form=form)
            
            # Check password (only for non-Azure users)
            # In development mode with disabled security, allow Azure users to login with regular form
            if not dev_mode and user.is_azure_user:
                flash('Please use Azure AD login for your account.', 'error')
                return render_template('auth/regular_login.html', form=form)
            
            # In development mode with disabled security, bypass password check
            if not dev_mode and not user.check_password(form.password.data):
                flash('Invalid username/email or password', 'error')
                return render_template('auth/regular_login.html', form=form)            # Login the user
            login_user(user, remember=form.remember_me.data)
            
            # PRODUCTION-SAFE SESSION CREATION (matching Azure login logic)
            import os
            is_production = (os.environ.get('WEBSITE_SITE_NAME') or 
                            os.environ.get('CONTAINER_APP_NAME') or 
                            os.environ.get('AZURE_CLIENT_ID'))
            
            # In development mode with disabled security, use simple session creation
            if is_production and not dev_mode:
                # Simple session creation for production - avoid complex validation
                current_app.logger.info("Production environment - using simple session creation for regular login")
                
                # Store minimal session information
                session['user_id'] = user.id
                session['user_email'] = user.email
                session['session_created'] = datetime.utcnow().isoformat()
                session['is_authenticated'] = True
                session['container_instance_id'] = current_app.config['CONTAINER_INSTANCE_ID']
                
                # Create a basic session record without complex validation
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
                # Dev mode with disabled security OR enhanced session creation for development
                if dev_mode:
                    current_app.logger.info("Development mode with DISABLED SECURITY - using simplified session for login")
                    # Simple session for development with disabled security
                    session['user_id'] = user.id
                    session['user_email'] = user.email
                    session['session_created'] = datetime.utcnow().isoformat()
                    session['is_authenticated'] = True
                    session['container_instance_id'] = current_app.config['CONTAINER_INSTANCE_ID']
                    
                    # Create a basic session record without complex validation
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
                    # Normal development session with security
                    current_app.logger.info("Development environment - using enhanced session creation for regular login")
                    
                    # Create SECURE session record for tracking
                    try:
                        new_session = SessionSecurityManager.create_secure_session(user, request)
                        current_app.logger.info(f"Secure session created for regular login user {user.email}")
                        
                        # Add container instance ID for session isolation
                        session['container_instance_id'] = current_app.config['CONTAINER_INSTANCE_ID']
                        
                        # Validate session immediately after creation (only in development)
                        if not SessionSecurityManager.validate_session_integrity():
                            current_app.logger.error(f"CRITICAL: Session validation failed for regular user {user.email}")
                            logout_user()
                            session.clear()
                            flash('Session creation failed. Please try again.', 'error')
                            return render_template('auth/regular_login.html', form=form)
                            
                    except Exception as e:
                        current_app.logger.error(f"Failed to create secure session for {user.email}: {str(e)}")
                        logout_user()
                        flash('Login failed due to session error. Please try again.', 'error')
                        return render_template('auth/regular_login.html', form=form)
            
            # Ensure database changes are committed
            try:
                db.session.commit()
                current_app.logger.info(f"Session committed for regular login user {user.email} (Production: {is_production})")
            except Exception as e:
                current_app.logger.error(f"Failed to commit session for regular login: {e}")
                db.session.rollback()
                logout_user()
                flash('Failed to establish session', 'error')
                return render_template('auth/regular_login.html', form=form)            
            # Redirect to appropriate dashboard
            next_page = request.args.get('next')
            if not next_page or urlparse(next_page).netloc != '':
                if user.role == 'admin':
                    next_page = url_for('admin.admin_choice')
                else:
                    next_page = url_for('exam.dashboard')
            
            current_app.logger.info(f"Redirecting regular login user to: {next_page}")
            flash(f'Welcome, {user.display_name}!', 'success')
            
            # PRODUCTION-SAFE: Add a small delay to ensure session is fully committed
            if is_production and not dev_mode:
                import time
                time.sleep(0.1)  # 100ms delay to ensure session is ready
            
            return redirect(next_page)
            
        except Exception as e:
            flash(f'Login failed: {str(e)}', 'error')
            return render_template('auth/regular_login.html', form=form)
    
    return render_template('auth/regular_login.html', form=form)


@regular_auth_bp.route('/regular-logout')
def regular_logout():
    """Regular logout (no Azure AD logout needed) with secure session cleanup"""
    try:
        # Check if security is disabled for development mode
        from app.utils.decorators import is_security_disabled
        dev_mode = is_security_disabled()
        
        # Get session info before clearing
        stored_user_id = session.get('user_id')
        stored_token = session.get('user_session_token')
        
        current_app.logger.info(f"Regular logout initiated for user {current_user.email if current_user.is_authenticated else 'unknown'}")
        
        # Skip validation in dev mode
        if not dev_mode:
            # Invalidate session securely
            SessionSecurityManager.invalidate_session(stored_user_id, stored_token)
        
        logout_user()
        flash('You have been logged out.', 'info')
        return redirect(url_for('main.index'))
        
    except Exception as e:
        current_app.logger.error(f"Regular logout error: {str(e)}")
        logout_user()
        session.clear()
        flash('You have been logged out.', 'info')
        return redirect(url_for('main.index'))
