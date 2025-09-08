"""
Azure AD authentication service using MSAL (No Graph API - OpenID Connect only)
"""
import msal
from flask import current_app, session
from app import db
from app.models import User


class AzureAuthServiceOpenID:
    """Service for handling Azure AD authentication without Graph API"""
    
    def __init__(self):
        self.client_id = current_app.config.get('AZURE_AD_CLIENT_ID')
        self.client_secret = current_app.config.get('AZURE_AD_CLIENT_SECRET')
        self.authority = current_app.config.get('AZURE_AD_AUTHORITY')
        self.redirect_uri = current_app.config.get('AZURE_AD_REDIRECT_URI')
        # Only use OpenID Connect scopes - no Graph API permissions needed
        self.scope = ['openid', 'profile', 'email']
        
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
            result = self.app.acquire_token_by_authorization_code(
                auth_code,
                scopes=self.scope,
                redirect_uri=self.redirect_uri
            )
            return result
        except Exception as e:
            current_app.logger.error(f"Error acquiring token: {str(e)}")
            return None
    
    def get_user_info_from_token(self, token_result):
        """Extract user information from the ID token claims (no API call needed)"""
        try:
            if 'id_token_claims' in token_result:
                claims = token_result['id_token_claims']
                
                # Extract user info from token claims
                user_info = {
                    'id': claims.get('oid'),  # Object ID
                    'userPrincipalName': claims.get('upn') or claims.get('preferred_username'),
                    'mail': claims.get('email') or claims.get('preferred_username'),
                    'givenName': claims.get('given_name', ''),
                    'surname': claims.get('family_name', ''),
                    'name': claims.get('name', ''),
                    'displayName': claims.get('name', '')
                }
                
                return user_info
            else:
                current_app.logger.error("No ID token claims found")
                return None
                
        except Exception as e:
            current_app.logger.error(f"Error extracting user info: {str(e)}")
            return None
    
    def create_or_update_user(self, user_info):
        """Create or update user based on Azure AD token information"""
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
                if user_info.get('givenName'):
                    user.first_name = user_info.get('givenName')
                if user_info.get('surname'):
                    user.last_name = user_info.get('surname')
                user.azure_object_id = azure_object_id
                user.email = email
                current_app.logger.info(f"Updated existing user: {email}")
            else:
                # Create new user (auto-provision)
                # Parse name if available
                display_name = user_info.get('name', '')
                if display_name and ' ' in display_name:
                    name_parts = display_name.split(' ', 1)
                    first_name = name_parts[0]
                    last_name = name_parts[1] if len(name_parts) > 1 else ''
                else:
                    first_name = user_info.get('givenName', display_name or 'User')
                    last_name = user_info.get('surname', '')
                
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
                    first_name=first_name,
                    last_name=last_name,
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
            # Check if the domain is allowed
            domain = email.split('@')[1].lower()
            allowed_domains = ['ilink-systems.com']  # Add more domains as needed
            
            if domain in allowed_domains:
                return True
            else:
                current_app.logger.warning(f"Domain not allowed: {domain}")
                return False
        return False
    
    def logout_user(self):
        """Clear session data for logout"""
        session.clear()
        # Microsoft logout URL with post-logout redirect
        try:
            # Use the post-logout redirect URI configured in the app registration
            post_logout_redirect = current_app.config.get('AZURE_AD_POST_LOGOUT_REDIRECT_URI', 
                current_app.config.get('BASE_URL', 'https://ilinkexam.redhill-8f94919a.westus2.azurecontainerapps.io'))
            logout_url = f"{self.authority}/oauth2/v2.0/logout?post_logout_redirect_uri={post_logout_redirect}"
            return logout_url
        except Exception as e:
            current_app.logger.warning(f"Error generating logout URL: {e}")
            return f"{self.authority}/oauth2/v2.0/logout"
