from pydantic import BaseModel, Field
from typing import List, Optional

class AudioConfig(BaseModel):
    voice_id: str = "en-AU-Neural2-B" # Default Australian Male
    speaking_rate: float = 1.0
    pitch: float = 0.0

class Shot(BaseModel):
    """Represents a single video segment (scene)"""
    id: int = Field(..., description="Sequence number of the shot")
    visual_description: str = Field(..., description="What we see")
    audio_script: str = Field(..., description="What is spoken")
    
    # Generated Fields (populated later)
    technical_prompt: Optional[str] = None
    audio_duration_sec: Optional[float] = None
    audio_gcs_uri: Optional[str] = None
    
    # Aesthetic Controls
    lighting: str = "Natural morning light"
    camera_movement: str = "Static tripod"
    shot_type: str = "Medium Shot"

class VideoProject(BaseModel):
    """The master container for a generated video"""
    title: str
    shots: List[Shot]
    style_preset: str = "Cinematic Realism"