# iLink Internal Exam & Certification Assessment - Application Flow & Working

## 🚀 **Application Flow & Working**

### **1. Initial Startup (`run.py`)**
```
📝 Entry Point: run.py
├── Loads environment variables from .env file
├── Creates Flask app using create_app() factory
└── Runs on host 0.0.0.0:5000 (development) or production port
```

### **2. Application Factory (`app/__init__.py`)**
```
🏭 App Creation Process:
├── 📊 Initialize Flask extensions (SQLAlchemy, Login Manager, CSRF)
├── ⚙️ Load configuration (development/production)
├── 🗄️ Azure Storage Database Setup
│   ├── Fetches latest database from Azure Storage (cold start)
│   ├── Ensures local database sync
│   └── Sets SQLite database path
├── 🔗 Register blueprints (main, auth, exam, admin)
├── 🛡️ Configure security middleware
└── 📄 Register template filters and processors
```

### **3. Database Initialization & Checks**
```
🗄️ Database Flow:
├── 🌩️ Azure Storage Integration
│   ├── Downloads latest exam_portal_dev.db from Azure
│   ├── Syncs to local instance folder
│   └── Backs up to Azure after changes
├── 📋 Creates tables if they don't exist
│   ├── Users (students/admins)
│   ├── Exams, Questions, ExamAttempts
│   └── UserSessions (for tracking)
└── ✅ Database ready for use
```

### **4. Security & Session Middleware**
```
🛡️ Security Checks (Before Each Request):
├── Session validation middleware
├── User authentication verification
├── CSRF protection
├── Session hijacking prevention
└── Azure AD integration checks
```

### **5. Homepage Route Flow (`/`)**
```
🏠 Homepage Logic (routes/main.py):
├── 🔍 Check authentication status
├── 📝 Handle logout success messages
├── 🔄 Route based on user role:
│   ├── Admin → /admin/admin_choice
│   ├── Student → /exam/dashboard  
│   └── Unauthenticated → index.html template
└── 🎨 Render homepage with login options
```

### **6. Homepage Template (`templates/index.html`)**
```
🎨 Homepage Display:
├── 📋 iLink branding and description
├── 🔐 Authentication options:
│   ├── iLink Login (Azure AD)
│   └── Regular Login (username/password)
├── 📊 User dashboard links (if logged in)
└── 📱 Responsive design with Bootstrap
```

### **7. Key Components & Checks**

#### **🔍 Health Checks Performed:**
- ✅ Azure Storage connectivity
- ✅ Database table creation
- ✅ Session integrity validation
- ✅ User authentication state
- ✅ CSRF token validation
- ✅ Azure AD configuration

#### **🗄️ Database Models:**
- **Users**: Student/admin accounts with Azure AD integration
- **Exams**: Timed assessments with question pools
- **Questions**: Multiple choice with marks allocation
- **ExamAttempts**: Student results and attempt history
- **UserSessions**: Login tracking for security

#### **🌐 Route Structure:**
```
/                    → Homepage (main.py)
/auth/*             → Azure AD authentication
/auth/regular/*     → Username/password login
/exam/*             → Student dashboard & exams
/admin/*            → Admin management panel
```

### **8. Production Features**
- 🌩️ **Azure Storage**: Centralized database sync
- 🔒 **Security**: Session validation, CSRF protection
- 📱 **Responsive**: Mobile-friendly interface
- ⏱️ **Timed Exams**: Automatic submission
- 📊 **Analytics**: User tracking and reporting

## 📋 **Detailed Application Components**

### **Configuration Management (`app/config.py`)**
- **Base Configuration**: Secret keys, session settings, security headers
- **Azure Storage**: Connection strings, container configuration
- **Azure AD**: Client ID, tenant configuration, redirect URIs
- **Development/Production**: Environment-specific overrides

### **Authentication System**
- **Azure AD Integration**: Enterprise SSO with Microsoft accounts
- **Regular Authentication**: Username/password for non-Azure users
- **Session Management**: Secure session handling with validation
- **Role-based Access**: Admin vs Student privilege separation

### **Database Architecture**
- **SQLite**: Local database with Azure Storage synchronization
- **Models**: User, Exam, Question, ExamAttempt, UserSession
- **Migrations**: Flask-Migrate for schema evolution
- **Backup Strategy**: Automatic sync to Azure Storage

