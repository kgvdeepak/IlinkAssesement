"""
Azure AD authentication service using MSAL with logout optimizations
"""
import msal
import requests
from flask import current_app, session, url_for
from app import db
from app.models import User


class AzureAuthService:
    """Service for handling Azure AD authentication"""
    
    def __init__(self):
        self.client_id = current_app.config.get('AZURE_AD_CLIENT_ID')
        self.client_secret = current_app.config.get('AZURE_AD_CLIENT_SECRET')
        self.authority = current_app.config.get('AZURE_AD_AUTHORITY')
        self.redirect_uri = current_app.config.get('AZURE_AD_REDIRECT_URI')
        self.scope = ['User.Read']
        
        self.app = msal.ConfidentialClientApplication(
            self.client_id,
            authority=self.authority,
            client_credential=self.client_secret
        )
    
    def get_auth_url(self):
        """Get the authorization URL for Azure AD login"""
        auth_url = self.app.get_authorization_request_url(
            scopes=self.scope,
            redirect_uri=self.redirect_uri
        )
        return auth_url
    
    def get_token_from_code(self, auth_code):
        """Exchange authorization code for access token"""
        try:
            current_app.logger.info("Acquiring token by authorization code")
            result = self.app.acquire_token_by_authorization_code(
                auth_code,
                scopes=self.scope,
                redirect_uri=self.redirect_uri
            )
            
            if result:
                if 'access_token' in result:
                    current_app.logger.info("Token acquired successfully")
                else:
                    current_app.logger.error(f"Token acquisition failed: {result}")
            else:
                current_app.logger.error("No result from token acquisition")
                
            return result
        except Exception as e:
            current_app.logger.error(f"Error acquiring token: {str(e)}", exc_info=True)
            return None
    
    def get_user_info(self, access_token):
        """Get user information from Microsoft Graph API"""
        try:
            current_app.logger.info("Calling Microsoft Graph API for user info")
            headers = {
                'Authorization': f'Bearer {access_token}',
                'Content-Type': 'application/json'
            }
            
            response = requests.get(
                'https://graph.microsoft.com/v1.0/me',
                headers=headers
            )
            
            current_app.logger.info(f"Graph API response status: {response.status_code}")
            
            if response.status_code == 200:
                user_data = response.json()
                current_app.logger.info(f"User data retrieved for: {user_data.get('mail') or user_data.get('userPrincipalName')}")
                return user_data
            else:
                current_app.logger.error(f"Error getting user info: {response.status_code} - {response.text}")
                return None
                
        except Exception as e:
            current_app.logger.error(f"Error calling Graph API: {str(e)}", exc_info=True)
            return None
    
    def create_or_update_user(self, user_info):
        """Create or update user based on Azure AD information"""
        try:
            email = user_info.get('mail') or user_info.get('userPrincipalName')
            azure_object_id = user_info.get('id')
            
            if not email:
                current_app.logger.error("No email found in user info")
                return None
            
            # Check if user exists by email
            user = User.query.filter_by(email=email).first()
            
            if not user:
                # Check if user exists by Azure Object ID
                user = User.query.filter_by(azure_object_id=azure_object_id).first()
            
            if user:
                # Update existing user
                user.first_name = user_info.get('givenName', user.first_name)
                user.last_name = user_info.get('surname', user.last_name)
                user.azure_object_id = azure_object_id
                user.email = email
                current_app.logger.info(f"Updated existing user: {email}")
            else:
                # Create new user (auto-provision)
                # Generate username from email (part before @)
                username = email.split('@')[0].lower()
                
                # Ensure username is unique
                counter = 1
                original_username = username
                while User.query.filter_by(username=username).first():
                    username = f"{original_username}{counter}"
                    counter += 1
                
                user = User(
                    username=username,
                    email=email,
                    password_hash='',  # Empty for Azure AD users
                    first_name=user_info.get('givenName', ''),
                    last_name=user_info.get('surname', ''),
                    azure_object_id=azure_object_id,
                    role='student',  # Default role, can be changed by admin
                    is_active=True
                )
                db.session.add(user)
                current_app.logger.info(f"Created new user: {email}")
            
            db.session.commit()
            return user
            
        except Exception as e:
            current_app.logger.error(f"Error creating/updating user: {str(e)}")
            db.session.rollback()
            return None
    
    def is_user_authorized(self, email):
        """Check if user is authorized to access the system"""
        if email and '@' in email:
            # Check if the domain is allowed (configure as needed)
            domain = email.split('@')[1].lower()
            allowed_domains = ['ilink-systems.com']  # Add more domains as needed
            
            if domain in allowed_domains:
                return True
            else:
                current_app.logger.warning(f"Domain not allowed: {domain}")
                return False
        return False
    
    def logout_user(self):
        """Clear session data and construct optimized Azure AD logout URL with redirect"""
        from flask_login import current_user
        
        # Get user email for logout hint (helps Azure AD process faster)
        logout_hint = None
        if current_user and current_user.is_authenticated:
            logout_hint = current_user.email
        
        # Clear session before constructing logout URL
        session.clear()
        
        # Get the post-logout redirect URI from config
        post_logout_redirect_uri = current_app.config.get('AZURE_AD_POST_LOGOUT_REDIRECT_URI')
        
        # Construct optimized Azure AD logout URL for faster redirect
        logout_url = f"{self.authority}/oauth2/v2.0/logout"
        
        # Build query parameters for optimized logout
        params = []
        
        if post_logout_redirect_uri:
            params.append(f"post_logout_redirect_uri={post_logout_redirect_uri}")
            
        # Add optimization parameters for faster logout
        params.append("prompt=none")  # Skip additional prompts
        
        if logout_hint:
            # Add logout hint to help Azure AD identify the user faster
            params.append(f"logout_hint={logout_hint}")
            
        if params:
            logout_url += "?" + "&".join(params)
        
        current_app.logger.info(f"Optimized Azure AD logout URL: {logout_url}")
        if post_logout_redirect_uri:
            current_app.logger.info(f"Post-logout redirect URI: {post_logout_redirect_uri}")
        if logout_hint:
            current_app.logger.info(f"Logout hint (user): {logout_hint}")
            
        return logout_url
