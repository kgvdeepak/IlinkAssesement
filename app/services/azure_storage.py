"""
Azure Storage utility functions for handling exam portal files in blob storage
Handles: exam_portal_dev.db, sample_questions_template.xlsx, and other data files
"""
import os
import tempfile
import shutil
import io
from azure.storage.blob import BlobServiceClient, BlobClient
from azure.core.exceptions import ResourceNotFoundError
import pandas as pd
import sqlite3
import openpyxl
from typing import Optional, BinaryIO
from dotenv import load_dotenv

load_dotenv()

class AzureStorageManager:
    def __init__(self):
        # Use the connection string from config or environment
        self.connection_string = os.getenv('AZURE_STORAGE_CONNECTION_STRING', 
            'DefaultEndpointsProtocol=https;AccountName=ilinkassessment;AccountKey=1migKMKwoKgpGgpUg9+f1N1r2S98clmd2wl0enHVVnoV3ELC2GuQ1XrGh6DxLZAF/o2BA48JaS6g+AStsdaFqw==;EndpointSuffix=core.windows.net')
        self.container_name = os.getenv('AZURE_CONTAINER_NAME', 'ilinkcopilot')
        
        if not self.connection_string:
            raise ValueError("AZURE_STORAGE_CONNECTION_STRING environment variable is required")
        
        self.blob_service_client = BlobServiceClient.from_connection_string(self.connection_string)
        self._ensure_container_exists()
    
    def _ensure_container_exists(self):
        """Create container if it doesn't exist"""
        try:
            container_client = self.blob_service_client.get_container_client(self.container_name)
            container_client.get_container_properties()
        except ResourceNotFoundError:
            container_client = self.blob_service_client.create_container(self.container_name)
            print(f"✅ Created Azure Storage container: {self.container_name}")
    
    def sync_file_to_azure(self, local_file_path: str, blob_name: str) -> bool:
        """Upload a local file to Azure Blob Storage"""
        try:
            if not os.path.exists(local_file_path):
                print(f"❌ Local file {local_file_path} does not exist")
                return False
                
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name, 
                blob=blob_name
            )
            
            with open(local_file_path, 'rb') as data:
                blob_client.upload_blob(data, overwrite=True)
            
            print(f"✅ Synced {local_file_path} to Azure as {blob_name}")
            return True
            
        except Exception as e:
            print(f"❌ Error syncing {local_file_path} to Azure: {e}")
            return False
    
    def sync_file_from_azure(self, blob_name: str, local_file_path: str) -> bool:
        """Download a file from Azure Blob Storage to local path"""
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name, 
                blob=blob_name
            )
            
            # Ensure local directory exists
            os.makedirs(os.path.dirname(local_file_path), exist_ok=True)
            
            with open(local_file_path, 'wb') as download_file:
                download_file.write(blob_client.download_blob().readall())
            
            print(f"✅ Synced {blob_name} from Azure to {local_file_path}")
            return True
            
        except ResourceNotFoundError:
            print(f"❌ File {blob_name} not found in Azure Storage")
            return False
        except Exception as e:
            print(f"❌ Error syncing {blob_name} from Azure: {e}")
            return False
    
    def file_exists_in_azure(self, blob_name: str) -> bool:
        """Check if a file exists in Azure Storage"""
        try:
            blob_client = self.blob_service_client.get_blob_client(
                container=self.container_name, 
                blob=blob_name
            )
            blob_client.get_blob_properties()
            return True
        except ResourceNotFoundError:
            return False
        except Exception as e:
            print(f"❌ Error checking if {blob_name} exists in Azure: {e}")
            return False
        
    def list_blobs(self) -> list:
        """List all blobs in the container"""
        try:
            container_client = self.blob_service_client.get_container_client(self.container_name)
            return [blob.name for blob in container_client.list_blobs()]
        except Exception as e:
            print(f"❌ Error listing blobs: {e}")
            return []

# Global storage manager instance
storage_manager = None