### **Security Features**
- **CSRF Protection**: Token-based form validation
- **Session Security**: Hijacking prevention, integrity checks
- **Secure Headers**: HTTPS enforcement, XSS protection
- **Input Validation**: Form validation and sanitization

### **Exam System**
- **Question Management**: Upload via Excel, categorization
- **Exam Configuration**: Duration, marks, question selection
- **Attempt Tracking**: Multiple attempts, time tracking
- **Results Processing**: Automatic scoring, detailed analytics

## 🔄 **Request Lifecycle**

### **1. Application Bootstrap**
```python
# run.py
load_dotenv()  # Load environment variables
app = create_app()  # Create Flask application
app.run()  # Start development server
```

### **2. Request Processing**
```python
# Before each request
session_validation_middleware()  # Validate session integrity
csrf.protect()  # CSRF token validation
login_manager.user_loader()  # Load authenticated user
```

### **3. Route Handling**
```python
# Route determination
if authenticated and admin:
    redirect('admin.admin_choice')
elif authenticated and student:
    redirect('exam.dashboard')
else:
    render_template('index.html')
```

### **4. Response Generation**
```python
# Template rendering
render_template('index.html', current_user=current_user)
# Security headers applied
# Session data updated
```

## 🛠️ **Development Workflow**

### **Local Development (Download-Only Mode)**
1. Set development environment: `FLASK_CONFIG=development`
2. Load environment variables from `.env` or `.env.development`
3. **Download-only sync**: Latest database downloaded from Azure Storage
4. Initialize local SQLite database (if not exists)
5. Start Flask development server
6. Access via http://localhost:5000

**Key Features in Development Mode:**
- ✅ **Download from Azure**: Get latest production data on startup
- ❌ **No Upload to Azure**: Local changes stay local (safe testing)
- 🔄 **Fresh Data**: Use `python manage_db.py download-azure` to refresh
- 🛡️ **Safe Testing**: Work with real data without affecting production

### **Production Deployment (Full Sync Mode)**
1. Set production environment: `FLASK_CONFIG=production`
2. Azure Container Apps deployment
3. Environment variables from Azure configuration
4. **Bi-directional sync**: Full database synchronization with Azure Storage
5. HTTPS enforcement
6. Production security settings

**Key Features in Production Mode:**
- ✅ **Download from Azure**: Get latest data on startup
- ✅ **Upload to Azure**: Local changes automatically synced back
- 🔄 **Bi-directional**: Full synchronization with Azure Storage
- 🏭 **Production Ready**: Enterprise-grade deployment

## 📊 **Monitoring & Logging**

### **Application Logs**
- User authentication events
- Session validation results
- Database synchronization status
- Error tracking and debugging

### **Security Monitoring**
- Failed login attempts
- Session hijacking detection
- CSRF token validation failures
- Suspicious activity patterns

The application is designed as a **production-ready exam portal** with enterprise-grade security, Azure integration, and comprehensive user management for iLink's internal assessments.

## 🚀 **Getting Started**

### **Quick Setup for Development**

1. **Clone Repository**
2. **Install Dependencies**: `pip install -r requirements.txt`
3. **Configure Environment**: 
   ```bash
   # Copy development template
   cp .env.development .env
   # Edit .env with your Azure credentials
   ```
4. **Set Development Mode**:
   ```bash
   export FLASK_CONFIG=development  # Linux/Mac
   set FLASK_CONFIG=development     # Windows
   ```
5. **Check Your Mode**: `python check_dev_mode.py`
6. **Download Latest Data**: `python manage_db.py download-azure`
7. **Initialize Database**: `python manage_db.py init` (if needed)
8. **Start Application**: `python run.py`
9. **Access Portal**: Navigate to http://localhost:5000

### **Development Commands Reference**
```bash
# Check current environment mode
python check_dev_mode.py

# Download fresh data from Azure (development)
python manage_db.py download-azure

# Manual sync to Azure (production only)
python manage_db.py sync-azure

# Database management
python manage_db.py init      # Initialize database
python manage_db.py seed      # Add sample data
python manage_db.py deploy-setup  # Full deployment setup
```

For production deployment, refer to the Azure deployment scripts in the `scripts/` directory.
