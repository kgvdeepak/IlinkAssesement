"""
Main routes for the application
"""
from flask import Blueprint, render_template, redirect, url_for, session, request, flash
from flask_login import current_user

main_bp = Blueprint('main', __name__)


@main_bp.route('/')
def index():
    """Home page with enhanced Azure AD logout handling"""
    from flask import current_app
    
    # Handle logout success message from URL parameter
    logout_success = request.args.get('logout')
    if logout_success == 'success' and not current_user.is_authenticated:
        flash('You have been logged out successfully.', 'info')
        # Redirect to clean URL without logout parameter
        return redirect(url_for('main.index'))
    
    # Handle case where user is redirected from Azure AD logout directly to homepage
    # Check if user was just logged out (session cleared but they landed on homepage)
    if not current_user.is_authenticated and not session.get('_flashes'):
        # Check if this might be a post-logout redirect from Azure AD
        referer = request.headers.get('Referer', '')
        current_app.logger.info(f"Home page access - Referer: {referer}")
        
        if 'login.microsoftonline.com' in referer and 'logout' in referer:
            current_app.logger.info("Detected Azure AD post-logout redirect")
            flash('You have been logged out successfully.', 'info')
        elif 'logoutsession' in referer:
            current_app.logger.info("Detected Azure AD logout session redirect")  
            flash('You have been logged out successfully.', 'info')
    
    # Clear any persistent logout messages when accessing home page directly
    if not current_user.is_authenticated:
        # If user is not authenticated and there are flash messages, clear old ones
        # This handles cases where logout messages persist after Azure redirect
        if '_flashes' in session:
            flashes = session.get('_flashes', [])
            # Only keep error messages, remove old info messages
            current_flashes = [msg for msg in flashes if msg[0] == 'error' or 
                             (msg[0] == 'info' and 'logged out successfully' in msg[1])]
            if current_flashes:
                session['_flashes'] = current_flashes
            else:
                session.pop('_flashes', None)
    
    if current_user.is_authenticated:
        if current_user.role == 'admin':
            return redirect(url_for('admin.admin_choice'))
        else:
            return redirect(url_for('exam.dashboard'))
    return render_template('index.html')


@main_bp.route('/about')
def about():
    """About page"""
    return render_template('about.html')


@main_bp.route('/contact')
def contact():
    """Contact page"""
    return render_template('contact.html')