def get_storage_manager():
    """Get or create storage manager instance"""
    global storage_manager
    if storage_manager is None:
        try:
            storage_manager = AzureStorageManager()
        except Exception as e:
            print(f"❌ Failed to initialize Azure Storage: {e}")
            storage_manager = None
    return storage_manager

def ensure_file_available(local_path: str, azure_blob_name: str) -> bool:
    """Download file from Azure Storage to temporary location"""
    # Always download from Azure (no local persistent storage)
    manager = get_storage_manager()
    if manager and manager.file_exists_in_azure(azure_blob_name):
        # Ensure temp directory exists
        os.makedirs(os.path.dirname(local_path), exist_ok=True)
        return manager.sync_file_from_azure(azure_blob_name, local_path)
    
    return False

def sync_main_database_to_azure(local_db_path: str = None):
    """Sync main exam portal database to Azure Storage"""
    manager = get_storage_manager()
    if not manager:
        return False
        
    if local_db_path is None:
        # Use default instance path
        local_db_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'instance', 'exam_portal_dev.db')
    
    return manager.sync_file_to_azure(local_db_path, 'exam_portal_dev.db')

def sync_template_to_azure(local_template_path: str = None):
    """Sync sample questions template to Azure Storage"""
    manager = get_storage_manager()
    if not manager:
        return False
        
    if local_template_path is None:
        # Use default upload path
        local_template_path = os.path.join(os.path.dirname(os.path.dirname(__file__)), 'uploads', 'temp', 'sample_questions_template.xlsx')
    
    return manager.sync_file_to_azure(local_template_path, 'sample_questions_template.xlsx')

def get_main_database_path() -> str:
    """Get path for the main database, downloading from Azure if needed"""
    temp_dir = tempfile.gettempdir()
    temp_db_path = os.path.join(temp_dir, 'exam_portal', 'exam_portal_dev.db')
    
    # Download from Azure if local doesn't exist
    if not os.path.exists(temp_db_path):
        if not ensure_file_available(temp_db_path, 'exam_portal_dev.db'):
            # Create new database if not exists in Azure
            os.makedirs(os.path.dirname(temp_db_path), exist_ok=True)
            conn = sqlite3.connect(temp_db_path)
            init_main_database_schema(conn)
            conn.close()
            # Upload the new database to Azure
            sync_main_database_to_azure_temp(temp_db_path)
    
    return temp_db_path

def get_template_file_path() -> str:
    """Get path for the template file, downloading from Azure if needed"""
    temp_dir = tempfile.gettempdir()
    temp_template_path = os.path.join(temp_dir, 'exam_portal', 'sample_questions_template.xlsx')
    
    # Always download fresh copy from Azure
    ensure_file_available(temp_template_path, 'sample_questions_template.xlsx')
    
    return temp_template_path

def sync_main_database_to_azure_temp(temp_db_path: str) -> bool:
    """Sync main database from temp location to Azure Storage with retry logic"""
    import time
    max_retries = 3
    
    for attempt in range(max_retries):
        try:
            manager = get_storage_manager()
            if not manager:
                print(f"❌ No storage manager available (attempt {attempt + 1}/{max_retries})")
                if attempt < max_retries - 1:
                    time.sleep(2)
                    continue
                return False
            
            # Verify file exists and has reasonable size
            if not os.path.exists(temp_db_path):
                print(f"❌ Database file not found: {temp_db_path}")
                return False
                
            file_size = os.path.getsize(temp_db_path)
            if file_size == 0:
                print(f"❌ Database file is empty: {temp_db_path}")
                return False
            
            print(f"📤 Syncing database to Azure (attempt {attempt + 1}/{max_retries}, size: {file_size} bytes)")
            success = manager.sync_file_to_azure(temp_db_path, 'exam_portal_dev.db')
            
            if success:
                print(f"✅ Database successfully synced to Azure Storage")
                # Force update last sync time to prevent immediate re-sync
                from app.services.sync_manager import _sync_manager
                _sync_manager._last_sync_time = time.time()
                return True
            else:
                print(f"❌ Sync failed (attempt {attempt + 1}/{max_retries})")
                
        except Exception as e:
            print(f"❌ Error during database sync (attempt {attempt + 1}/{max_retries}): {e}")
            
        # Wait before retry (except on last attempt)
        if attempt < max_retries - 1:
            time.sleep(2)
    
    print(f"❌ Failed to sync database to Azure after {max_retries} attempts")
    return False

