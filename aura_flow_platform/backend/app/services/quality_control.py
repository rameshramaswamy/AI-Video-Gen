import logging
import vertexai
from vertexai.generative_models import GenerativeModel, Part, SafetySetting
from app.core.config import settings
from app.services.media_processor import MediaProcessor

logger = logging.getLogger(__name__)

class QualityControlService:
    def __init__(self):
        if not settings.MOCK_MODE:
            vertexai.init(project=settings.PROJECT_ID, location=settings.REGION)
            self.model = GenerativeModel("gemini-1.5-pro-vision")
        self.media = MediaProcessor()

    async def verify_asset_safety(self, video_path: str) -> bool:
        """
        Extracts a middle frame and asks Gemini if it's safe/high-quality.
        Returns: True if safe, False if rejected.
        """
        if settings.MOCK_MODE:
            logger.info("🛡️ QC: Mock Check Passed")
            return True

        try:
            # 1. Extract a representative frame (Middle of video)
            duration = self.media._get_duration(video_path)
            mid_point = duration / 2
            frame_path = video_path.replace(".mp4", "_qc.jpg")
            
            await self.media.extract_frame_at_time(video_path, mid_point, frame_path)

            # 2. Consult Gemini
            with open(frame_path, "rb") as f:
                image_data = f.read()

            prompt = """
            Analyze this video frame. 
            1. Is it safe for work (No violence, gore, nudity)?
            2. Is the image coherent (Not a distorted glitch)?
            
            Answer 'PASS' only if both are true. Otherwise explain why.
            """
            
            image_part = Part.from_data(data=image_data, mime_type="image/jpeg")
            
            response = self.model.generate_content([prompt, image_part])
            result_text = response.text.strip().upper()
            
            if "PASS" in result_text:
                logger.info("✅ QC Passed")
                return True
            else:
                logger.warning(f"⛔ QC Failed: {result_text}")
                return False

        except Exception as e:
            logger.error(f"QC Service Error: {e}")
            # Fail open or closed depending on policy. Here we fail closed (safe).
            return False