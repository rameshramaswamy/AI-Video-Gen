import logging
import google.cloud.logging
from app.core.config import settings

def setup_logging():
    if not settings.MOCK_MODE:
        # Connects standard python logging to Google Cloud Logging
        client = google.cloud.logging.Client()
        client.setup_logging()
    else:
        # Local Development: Standard generic logging
        logging.basicConfig(
            level=logging.INFO,
            format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
        )