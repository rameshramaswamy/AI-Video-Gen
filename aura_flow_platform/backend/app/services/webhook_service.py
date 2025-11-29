import logging
import httpx
from tenacity import retry, stop_after_attempt, wait_exponential
from app.schemas.brief import VideoProject # Assuming schema availability

logger = logging.getLogger(__name__)

class WebhookService:
    """
    Delivers async notifications to external client systems.
    """

    @retry(stop=stop_after_attempt(3), wait=wait_exponential(multiplier=1, min=2, max=10))
    async def send_completion_webhook(self, webhook_url: str, payload: dict):
        """
        Sends the final video URL to the client's webhook endpoint.
        Retries up to 3 times with exponential backoff.
        """
        if not webhook_url:
            return

        logger.info(f"🪝 Sending Webhook to {webhook_url}")
        
        async with httpx.AsyncClient(timeout=10.0) as client:
            response = await client.post(webhook_url, json=payload)
            response.raise_for_status()
            
        logger.info(f"✅ Webhook delivered: {response.status_code}")

webhook_dispatcher = WebhookService()