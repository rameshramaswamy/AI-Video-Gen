import logging
from typing import Optional, List
from app.core.config import settings

logger = logging.getLogger(__name__)

class ConsistencyManager:
    """
    Manages 'Ingredients' - Reference images that anchor the style and characters
    of the generated video.
    """
    def __init__(self):
        # In production, this connects to Vertex AI Vector Search
        # For Phase 3 Skeleton, we use a structured mapping
        self.reference_store = {
            "character_operator_male": "gs://aura-assets/refs/chars/male_op_01.png",
            "character_manager_female": "gs://aura-assets/refs/chars/fem_mgr_01.png",
            "env_mine_site": "gs://aura-assets/refs/env/pilbara_mine.png",
            "style_cinematic": "gs://aura-assets/refs/styles/arri_alexa_lut.png"
        }

    def get_reference_image(self, tag: str) -> Optional[str]:
        """
        Retrieves the GCS URI for a specific consistency tag.
        """
        ref = self.reference_store.get(tag)
        if ref:
            logger.info(f"🎨 Found consistency ingredient for [{tag}]: {ref}")
        else:
            logger.warning(f"⚠️ No consistency ingredient found for [{tag}]")
        return ref

    def register_new_ingredient(self, tag: str, gcs_uri: str):
        """
        Saves a generated frame as a new consistency anchor.
        Used when we generate a character for the first time and want to lock them.
        """
        self.reference_store[tag] = gcs_uri
        logger.info(f"🔒 Registered new ingredient [{tag}] -> {gcs_uri}")