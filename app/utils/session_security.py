"""
Enhanced session security utilities for preventing session hijacking and user confusion
Critical security fixes for session isolation
"""
import hashlib
import secrets
from datetime import datetime, timedelta
from flask import request, session, current_app
from flask_login import current_user
from app.models import UserSession
from app import db


class SessionSecurityManager:
    """
    Comprehensive session security manager to prevent user session confusion
    and unauthorized access between users
    """
    
    @staticmethod
    def generate_session_fingerprint(user_id, ip_address, user_agent):
        """
        Generate a unique session fingerprint for validation
        Combines user ID, IP, and user agent hash for security
        """
        # Create a unique fingerprint based on user context
        fingerprint_data = f"{user_id}:{ip_address}:{user_agent}"
        fingerprint_hash = hashlib.sha256(fingerprint_data.encode()).hexdigest()[:32]
        return fingerprint_hash
    
    @staticmethod
    def create_secure_session(user, request_obj):
        """
        Create a secure session with proper isolation and validation
        """
        try:
            # Get request details
            ip_address = request_obj.environ.get('HTTP_X_FORWARDED_FOR', request_obj.remote_addr)
            user_agent = request_obj.headers.get('User-Agent', '')
            
            # Generate secure session token and fingerprint
            session_token = secrets.token_urlsafe(64)  # Increased token length
            fingerprint = SessionSecurityManager.generate_session_fingerprint(
                user.id, ip_address, user_agent
            )
            
            # End any existing active sessions for this user
            existing_sessions = UserSession.query.filter_by(
                user_id=user.id,
                is_active=True
            ).all()
            
            for existing_session in existing_sessions:
                existing_session.is_active = False
                existing_session.logout_time = datetime.utcnow()
            
            # Create new secure session record
            new_session = UserSession(
                user_id=user.id,
                ip_address=ip_address,
                user_agent=user_agent,
                session_token=session_token,
                is_active=True
            )
            
            db.session.add(new_session)
            db.session.commit()
            
            # Store secure session data in Flask session
            session.clear()  # Clear any existing session data
            session['user_id'] = user.id
            session['user_session_token'] = session_token
            session['session_fingerprint'] = fingerprint
            session['session_created'] = datetime.utcnow().isoformat()
            session['user_email'] = user.email  # For additional validation
            session.permanent = True
            
            current_app.logger.info(f"Secure session created for user {user.email} with token {session_token[:8]}...")
            return new_session            
        except Exception as e:
            current_app.logger.error(f"Failed to create secure session for user {user.email}: {str(e)}")
            db.session.rollback()
            raise e
    
    @staticmethod
    def validate_session_integrity():
        """
        Validate that the current session belongs to the authenticated user
        Critical security check to prevent session confusion
        Enhanced with grace period for fresh logins
        """
        if not current_user.is_authenticated:
            return False
        
        try:
            # Get session data
            stored_user_id = session.get('user_id')
            stored_token = session.get('user_session_token')
            stored_fingerprint = session.get('session_fingerprint')
            stored_email = session.get('user_email')
            
            # Basic validation - session must have required data
            if not all([stored_user_id, stored_token, stored_email]):
                current_app.logger.warning(f"Session missing required data for user {current_user.email}")
                return False
            
            # Validate user ID matches
            if stored_user_id != current_user.id:
                current_app.logger.error(f"Session user ID mismatch: stored={stored_user_id}, current={current_user.id}")
                return False
            
            # Validate email matches (additional security layer)
            if stored_email != current_user.email:
                current_app.logger.error(f"Session email mismatch: stored={stored_email}, current={current_user.email}")
                return False
            
            # Validate session fingerprint (more lenient for recent logins)
            if stored_fingerprint:
                current_ip = request.environ.get('HTTP_X_FORWARDED_FOR', request.remote_addr)
                current_user_agent = request.headers.get('User-Agent', '')
                expected_fingerprint = SessionSecurityManager.generate_session_fingerprint(
                    current_user.id, current_ip, current_user_agent
                )
                
                if stored_fingerprint != expected_fingerprint:
                    current_app.logger.warning(f"Session fingerprint mismatch for user {current_user.email}")
                    # Don't fail on fingerprint mismatch alone (user might be on different network)
                    # But log it for security monitoring
            
            # Validate session exists in database and is active
            db_session = UserSession.query.filter_by(
                user_id=current_user.id,
                session_token=stored_token,
                is_active=True
            ).first()
            
            if not db_session:
                current_app.logger.error(f"Session token not found in database for user {current_user.email}")
                
                # Check if this is a very fresh login (within 1 minute)
                session_created = session.get('session_created')
                if session_created:
                    try:
                        created_time = datetime.fromisoformat(session_created)
                        if datetime.utcnow() - created_time < timedelta(minutes=1):
                            current_app.logger.warning(f"Session not found in DB but login is fresh for {current_user.email}")
                            return True  # Allow fresh logins some time to sync
                    except:
                        pass
                
                return False
            
            # Check session age (additional security)
            session_created = session.get('session_created')
            if session_created:
                created_time = datetime.fromisoformat(session_created)
                max_age = timedelta(hours=current_app.config.get('PERMANENT_SESSION_LIFETIME', timedelta(hours=2)).total_seconds() / 3600)
                
                if datetime.utcnow() - created_time > max_age:
                    current_app.logger.warning(f"Session expired for user {current_user.email}")
                    return False
            
            return True
            
        except Exception as e:
            current_app.logger.error(f"Session validation error for user {current_user.email}: {str(e)}")
            
            # Check if this is a very fresh login and be more lenient
            session_created = session.get('session_created')
            if session_created:
                try:
                    created_time = datetime.fromisoformat(session_created)
                    if datetime.utcnow() - created_time < timedelta(minutes=1):
                        current_app.logger.warning(f"Session validation error for fresh login for {current_user.email}: {str(e)}")
                        return True  # Be lenient for fresh logins
                except:
                    pass
            
            return False
    
    @staticmethod
    def invalidate_session(user_id=None, session_token=None):
        """
        Securely invalidate a session
        """
        try:
            if user_id and session_token:
                # Invalidate specific session
                user_session = UserSession.query.filter_by(
                    user_id=user_id,
                    session_token=session_token,
                    is_active=True
                ).first()
                
                if user_session:
                    user_session.is_active = False
                    user_session.logout_time = datetime.utcnow()
                    db.session.commit()
            
            # Clear Flask session
            session.clear()
            current_app.logger.info(f"Session invalidated for user_id={user_id}")
            
        except Exception as e:
            current_app.logger.error(f"Failed to invalidate session: {str(e)}")
            db.session.rollback()
    
    @staticmethod
    def cleanup_expired_sessions():
        """
        Clean up expired sessions from database
        Should be called periodically
        """
        try:
            max_age = timedelta(hours=24)  # Clean up sessions older than 24 hours
            cutoff_time = datetime.utcnow() - max_age
            
            expired_sessions = UserSession.query.filter(
                UserSession.login_time < cutoff_time,
                UserSession.is_active == True
            ).all()
            
            for expired_session in expired_sessions:
                expired_session.is_active = False
                expired_session.logout_time = datetime.utcnow()
            
            db.session.commit()
            current_app.logger.info(f"Cleaned up {len(expired_sessions)} expired sessions")
            
        except Exception as e:
            current_app.logger.error(f"Failed to cleanup expired sessions: {str(e)}")
            db.session.rollback()


def validate_user_session():
    """
    Decorator/middleware function to validate session integrity
    """
    if current_user.is_authenticated:
        if not SessionSecurityManager.validate_session_integrity():
            current_app.logger.error(f"Session validation failed for user {current_user.email}")
            # Force logout and clear session
            from flask_login import logout_user
            logout_user()
            session.clear()
            return False
    return True
