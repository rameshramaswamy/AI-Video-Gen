import vertexai
from vertexai.generative_models import GenerativeModel
from app.core.config import settings

class GeminiService:
    def __init__(self):
        vertexai.init(project=settings.PROJECT_ID, location=settings.REGION)
        self.model = GenerativeModel("gemini-1.5-pro-preview-0409")

    def enhance_prompt(self, raw_instruction: str) -> str:
        """
        Takes a basic instruction and turns it into a cinematic prompt.
        """
        if settings.MOCK_MODE:
            return f"Cinematic shot of {raw_instruction}, 8k, photorealistic"

        prompt_template = f"""
        Act as a professional cinematographer. Convert the following instructional brief 
        into a detailed visual prompt for a video generation AI (Veo).
        Include lighting, camera angle, and film stock details.
        
        Brief: "{raw_instruction}"
        
        Output only the prompt string.
        """
        
        response = self.model.generate_content(prompt_template)
        return response.text.strip()