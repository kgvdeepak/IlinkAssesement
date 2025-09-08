import threading
import time
from contextlib import contextmanager

class DatabaseSyncManager:
    """Manages Azure sync operations with proper locking to prevent race conditions"""
    
    def __init__(self):
        self._sync_lock = threading.Lock()
        self._last_sync_time = 0
        self._sync_delay = 2.0  # Minimum delay between syncs
    
    @contextmanager
    def synchronized_operation(self):
        """Context manager for synchronized database operations"""
        with self._sync_lock:
            try:
                yield
            finally:
                # Brief delay to prevent rapid successive syncs
                time.sleep(0.1)
    
    def should_sync_to_azure(self):
        """Check if enough time has passed since last sync"""
        current_time = time.time()
        if current_time - self._last_sync_time >= self._sync_delay:
            self._last_sync_time = current_time
            return True
        return False
    
    def force_sync_to_azure(self):
        """Force sync regardless of timing"""
        self._last_sync_time = time.time()
        return True

# Global sync manager instance
_sync_manager = DatabaseSyncManager()
