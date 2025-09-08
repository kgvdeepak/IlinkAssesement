"""
Session validation middleware to prevent session hijacking and user confusion
"""
from flask import request, session, redirect, url_for, flash, current_app
from flask_login import current_user, logout_user
from functools import wraps
from app.utils.session_security import SessionSecurityManager


def session_validation_middleware():
    """
    Middleware to validate session integrity on every request
    PRODUCTION-SAFE: Never throws errors or causes redirect loops
    """
    try:
        import os
        
        # Skip validation for static files and auth routes
        if (request.endpoint and 
            (request.endpoint.startswith('static') or 
             request.endpoint.startswith('auth.') or
             request.endpoint.startswith('regular_auth.') or
             request.endpoint == 'main.index' or
             request.endpoint == 'main.about' or
             request.endpoint == 'main.contact' or
             request.endpoint.endswith('.result') or
             request.endpoint.endswith('.review') or
             request.endpoint.endswith('.download_certificate'))):
            return
          # Skip validation for non-authenticated users
        if not current_user.is_authenticated:
            return
        
        # CONTAINER INSTANCE VALIDATION - Prevent session bleeding between containers
        session_container_id = session.get('container_instance_id')
        current_container_id = current_app.config.get('CONTAINER_INSTANCE_ID')
        
        if session_container_id and current_container_id and session_container_id != current_container_id:
            # EXAM PROTECTION: Check if user is currently taking an exam
            is_taking_exam = (
                request.endpoint and 
                ('exam.' in request.endpoint and 
                 ('take_exam' in request.endpoint or 
                  'submit_answer' in request.endpoint or
                  'exam_progress' in request.endpoint or
                  'finish_exam' in request.endpoint))
            )
            
            if is_taking_exam:
                # CRITICAL: User is taking exam - log but allow graceful continuation
                current_app.logger.warning(f"EXAM SESSION: Container mismatch during exam for {current_user.email}! Session: {session_container_id}, Current: {current_container_id}")
                current_app.logger.warning("EXAM PROTECTION: Allowing session to continue for exam completion")
                
                # Update session with current container ID to prevent repeated warnings
                session['container_instance_id'] = current_container_id
                session['container_migration_occurred'] = True
                session['original_container_id'] = session_container_id
                
                # Continue processing the exam request
                return
            else:
                # Non-exam requests: Apply strict validation
                current_app.logger.error(f"CRITICAL: Session container mismatch! Session from {session_container_id}, current container {current_container_id}, user {current_user.email}")
                logout_user()
                clear_session_completely()
                return

        # IMMEDIATE SESSION INTEGRITY CHECK - Before any other processing
        stored_user_id = session.get('user_id')
        if stored_user_id and stored_user_id != current_user.id:
            # CRITICAL: Session belongs to different user - immediate cleanup
            current_app.logger.error(f"CRITICAL SECURITY BREACH: Session user_id {stored_user_id} does not match current_user.id {current_user.id} for email {current_user.email}")
            logout_user()
            clear_session_completely()
            return
        
        # Check if we're running in production environment
        is_production = (
            os.environ.get('WEBSITE_SITE_NAME') or 
            os.environ.get('CONTAINER_APP_NAME') or 
            os.environ.get('AZURE_CLIENT_ID') or
            os.environ.get('WEBSITE_RESOURCE_GROUP') or
            'azurecontainerapps.io' in str(os.environ.get('WEBSITE_HOSTNAME', '')) or
            'westus2.azurecontainerapps.io' in str(request.host if hasattr(request, 'host') else '')
        )
        
        if is_production:
            # PRODUCTION: STRICT validation but with proper error handling
            try:
                # Only log access for monitoring
                current_app.logger.info(f"Production access: {current_user.email} -> {request.endpoint}")
                
                # Container instance validation
                session_container_id = session.get('container_instance_id')
                current_container_id = current_app.config.get('CONTAINER_INSTANCE_ID')
                
                if session_container_id and current_container_id and session_container_id != current_container_id:
                    current_app.logger.error(f"Session container mismatch: {current_user.email}")
                    logout_user()
                    clear_session_completely()
                    return
                
                # Set session data if missing (for new logins) - SAFE OPERATION
                if not session.get('user_id'):
                    session['user_id'] = current_user.id
                    current_app.logger.info(f"Set missing user_id in session for {current_user.email}")
                
                if not session.get('user_email'):
                    session['user_email'] = current_user.email
                    current_app.logger.info(f"Set missing user_email in session for {current_user.email}")
                
                # Ensure container instance ID is set in session
                if not session.get('container_instance_id'):
                    session['container_instance_id'] = current_container_id
                    current_app.logger.info(f"Set container instance ID in session for {current_user.email}")
                
                # CRITICAL: Check for fresh login to avoid redirect loops
                session_age = None
                if session.get('session_created'):
                    from datetime import datetime
                    try:
                        session_created = datetime.fromisoformat(session['session_created'])
                        session_age = (datetime.utcnow() - session_created).total_seconds()
                    except:
                        session_age = 0
                
                # If session is less than 60 seconds old, skip validation (fresh login)
                if session_age is not None and session_age < 60:
                    current_app.logger.info(f"Fresh login session ({session_age:.1f}s) - skipping validation")
                    return
                
                # CRITICAL SESSION VALIDATION - Always strict in production
                stored_user_id = session.get('user_id')
                if stored_user_id and stored_user_id != current_user.id:
                    current_app.logger.error(f"CRITICAL SECURITY ISSUE: Session user mismatch detected! session_user_id={stored_user_id}, current_user_id={current_user.id}, current_user_email={current_user.email}")
                    # SECURITY: Never "fix" mismatched sessions - this causes user confusion
                    # Instead, force logout and clear session completely
                    logout_user()
                    clear_session_completely()
                    current_app.logger.error(f"SECURITY: Forced logout and session clear due to user ID mismatch")
                    return
                
                # Validate email match as additional security - but be more forgiving for sync issues
                stored_email = session.get('user_email')
                if stored_email and stored_email != current_user.email:
                    # Check if this might be a legitimate email update or sync issue
                    current_app.logger.warning(f"Session email mismatch: session_email={stored_email}, current_email={current_user.email}")
                    
                    # Update session with current email (could be legitimate update)
                    session['user_email'] = current_user.email
                    current_app.logger.info(f"Updated session email for {current_user.email} (possible email sync issue)")
                
            except Exception as e:
                # Even if there's an error, just log it - NEVER REDIRECT
                try:
                    current_app.logger.error(f"Production session middleware error: {str(e)}")
                except:
                    pass  # Even logging can fail - ignore completely
            
            return  # Always exit safely in production
        
        # DEVELOPMENT: Enhanced validation with grace periods (only for local development)
        try:
            session_created = session.get('session_created')
            if session_created:
                try:
                    from datetime import datetime, timedelta
                    created_time = datetime.fromisoformat(session_created)
                    # Give 10 minutes grace period after login in development
                    if datetime.utcnow() - created_time < timedelta(minutes=10):
                        return
                except:
                    pass
            
            # Skip validation for the first 20 requests after login in development
            request_count = session.get('request_count', 0)
            session['request_count'] = request_count + 1
            
            if request_count < 20:
                return
              # Enhanced validation only in development environment
            if not SessionSecurityManager.validate_session_integrity():
                current_app.logger.warning(f"Development session validation failed for user {current_user.email}")
                logout_user()
                clear_session_completely()
                flash('Your session has been terminated for security reasons. Please log in again.', 'error')
                return redirect(url_for('main.index'))
                
        except Exception as e:
            # In development, be very lenient with errors
            current_app.logger.error(f"Development session validation error: {str(e)}")
            # Don't redirect on errors in development either
    
    except Exception as e:
        # ULTIMATE SAFETY: Even if the entire middleware fails, log and continue
        try:
            current_app.logger.error(f"Session middleware critical error: {str(e)}")
        except:
            pass  # Even logging can fail - just continue
        
        # NEVER RETURN ANYTHING THAT COULD CAUSE A REDIRECT
        return


