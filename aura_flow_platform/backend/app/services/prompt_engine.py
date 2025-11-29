from jinja2 import Template
from app.schemas.brief import Shot

# Centralized Template Registry
VEO_PROMPT_TEMPLATE = """
{{ visual_description }}, 
{{ shot_type }}, {{ camera_movement }}, 
{{ lighting }},
{% if style == 'Cinematic Realism' %}
    shot on Arri Alexa, 35mm lens, f/1.8, 4k, hyper-realistic, color graded, cinematic depth of field
{% elif style == 'Corporate Clean' %}
    bright studio lighting, high key, professional, clean background, 8k, sharp focus
{% elif style == 'Mining' %}
    dusty atmosphere, heat haze, high contrast, documentary style, raw footage
{% endif %}
.
"""

class PromptEngineService:
    def __init__(self):
        self.template = Template(VEO_PROMPT_TEMPLATE)
        self.negative_prompt = (
            "distorted face, extra fingers, text, watermark, "
            "blur, cartoon, illustration, low quality, grainy, "
            "morphing, flickering, disjointed limbs"
        )

    def construct_veo_prompt(self, shot: Shot, style_preset: str) -> str:
        """
        Renders the prompt using Jinja2 logic.
        """
        # Render the template with the object data
        rendered = self.template.render(
            visual_description=shot.visual_description,
            shot_type=shot.shot_type,
            camera_movement=shot.camera_movement,
            lighting=shot.lighting,
            style=style_preset
        )
        
        # Clean up whitespace
        clean_prompt = " ".join(rendered.split())
        return clean_prompt

    def get_negative_prompt(self) -> str:
        return self.negative_prompt