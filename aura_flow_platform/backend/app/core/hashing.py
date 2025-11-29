import hashlib
import json

def generate_content_hash(content: str, metadata: dict = None) -> str:
    """
    Creates a deterministic SHA256 hash of the content + metadata.
    Used to check if we have already generated this exact asset.
    """
    if metadata is None:
        metadata = {}
        
    # Sort keys to ensure consistent JSON stringification
    meta_str = json.dumps(metadata, sort_keys=True)
    raw_payload = f"{content}|{meta_str}".encode("utf-8")
    
    return hashlib.sha256(raw_payload).hexdigest()