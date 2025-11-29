import abc
import time
import pybreaker
import logging
from typing import Optional
import vertexai
from vertexai.preview.vision import VideoGenerationModel
from app.core.config import settings

logger = logging.getLogger(__name__)

# Configure Breaker: Trip after 5 failures, wait 60 seconds before trying again
api_breaker = pybreaker.CircuitBreaker(
    fail_max=5, 
    reset_timeout=60,
    listeners=[pybreaker.CircuitBreakerListener()] # Can add custom listeners for metrics
)

class IVeoService(abc.ABC):
    """Abstract Interface for Video Generation"""
    @abc.abstractmethod
    def generate_video(self, prompt: str, output_gcs_uri: str) -> str:
        pass

class MockVeoService(IVeoService):
    """Local Dev / Test Implementation"""
    def generate_video(self, prompt: str, output_gcs_uri: str) -> str:
        logger.info(f"🧪 MOCK GEN: {prompt}")
        time.sleep(2) # Simulate latency
        return f"{output_gcs_uri}/mock_video.mp4"

class VeoService(IVeoService):
    """Production Implementation"""
    def __init__(self):
        vertexai.init(project=settings.PROJECT_ID, location=settings.REGION)
        try:
            self.model = VideoGenerationModel.from_pretrained("veo-001-preview")
        except Exception as e:
            logger.error(f"Veo Init Failed: {e}")
            self.model = None

    @api_breaker
    def generate_video(self, prompt: str, output_gcs_uri: str) -> str:
        """
        Decorated with Circuit Breaker. 
        Raises pybreaker.CircuitBreakerError if the API is considered 'Open' (Down).
        """
        try:
            if not self.model:
                raise RuntimeError("Veo Model not initialized")
            
            logger.info(f"🎥 REAL GEN: {prompt}")
            response = self.model.generate_video(
                prompt=prompt,
                aspect_ratio="16:9",
                add_audio=False,
                seconds=8
            )
            # Logic to save bytes to GCS would go here
            # return saved_gcs_uri
            return f"{output_gcs_uri}/generated.mp4"
        except pybreaker.CircuitBreakerError:
            logger.critical("🔥 Circuit Open: Veo API is down. Rejecting request fast.")
            raise RuntimeError("Video Generation Service is temporarily unavailable. Please try again in 1 minute.")
        except Exception as e:
            # Re-raise so the breaker counts this as a failure
            raise e



def get_veo_service() -> IVeoService:
    """Factory Pattern"""
    if settings.MOCK_MODE:
        return MockVeoService()
    return VeoService()