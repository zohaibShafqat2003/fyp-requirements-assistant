"""
Base storage adapter interface for artifact persistence.

All storage backends (Supabase, Railway, filesystem) implement this interface.
"""
from dataclasses import dataclass


@dataclass
class StoredObject:
    """Metadata returned after storing an artifact."""
    key: str
    content_type: str
    bytes: int
    sha256: str


class StorageAdapter:
    """Abstract interface for object storage."""
    
    def put_bytes(self, *, key: str, data: bytes, content_type: str) -> StoredObject:
        """
        Store bytes at the given key.
        
        Args:
            key: Storage path (e.g., "{run_id}/bundle.zip")
            data: Raw bytes to store
            content_type: MIME type (e.g., "application/zip")
            
        Returns:
            StoredObject with key, content_type, size, and sha256
        """
        raise NotImplementedError
    
    def signed_url(self, *, key: str, expires_in: int) -> str:
        """
        Get signed URL for private artifact access.
        
        Args:
            key: Storage path
            expires_in: URL expiry in seconds
            
        Returns:
            Signed URL with temporary access token
        """
        raise NotImplementedError
