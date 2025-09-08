"""
Configuration settings for the application
"""
import os
import uuid
from datetime import timedelta


class Config:
    """Base configuration"""
    SECRET_KEY = os.environ.get('SECRET_KEY') or 'dev-secret-key-change-in-production'
    SQLALCHEMY_TRACK_MODIFICATIONS = False
      # ENHANCED Session configuration for security
    PERMANENT_SESSION_LIFETIME = timedelta(hours=2)
    SESSION_COOKIE_SECURE = True  # Use HTTPS only
    SESSION_COOKIE_HTTPONLY = True  # Prevent XSS
    SESSION_COOKIE_SAMESITE = 'Lax'  # CSRF protection
    SESSION_COOKIE_NAME = 'ilink_exam_session'  # Custom session cookie name
    SESSION_REFRESH_EACH_REQUEST = True  # Refresh session on each request
    # Additional security: regenerate session ID periodically
    SESSION_REGENERATE_ID = True
      # Upload configuration
    MAX_CONTENT_LENGTH = 16 * 1024 * 1024  # 16MB max file size
    UPLOAD_FOLDER = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), 'uploads')
    
    # Allowed file extensions
    ALLOWED_EXTENSIONS = {'xlsx', 'xls', 'csv'}
    
    # Pagination
    ITEMS_PER_PAGE = 20    # Azure Storage (if using)
    AZURE_STORAGE_CONNECTION_STRING = os.environ.get('AZURE_STORAGE_CONNECTION_STRING', 
        'DefaultEndpointsProtocol=https;AccountName=ilinkassessment;AccountKey=1migKMKwoKgpGgpUg9+f1N1r2S98clmd2wl0enHVVnoV3ELC2GuQ1XrGh6DxLZAF/o2BA48JaS6g+AStsdaFqw==;EndpointSuffix=core.windows.net')
    AZURE_CONTAINER_NAME = os.environ.get('AZURE_CONTAINER_NAME', 'ilinkcopilot')
      # Azure AD Configuration
    AZURE_AD_CLIENT_ID = os.environ.get('AZURE_AD_CLIENT_ID', '028f0668-24da-431f-a75f-239ce4043f7e')
    AZURE_AD_CLIENT_SECRET = os.environ.get('AZURE_AD_CLIENT_SECRET', 'sYV8Q~lrO3HVXKkpC9HqBUO.BWyH4LzsT~3bKbi9')
    AZURE_AD_TENANT_ID = os.environ.get('AZURE_AD_TENANT_ID', 'a8e5d571-43e8-4c3c-96be-344156cf6887')
    
    # Base URL for the application
    BASE_URL = os.environ.get('BASE_URL', 'https://ilinkexam.redhill-8f94919a.westus2.azurecontainerapps.io')
      # Azure AD Redirect URI - constructed from base URL
    AZURE_AD_REDIRECT_URI = os.environ.get('AZURE_AD_REDIRECT_URI', f'{BASE_URL}/auth/callback')
    AZURE_AD_POST_LOGOUT_REDIRECT_URI = os.environ.get('AZURE_AD_POST_LOGOUT_REDIRECT_URI', BASE_URL)
    AZURE_AD_AUTHORITY = f'https://login.microsoftonline.com/{AZURE_AD_TENANT_ID}'
    AZURE_AD_SCOPE = ['User.Read']

    # Container Instance ID for session isolation (prevents session bleeding)
    CONTAINER_INSTANCE_ID = os.environ.get('CONTAINER_INSTANCE_ID') or str(uuid.uuid4())[:8]


class DevelopmentConfig(Config):
    """Development configuration"""
    DEBUG = True    # Override base URL for development
    BASE_URL = os.environ.get('BASE_URL', 'http://localhost:5000')
    AZURE_AD_REDIRECT_URI = os.environ.get('AZURE_AD_REDIRECT_URI', f'{BASE_URL}/auth/callback')
    AZURE_AD_POST_LOGOUT_REDIRECT_URI = os.environ.get('AZURE_AD_POST_LOGOUT_REDIRECT_URI', BASE_URL)
    
    # Development session config - less strict
    SESSION_COOKIE_SECURE = False  # Allow HTTP in development
    
    # Use Azure Storage for database - the path will be set dynamically
    SQLALCHEMY_DATABASE_URI = os.environ.get('DEV_DATABASE_URL') or \
        'sqlite:///exam_portal_dev.db'

    # Disable security for local development
    DISABLE_SECURITY = True


class TestingConfig(Config):
    """Testing configuration"""
    TESTING = True
    SQLALCHEMY_DATABASE_URI = os.environ.get('TEST_DATABASE_URL') or \
        'sqlite:///exam_portal_test.db'
    WTF_CSRF_ENABLED = False


class ProductionConfig(Config):
    """Production configuration"""
    DEBUG = False    # Force production base URL
    BASE_URL = os.environ.get('BASE_URL', 'https://ilinkexam.redhill-8f94919a.westus2.azurecontainerapps.io')
    AZURE_AD_REDIRECT_URI = os.environ.get('AZURE_AD_REDIRECT_URI', f'{BASE_URL}/auth/callback')
    AZURE_AD_POST_LOGOUT_REDIRECT_URI = os.environ.get('AZURE_AD_POST_LOGOUT_REDIRECT_URI', BASE_URL)
    SQLALCHEMY_DATABASE_URI = os.environ.get('DATABASE_URL') or \
        'sqlite:///exam_portal_dev.db'


# Configuration dictionary
config = {
    'development': DevelopmentConfig,
    'testing': TestingConfig,
    'production': ProductionConfig,
    'default': DevelopmentConfig
}
