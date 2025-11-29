import math
import logging
import os
import shutil
import asyncio
from typing import List, Optional

from app.core.config import settings
from app.core.workspace import WorkspaceManager
from app.services.media_processor import MediaProcessor
from app.services.veo_wrapper import IVeoService

logger = logging.getLogger(__name__)

class FlowEngine:
    """
    The Director of the platform.
    Orchestrates the recursive generation of video segments to create seamless,
    long-form content that exceeds individual model limitations.
    """

    def __init__(self, veo_service: IVeoService):
        self.veo = veo_service
        self.media = MediaProcessor()
        
        # --- Cinematic Flow Configuration ---
        # Veo 3.1 generates 8 seconds max.
        # We use a 1-second overlap to create an invisible cross-dissolve transition.
        self.raw_clip_length = 8.0
        self.overlap_duration = 1.0 
        self.effective_length = self.raw_clip_length - self.overlap_duration

    async def generate_long_form_scene(
        self, 
        project_id: str,
        prompt: str, 
        target_duration: float,
        consistency_tag: Optional[str] = None
    ) -> str:
        num_segments = math.ceil(target_duration / self.effective_length)
        
        # Storage root for this project (Simulated GCS bucket structure)
        # In real app: gcs_base = f"gs://{settings.ASSET_BUCKET}/{project_id}"
        # Here we map it to a persistent local path to simulate "Remote Storage"
        project_storage = os.path.join("/tmp/aura_storage", project_id)
        os.makedirs(project_storage, exist_ok=True)

        with WorkspaceManager() as ws:
            clip_paths = []
            
            for i in range(num_segments):
                # 1. Checkpoint Key
                segment_filename = f"segment_{i}.mp4"
                remote_checkpoint_path = os.path.join(project_storage, segment_filename)
                local_work_path = ws.get_path(segment_filename)
                
                # --- OPTIMIZATION 1: CHECKPOINTING ---
                if os.path.exists(remote_checkpoint_path):
                    logger.info(f"   💾 Found Checkpoint for Segment {i}. Skipping Generation.")
                    shutil.copy(remote_checkpoint_path, local_work_path)
                    clip_paths.append(local_work_path)
                    
                    # Ensure we have the seed frame for the next loop (if needed)
                    # We might need to extract it from this downloaded clip
                    if i < num_segments - 1:
                        final_clip_path = local_work_path # It is now local
                        # (Extraction logic follows below...)
                else:
                    # Not found, Generate it
                    logger.info(f"   🎥 Generating Segment {i}...")
                    
                    # Logic to construct prompt...
                    current_prompt = prompt if i == 0 else f"{prompt}, continuous action"
                    
                    # Call Veo
                    self.veo.generate_video(current_prompt, local_work_path)
                    
                    # Simulate Upload to Checkpoint Store
                    shutil.copy(local_work_path, remote_checkpoint_path)
                    clip_paths.append(local_work_path)

                # --- End Checkpoint Logic ---

                # Extract Frame (Same as before)
                if i < num_segments - 1:
                     extract_timestamp = self.raw_clip_length - self.overlap_duration
                     seed_filename = f"seed_{i}.jpg"
                     last_frame_path = ws.get_path(seed_filename)
                     
                     await self.media.extract_frame_at_time(
                        clip_paths[-1], extract_timestamp, last_frame_path
                     )

            # Stitching
            stitched_filename = f"stitched_{project_id}.mp4"
            final_output_path = ws.get_path(stitched_filename)
            
            await self.media.seamless_stitch(
                clip_paths, self.overlap_duration, final_output_path
            )
            
            return final_output_path # Returns path to workspace file

    async def assemble_final_cut(self, video_path: str, audio_path: str, output_path: str) -> str:
        """
        Muxes with Elastic Sync.
        """
        # 1. Get Audio Duration (Phase 2 Audio Service helper or MediaProcessor helper)
        # For now, we use FFmpeg to read it
        audio_duration = self.media._get_duration(audio_path)
        
        with WorkspaceManager() as ws:
            # 2. Retime Video (Optimization 2)
            retimed_video = ws.get_path("retimed_temp.mp4")
            await self.media.retime_video_to_audio(video_path, audio_duration, retimed_video)
            
            # 3. Mux
            # Now inputs are equal length, so standard mux is safe
            return await self.media.mux_audio_video(retimed_video, audio_path, output_path)

    async def _ensure_local_asset(self, uri: str, target_local_path: str, ws: WorkspaceManager) -> str:
        """
        Helper to handle the disconnect between GCS URIs and Local FFmpeg.
        If URI is gs://, it downloads it.
        If Mock Mode, it ensures a dummy file exists.
        """
        if os.path.exists(uri):
            return uri
            
        if os.path.exists(target_local_path):
            return target_local_path

        # If we are here, the file missing. 
        if settings.MOCK_MODE:
            # Generate a dummy test pattern video for FFmpeg to consume
            logger.info(f"   🧪 Creating dummy video segment: {target_local_path}")
            cmd = [
                "ffmpeg", "-f", "lavfi", "-i", 
                f"testsrc=duration={self.raw_clip_length}:size=1280x720:rate=24", 
                "-c:v", "libx264", "-preset", "ultrafast",
                "-y", target_local_path
            ]
            process = await asyncio.create_subprocess_exec(
                *cmd, stdout=asyncio.subprocess.DEVNULL, stderr=asyncio.subprocess.DEVNULL
            )
            await process.wait()
            return target_local_path
        
        # Real Mode: Add GCS Download Logic Here
        # storage_client.download_blob(uri, target_local_path)
        raise FileNotFoundError(f"Video segment missing: {uri}")