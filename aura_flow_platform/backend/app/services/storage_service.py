import os
import datetime
import logging
from google.cloud import storage
from app.core.config import settings

logger = logging.getLogger(__name__)

class StorageService:
    def __init__(self):
        # In Mock Mode, we don't need real GCS creds
        if not settings.MOCK_MODE:
            self.client = storage.Client()
            self.bucket_name = settings.ASSET_BUCKET
        else:
            self.client = None
            self.bucket_name = "mock-bucket"

    def upload_and_sign(self, local_path: str, destination_blob_name: str) -> str:
        """
        Uploads a file to GCS and returns a temporary accessible URL.
        """
        if settings.MOCK_MODE:
            return f"http://localhost:8000/static/mock/{destination_blob_name}"

        try:
            bucket = self.client.bucket(self.bucket_name)
            blob = bucket.blob(destination_blob_name)
            
            # 1. Upload
            blob.upload_from_filename(local_path)
            logger.info(f"☁️ Uploaded {local_path} to gs://{self.bucket_name}/{destination_blob_name}")
            
            # 2. Generate Signed URL (Valid for 1 hour)
            url = blob.generate_signed_url(
                version="v4",
                expiration=datetime.timedelta(hours=1),
                method="GET"
            )
            return url
            
        except Exception as e:
            logger.error(f"Storage Error: {e}")
            raise RuntimeError("Failed to upload asset")