def init_main_database_schema(conn):
    """Initialize main database schema with all required tables"""
    cursor = conn.cursor()
    
    # Create users table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS user (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            username VARCHAR(80) UNIQUE NOT NULL,
            email VARCHAR(120) UNIQUE NOT NULL,
            password_hash VARCHAR(255) NOT NULL,
            role VARCHAR(20) DEFAULT 'user',
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            is_active BOOLEAN DEFAULT 1
        )
    ''')
    
    # Create exams table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS exam (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            title VARCHAR(200) NOT NULL,
            description TEXT,
            duration INTEGER NOT NULL,
            total_questions INTEGER NOT NULL,
            passing_score INTEGER DEFAULT 70,
            is_active BOOLEAN DEFAULT 1,
            created_by INTEGER NOT NULL,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (created_by) REFERENCES user (id)
        )
    ''')
    
    # Create questions table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS question (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            exam_id INTEGER NOT NULL,
            question_text TEXT NOT NULL,
            option_a TEXT NOT NULL,
            option_b TEXT NOT NULL,
            option_c TEXT NOT NULL,
            option_d TEXT NOT NULL,
            correct_answer VARCHAR(1) NOT NULL,
            explanation TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (exam_id) REFERENCES exam (id)
        )
    ''')
    
    # Create exam_attempts table
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS exam_attempt (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            user_id INTEGER NOT NULL,
            exam_id INTEGER NOT NULL,
            start_time TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            end_time TIMESTAMP,
            score INTEGER,
            status VARCHAR(20) DEFAULT 'in_progress',
            answers TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
            FOREIGN KEY (user_id) REFERENCES user (id),
            FOREIGN KEY (exam_id) REFERENCES exam (id)
        )
    ''')
    
    # Create exam_results table (for compatibility)
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS exam_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            EmailId TEXT NOT NULL,
            Date TEXT NOT NULL,
            Result TEXT NOT NULL,
            Score TEXT NOT NULL,
            summary TEXT NOT NULL,
            start_time TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    conn.commit()

def sync_database_to_azure():
    """Sync local SQLite database to Azure Storage (legacy function)"""
    manager = get_storage_manager()
    if not manager:
        return False
        
    local_db_path = os.getenv('DATABASE_PATH', './data/exam_results.db')
    return manager.sync_file_to_azure(local_db_path, 'exam_results.db')

def sync_questions_to_azure():
    """Sync questions Excel file to Azure Storage"""
    manager = get_storage_manager()
    if not manager:
        return False
        
    local_questions_path = os.getenv('QUESTIONS_PATH', './data/Ilink-Copilot.xlsx')
    return manager.sync_file_to_azure(local_questions_path, 'Ilink-Copilot.xlsx')

def sync_config_to_azure():
    """Sync config Excel file to Azure Storage"""
    manager = get_storage_manager()
    if not manager:
        return False
        
    local_config_path = os.getenv('CONFIG_PATH', './data/Exam-Config.xlsx')
    return manager.sync_file_to_azure(local_config_path, 'Exam-Config.xlsx')

def migrate_all_files_to_azure():
    """One-time migration of all 3 files to Azure Storage"""
    print("🚀 Starting migration of files to Azure Storage...")
    
    results = []
    
    # Migrate database
    print("📦 Migrating database...")
    results.append(sync_database_to_azure())
    
    # Migrate questions file
    print("📦 Migrating questions file...")
    results.append(sync_questions_to_azure())
    
    # Migrate config file
    print("📦 Migrating config file...")
    results.append(sync_config_to_azure())
    
    success_count = sum(results)
    print(f"✅ Migration completed: {success_count}/3 files successfully migrated")
    
    return all(results)

