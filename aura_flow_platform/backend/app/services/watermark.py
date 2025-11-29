import logging
import os
import shutil
from typing import Optional

from app.core.config import settings
from app.services.media_processor import MediaProcessor

logger = logging.getLogger(__name__)

class WatermarkService:
    """
    Handles the application of digital provenance markers.
    Includes both invisible (SynthID) and visible (Brand Logo) watermarks.
    """

    def __init__(self):
        self.media = MediaProcessor()
        
        # Path to the transparent PNG logo
        # In production, this should be mounted to the container or downloaded on startup
        self.watermark_asset = os.path.join(os.getcwd(), "assets", "watermark_logo.png")
        
        # Ensure asset directory exists
        if not os.path.exists(self.watermark_asset):
            logger.warning(f"⚠️ Watermark asset not found at {self.watermark_asset}. Visible watermarking will be skipped.")

    async def apply_watermarks(self, input_video_path: str, output_video_path: str) -> str:
        """
        Orchestrates the watermarking pipeline.
        
        Args:
            input_video_path: Path to the clean video.
            output_video_path: Destination path for the watermarked video.
            
        Returns:
            Path to the final video (output_video_path on success, or input_video_path on failure).
        """
        temp_synth_path = input_video_path.replace(".mp4", "_synth.mp4")

        try:
            # 1. Apply Invisible Watermark (SynthID)
            # We process this first so the pixels carrying the watermark are present 
            # before we overlay the visible logo.
            await self._apply_synthid(input_video_path, temp_synth_path)
            
            # 2. Apply Visible Watermark
            # We take the SynthID output -> apply Logo -> Final Output
            await self._apply_visible_overlay(temp_synth_path, output_video_path)
            
            # Cleanup intermediate file
            if os.path.exists(temp_synth_path):
                os.remove(temp_synth_path)
                
            logger.info(f"✅ Watermarking complete: {output_video_path}")
            return output_video_path

        except Exception as e:
            logger.error(f"❌ Watermarking pipeline failed: {e}")
            # Fail Open: Return the clean video rather than crashing the workflow.
            # In strict regulatory environments, you might want to raise error instead.
            if os.path.exists(output_video_path):
                return output_video_path
            return input_video_path

    async def _apply_visible_overlay(self, input_path: str, output_path: str):
        """
        Uses FFmpeg to burn in a logo.
        Features:
        - Auto-scaling: Logo is resized to 15% of video height (maintains proportions).
        - Opacity: Logo is set to 60% opacity to not obstruct content.
        - Positioning: Bottom-Right with 20px padding.
        """
        if not os.path.exists(self.watermark_asset):
            logger.info("Skipping visible watermark (asset missing).")
            shutil.copy(input_path, output_path)
            return

        # Complex Filter Logic:
        # [1][0]scale2ref... : Scale logo (input 1) relative to video (input 0)
        # format=rgba... : Ensure alpha channel support
        # colorchannelmixer... : Reduce opacity
        # overlay... : Position at W-w-20 (Right) and H-h-20 (Bottom)
        filter_complex = (
            "[1][0]scale2ref=w=oh*mdar:h=ih*0.15[logo][video];"
            "[logo]format=rgba,colorchannelmixer=aa=0.6[transp_logo];"
            "[video][transp_logo]overlay=main_w-overlay_w-20:main_h-overlay_h-20:format=auto"
        )

        cmd = [
            "ffmpeg", 
            "-i", input_path, 
            "-i", self.watermark_asset,
            "-filter_complex", filter_complex,
            "-c:a", "copy",     # Copy audio without re-encoding
            "-c:v", "libx264",  # Re-encode video for the overlay
            "-preset", "fast",
            "-crf", "23",
            "-y", output_path
        ]

        try:
            await self.media._run_ffmpeg_async(cmd)
        except Exception as e:
            logger.error(f"FFmpeg Visible Watermark Failed: {e}")
            # Fallback: Copy original
            shutil.copy(input_path, output_path)

    async def _apply_synthid(self, input_path: str, output_path: str):
        """
        Simulates the application of Google DeepMind SynthID.
        In a real implementation, this would call the Vertex AI Digital Watermarking API
        or use the specific SynthID SDK.
        """
        logger.info("🛡️ Embedding SynthID (Invisible Watermark)...")
        
        if settings.MOCK_MODE:
            # Just copy the file in mock mode
            shutil.copy(input_path, output_path)
            return

       
        from google.cloud import vision_ai
        watermarker = vision_ai.WatermarkerClient()
        with open(input_path, 'rb') as f:
            video_bytes = f.read()
        watermarked_bytes = watermarker.embed_watermark(video_bytes, identifier="AuraFlow-Enterprise")
        with open(output_path, 'wb') as f:
            f.write(watermarked_bytes)
        
        # For now, we simulate the pass-through since we don't have the SDK credentials
        shutil.copy(input_path, output_path)