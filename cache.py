"""
Diskcache TTL wrapper for docs-context-server.
"""
import diskcache
from pathlib import Path

# Initialize cache at ~/.cache/docs-context-server
CACHE_DIR = Path.home() / ".cache" / "docs-context-server"
cache = diskcache.Cache(str(CACHE_DIR))

def get_cached(key: str):
    """Retrieve a value from the cache by key."""
    return cache.get(key)

def set_cached(key: str, value: str, ttl_hours: int):
    """
    Store a value in the cache with a TTL in hours.
    Internally converts ttl_hours to seconds for diskcache's expire argument.
    """
    ttl_seconds = ttl_hours * 3600
    cache.set(key, value, expire=ttl_seconds)

def invalidate(key: str):
    """Remove a value from the cache by key."""
    cache.delete(key)

def is_indexed(library: str) -> bool:
    """Helper to check if a library's chunks are already in the vector store."""
    try:
        from vector_store import get_or_create_collection
        collection = get_or_create_collection(library)
        return collection.count() > 0
    except Exception:
        return False