def read_excel_from_azure(blob_name: str) -> Optional[pd.DataFrame]:
    """Read Excel file directly from Azure Storage without saving locally"""
    try:
        manager = get_storage_manager()
        if not manager or not manager.file_exists_in_azure(blob_name):
            return None
            
        blob_client = manager.blob_service_client.get_blob_client(
            container=manager.container_name, 
            blob=blob_name
        )
        
        # Download to memory
        blob_data = blob_client.download_blob().readall()
        
        # Create a temporary file-like object
        import io
        excel_data = io.BytesIO(blob_data)
        
        # Read Excel from memory
        df = pd.read_excel(excel_data)
        return df
        
    except Exception as e:
        print(f"❌ Error reading Excel from Azure: {e}")
        return None

def read_excel_workbook_from_azure(blob_name: str):
    """Read Excel workbook directly from Azure Storage using openpyxl"""
    try:
        manager = get_storage_manager()
        if not manager or not manager.file_exists_in_azure(blob_name):
            return None
            
        blob_client = manager.blob_service_client.get_blob_client(
            container=manager.container_name, 
            blob=blob_name
        )
        
        # Download to memory
        blob_data = blob_client.download_blob().readall()
        
        # Create a temporary file-like object
        excel_data = io.BytesIO(blob_data)
        
        # Read Excel workbook from memory
        wb = openpyxl.load_workbook(excel_data, data_only=True)
        return wb
        
    except Exception as e:
        print(f"❌ Error reading Excel workbook from Azure: {e}")
        return None

def get_excel_file_from_azure(blob_name: str):
    """Get Excel file object from Azure Storage for pandas operations"""
    try:
        manager = get_storage_manager()
        if not manager or not manager.file_exists_in_azure(blob_name):
            return None
            
        blob_client = manager.blob_service_client.get_blob_client(
            container=manager.container_name, 
            blob=blob_name
        )
        
        # Download to memory
        blob_data = blob_client.download_blob().readall()
        
        # Create a temporary file-like object
        excel_data = io.BytesIO(blob_data)
        
        # Create ExcelFile object
        xl = pd.ExcelFile(excel_data)
        return xl
        
    except Exception as e:
        print(f"❌ Error getting Excel file from Azure: {e}")
        return None

def get_temp_database_path() -> str:
    """Get a temporary path for database operations"""
    temp_dir = tempfile.gettempdir()
    return os.path.join(temp_dir, 'exam_portal', 'exam_results.db')

def get_database_connection():
    """Get SQLite database connection with WAL mode, using cached local copy"""
    temp_db_path = get_temp_database_path()
    
    # Only download from Azure if local database doesn't exist
    if not os.path.exists(temp_db_path):
        if not ensure_file_available(temp_db_path, 'exam_results.db'):
            # Create new database if not exists in Azure
            os.makedirs(os.path.dirname(temp_db_path), exist_ok=True)
            conn = sqlite3.connect(temp_db_path)
            # Enable WAL mode for better concurrency
            conn.execute('PRAGMA journal_mode=WAL;')
            conn.execute('PRAGMA synchronous=NORMAL;')
            conn.execute('PRAGMA cache_size=1000;')
            conn.execute('PRAGMA temp_store=MEMORY;')
            conn.execute('PRAGMA busy_timeout=30000;')  # 30 second timeout
            # Initialize with required tables
            init_database_schema(conn)
            conn.close()
            # Upload the new database to Azure
            sync_temp_database_to_azure(temp_db_path)
    
    # Connect to local database
    conn = sqlite3.connect(temp_db_path)
    # Enable WAL mode for better concurrency
    conn.execute('PRAGMA journal_mode=WAL;')
    conn.execute('PRAGMA synchronous=NORMAL;')
    conn.execute('PRAGMA cache_size=1000;')
    conn.execute('PRAGMA temp_store=MEMORY;')
    conn.execute('PRAGMA busy_timeout=30000;')  # 30 second timeout
    return conn