def require_valid_session(f):
    """
    Decorator to ensure valid session for sensitive operations
    PRODUCTION-SAFE: Minimal validation, no confusing flash messages
    """
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if current_user.is_authenticated:
            # Check if we're in production
            import os
            is_production = (
                os.environ.get('WEBSITE_SITE_NAME') or 
                os.environ.get('CONTAINER_APP_NAME') or 
                os.environ.get('AZURE_CLIENT_ID') or
                'azurecontainerapps.io' in str(os.environ.get('WEBSITE_HOSTNAME', ''))
            )
            
            # Check if this is a result/review route (less sensitive operations)
            is_view_only_route = (
                request.endpoint and 
                (request.endpoint.endswith('.result') or 
                 request.endpoint.endswith('.review') or
                 request.endpoint.endswith('.download_certificate'))
            )
            
            # Check if this is an exam-taking route (critical operations)
            is_exam_route = (
                request.endpoint and 
                ('exam.' in request.endpoint and 
                 ('take_exam' in request.endpoint or 
                  'submit_answer' in request.endpoint or
                  'exam_progress' in request.endpoint or
                  'finish_exam' in request.endpoint))
            )
            
            if is_production:
                # PRODUCTION: Strict validation - ensure session integrity
                try:
                    current_app.logger.info(f"Session validation check for {current_user.email}")
                    
                    # Container instance validation
                    session_container_id = session.get('container_instance_id')
                    current_container_id = current_app.config.get('CONTAINER_INSTANCE_ID')
                    
                    if session_container_id and current_container_id and session_container_id != current_container_id:
                        # EXAM PROTECTION: Special handling for exam routes
                        if is_exam_route:
                            current_app.logger.warning(f"EXAM SESSION: Container mismatch during exam for {current_user.email}")
                            current_app.logger.warning("EXAM PROTECTION: Migrating session to current container")
                            
                            # Migrate session to current container for exam continuity
                            session['container_instance_id'] = current_container_id
                            session['container_migration_occurred'] = True
                            session['original_container_id'] = session_container_id
                            
                            # Allow exam to continue
                        else:
                            current_app.logger.error(f"CRITICAL: Session container mismatch for {current_user.email}")
                            logout_user()
                            clear_session_completely()
                            # In production, redirect gracefully instead of showing error
                            return redirect(url_for('main.index'))
                    
                    # Ensure basic session data is set
                    if not session.get('user_id'):
                        session['user_id'] = current_user.id
                        current_app.logger.info(f"Set missing user_id for {current_user.email}")
                    
                    if not session.get('user_email'):
                        session['user_email'] = current_user.email
                        current_app.logger.info(f"Set missing user_email for {current_user.email}")
                    
                    # CRITICAL: Validate user_id matches
                    stored_user_id = session.get('user_id')
                    if stored_user_id and stored_user_id != current_user.id:
                        current_app.logger.error(f"CRITICAL: Session user mismatch for {current_user.email}")
                        logout_user()
                        clear_session_completely()
                        # In production, redirect gracefully instead of showing error
                        return redirect(url_for('main.index'))
                    
                    # For email mismatches, update session (could be legitimate sync)
                    stored_email = session.get('user_email')
                    if stored_email and stored_email != current_user.email:
                        current_app.logger.warning(f"Email mismatch for {current_user.email}, updating session")
                        session['user_email'] = current_user.email
                    
                except Exception as e:
                    current_app.logger.warning(f"Session validation warning: {e}")
                    # For view-only routes, be more forgiving of validation errors
                    if not is_view_only_route:
                        return redirect(url_for('main.index'))
                
                # Allow access in production with proper validation
                return f(*args, **kwargs)
            else:
                # DEVELOPMENT: Be more lenient for view-only routes
                if is_view_only_route:
                    # For result/review routes, only do basic validation
                    try:
                        # Basic session data validation
                        if not session.get('user_id'):
                            session['user_id'] = current_user.id
                        if not session.get('user_email'):
                            session['user_email'] = current_user.email
                        
                        # Only check for critical mismatches
                        stored_user_id = session.get('user_id')
                        if stored_user_id and stored_user_id != current_user.id:
                            current_app.logger.error(f"CRITICAL: Session user mismatch for {current_user.email}")
                            logout_user()
                            clear_session_completely()
                            flash('Session validation failed. Please log in again.', 'warning')
                            return redirect(url_for('main.index'))
                        
                        current_app.logger.info(f"Development view-only access allowed for {current_user.email}")
                        return f(*args, **kwargs)
                        
                    except Exception as e:
                        current_app.logger.warning(f"Session validation warning for view route: {e}")
                        # Be lenient for view routes in development
                        return f(*args, **kwargs)
                else:
                    # DEVELOPMENT: More strict validation for sensitive operations (taking exams)
                    if not SessionSecurityManager.validate_session_integrity():
                        current_app.logger.critical(f"SECURITY ALERT: Invalid session access attempt by {current_user.email}")
                        logout_user()
                        clear_session_completely()
                        # Only show message in development
                        flash('Session validation failed. Please log in again.', 'warning')
                        return redirect(url_for('main.index'))
        return f(*args, **kwargs)
    return decorated_function


def clear_session_completely():
    """
    Completely clear all session data to prevent any cross-user contamination
    """
    try:
        # Clear all session keys
        session_keys = list(session.keys())
        for key in session_keys:
            session.pop(key, None)
        
        # Ensure session is completely clear
        session.clear()
        
        # Regenerate session to get a new session ID
        session.permanent = False
        
        current_app.logger.info("Session completely cleared and regenerated")
        
    except Exception as e:
        current_app.logger.error(f"Error clearing session: {str(e)}")
        # Force clear even if there's an error
        try:
            session.clear()
        except:
            pass
