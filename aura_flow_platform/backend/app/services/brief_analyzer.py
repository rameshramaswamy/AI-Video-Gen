import json
import logging
import vertexai
from vertexai.generative_models import GenerativeModel, GenerationConfig, SafetySetting
from tenacity import retry, stop_after_attempt, wait_exponential, retry_if_exception_type
from app.core.config import settings
from app.schemas.brief import VideoProject
from app.services.security_service import SecurityService

logger = logging.getLogger(__name__)

class BriefAnalyzerService:
    def __init__(self):
        self.project_id = settings.PROJECT_ID
        self.location = settings.REGION
        self.security = SecurityService()
        if not settings.MOCK_MODE:
            vertexai.init(project=self.project_id, location=self.location)
            self.model = GenerativeModel("gemini-1.5-pro-preview-0409")
            
            # Enterprise Safety: Block harmful content
            self.safety_settings = [
                SafetySetting(
                    category=SafetySetting.HarmCategory.HARM_CATEGORY_DANGEROUS_CONTENT,
                    threshold=SafetySetting.HarmBlockThreshold.BLOCK_MEDIUM_AND_ABOVE
                )
            ]

    @retry(
        stop=stop_after_attempt(3),
        wait=wait_exponential(multiplier=1, min=2, max=10),
        retry=retry_if_exception_type((json.JSONDecodeError, RuntimeError))
    )
    def analyze_text(self, raw_text: str) -> VideoProject:
        """
        Parses text with automatic retries if JSON is malformed.
        """
        if settings.MOCK_MODE:
            return self._mock_response()

        logger.info("🧠 Sending brief to Gemini for analysis...")
        # 1. Sanitize First
        safe_text = self.security.sanitize_input(raw_text)
        
        prompt = f"""
        You are a professional cinematographer. Convert this text into a JSON Shot List.
        Adhere strictly to this schema:
        {{
            "title": "string",
            "style_preset": "Cinematic Realism",
            "shots": [
                {{
                    "id": int,
                    "visual_description": "detailed visual prompt for video AI",
                    "audio_script": "exact spoken words",
                    "lighting": "lighting description",
                    "camera_movement": "camera movement",
                    "shot_type": "Wide|Medium|Close-up"
                }}
            ]
        }}
        
        Input Text: "{safe_text}"
        Output JSON only.
        """

        response = self.model.generate_content(
            prompt,
            generation_config=GenerationConfig(
                temperature=0.1, # Low temp = predictable JSON
                response_mime_type="application/json"
            ),
            safety_settings=self.safety_settings
        )

        try:
            # 1. Validation Logic
            data = json.loads(response.text)
            project = VideoProject(**data) # Pydantic Validation
            return project
        except (json.JSONDecodeError, Exception) as e:
            logger.warning(f"⚠️ JSON Parse Failed: {e}. Retrying...")
            raise e # Trigger Tenacity Retry

    def _mock_response(self) -> VideoProject:
        """Returns dummy data for testing without API costs"""
        json_str = """
        {
            "title": "Safety Demo",
            "shots": [
                {
                    "id": 1,
                    "visual_description": "A mining engineer puts on a hard hat.",
                    "audio_script": "Always ensure your PPE is fitted correctly.",
                    "lighting": "Harsh sunlight",
                    "camera_movement": "Slow zoom in",
                    "shot_type": "Close Up"
                }
            ]
        }
        """
        return VideoProject(**json.loads(json_str))