def init_database_schema(conn):
    """Initialize database schema"""
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS exam_results (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            EmailId TEXT NOT NULL,
            Date TEXT NOT NULL,
            Result TEXT NOT NULL,
            Score TEXT NOT NULL,
            summary TEXT NOT NULL,
            start_time TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    
    # Add start_time column if it doesn't exist (for existing databases)
    try:
        cursor.execute('ALTER TABLE exam_results ADD COLUMN start_time TEXT')
    except sqlite3.OperationalError:
        pass  # Column already exists
        
    conn.commit()

def sync_temp_database_to_azure(temp_db_path: str = None) -> bool:
    """Sync temporary database to Azure Storage with WAL checkpoint"""
    if temp_db_path is None:
        temp_db_path = get_temp_database_path()
    
    try:
        # Force WAL checkpoint before syncing to ensure all data is written
        conn = sqlite3.connect(temp_db_path)
        conn.execute('PRAGMA wal_checkpoint(FULL);')
        conn.close()
        
        manager = get_storage_manager()
        if not manager:
            return False
            
        return manager.sync_file_to_azure(temp_db_path, 'exam_results.db')
        
    except Exception as e:
        print(f"❌ Error during database sync to Azure: {e}")
        return False

def ensure_latest_database_from_azure(force_download=False) -> bool:
    """
    Ensure we have the latest database from Azure Storage on startup.
    This is crucial for cold starts to get the most recent data.
    
    Args:
        force_download: If True, always download even if local file exists
    
    Returns:
        bool: True if database is available and up-to-date
    """
    try:
        main_db_path = get_main_database_path()
        temp_db_path = get_temp_database_path()
        
        print("🔄 Checking for latest database from Azure Storage...")
        
        manager = get_storage_manager()
        if not manager:
            print("❌ Cannot connect to Azure Storage")
            return False
        
        # Check if we should download the main database
        should_download_main = force_download or not os.path.exists(main_db_path)
        
        if should_download_main:
            print("📥 Downloading latest main database from Azure...")
            if manager.file_exists_in_azure('exam_portal_dev.db'):
                # Ensure directory exists
                os.makedirs(os.path.dirname(main_db_path), exist_ok=True)
                if manager.sync_file_from_azure('exam_portal_dev.db', main_db_path):
                    print("✅ Successfully downloaded main database from Azure")
                else:
                    print("⚠️ Failed to download main database, will create new one")
                    # Create new database if download failed
                    conn = sqlite3.connect(main_db_path)
                    init_main_database_schema(conn)
                    conn.close()
            else:
                print("📝 Main database not found in Azure, creating new one")
                os.makedirs(os.path.dirname(main_db_path), exist_ok=True)
                conn = sqlite3.connect(main_db_path)
                init_main_database_schema(conn)
                conn.close()
                # Upload the new database to Azure
                sync_main_database_to_azure_temp(main_db_path)
        
        # Check if we should download the temp/results database
        should_download_temp = force_download or not os.path.exists(temp_db_path)
        
        if should_download_temp:
            print("📥 Downloading latest results database from Azure...")
            if manager.file_exists_in_azure('exam_results.db'):
                # Ensure directory exists
                os.makedirs(os.path.dirname(temp_db_path), exist_ok=True)
                if manager.sync_file_from_azure('exam_results.db', temp_db_path):
                    print("✅ Successfully downloaded results database from Azure")
                else:
                    print("⚠️ Failed to download results database, will create new one")
                    # Create new database if download failed
                    conn = sqlite3.connect(temp_db_path)
                    init_database_schema(conn)
                    conn.close()
            else:
                print("📝 Results database not found in Azure, creating new one")
                os.makedirs(os.path.dirname(temp_db_path), exist_ok=True)
                conn = sqlite3.connect(temp_db_path)
                init_database_schema(conn)
                conn.close()
        
        # Log database status after sync
        print("📊 Database status after Azure sync:")
        if os.path.exists(main_db_path):
            main_size = os.path.getsize(main_db_path)
            print(f"  Main DB: {main_size} bytes")
        if os.path.exists(temp_db_path):
            temp_size = os.path.getsize(temp_db_path)
            print(f"  Results DB: {temp_size} bytes")
        
        return True
        
    except Exception as e:
        print(f"❌ Error ensuring latest database from Azure: {e}")
        return False
