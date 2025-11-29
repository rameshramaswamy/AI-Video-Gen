import logging
import asyncio
from sqlalchemy.orm import Session
from app.db.session import SessionLocal
from app.db.models import VideoAsset, AssetStatus # Assuming these exist from Phase 1
from app.orchestrator.notifications import notification_manager
from app.services.brief_analyzer import BriefAnalyzerService
from app.services.audio_service import AudioService
from app.services.prompt_engine import PromptEngineService
from app.services.flow_engine import FlowEngine
from app.schemas.brief import Shot
from app.services.storage_service import StorageService

logger = logging.getLogger(__name__)

class ProjectOrchestrator:
    def __init__(self, flow_engine: FlowEngine):
        self.analyzer = BriefAnalyzerService()
        self.audio = AudioService()
        self.prompt_engine = PromptEngineService()
        self.flow = flow_engine
        self.storage = StorageService() 
        # RATE LIMITING: Only allow 3 concurrent video generations at a time
        self.concurrency_limit = asyncio.Semaphore(3)

    async def run_project_workflow(self, project_id: str, raw_brief: str, webhook_url: str = None):
        """
        Full lifecycle with DB persistence and error handling.
        """
        db = SessionLocal()
        try:
            # 1. ANALYSIS
            await self._emit(project_id, "STATUS", {"step": "ANALYZING_BRIEF"})
            project_data = await asyncio.to_thread(self.analyzer.analyze_text, raw_brief)
            
            # Persist the Plan (In a real app, save shots to DB table 'shots')
            # For Phase 4 demo, we send the plan to UI
            await self._emit(project_id, "BRIEF_COMPLETE", project_data.dict())

            # 2. PARALLEL EXECUTION (With Semaphore)
            tasks = []
            total_shots = len(project_data.shots)
            
            for index, shot in enumerate(project_data.shots):
                # Create Task for each shot
                tasks.append(
                    self._process_single_shot_safe(
                        project_id, shot, index, total_shots, project_data.style_preset, db
                    )
                )
            
            # Run all shots (the semaphore inside _process controls concurrency)
            await asyncio.gather(*tasks)

            await self._emit(project_id, "STATUS", {"step": "COMPLETED"})

            # At the very end:
            final_payload = {
                "project_id": project_id,
                "status": "COMPLETED",
                "video_url": final_signed_url,
                "duration": total_duration
            }
            
            # Fire and forget (await ensures it runs, but we might want to background it completely)
            if webhook_url:
                await webhook_dispatcher.send_completion_webhook(webhook_url, final_payload)

        except Exception as e:
            logger.error(f"❌ Workflow Fatal Error: {e}")
            await self._emit(project_id, "ERROR", {"message": str(e)})
        finally:
            db.close()

    async def _process_single_shot_safe(self, project_id, shot, index, total, style, db):
        """
        Wrapper to handle semaphore and errors per shot.
        """
        try:
            # Acquire slot in semaphore (Rate Limit)
            async with self.concurrency_limit:
                await self._process_single_shot_logic(project_id, shot, style)
                
        except Exception as e:
            logger.error(f"Shot {shot.id} Failed: {e}")
            await self._emit(project_id, "SHOT_ERROR", {"id": shot.id, "error": str(e)})

    async def _process_single_shot_logic(self, project_id: str, shot: Shot, style: str):
        """
        Core logic for a single shot.
        """
        # A. Audio (Phase 2)
        await self._emit(project_id, "SHOT_STATUS", {"id": shot.id, "status": "GENERATING_AUDIO"})
        audio_bytes, duration = await self.audio.generate_audio_in_memory(shot.audio_script)
        
        # Save temp audio
        audio_filename = f"/tmp/{project_id}_shot_{shot.id}.wav"
        with open(audio_filename, "wb") as f:
            f.write(audio_bytes)

        # B. Prompt (Phase 2)
        technical_prompt = self.prompt_engine.construct_veo_prompt(shot, style)

        # C. Video (Phase 3)
        await self._emit(project_id, "SHOT_STATUS", {"id": shot.id, "status": "GENERATING_VIDEO"})
        
        # This call is now throttled by the Semaphore in the parent method
        video_path = await self.flow.generate_long_form_scene(
            project_id=project_id,
            prompt=technical_prompt,
            target_duration=duration
        )

        # D. Mux (Phase 3)
        final_shot_path = f"/tmp/{project_id}_shot_{shot.id}_final.mp4"
        await self.flow.assemble_final_cut(video_path, audio_filename, final_shot_path)

        # E. Notify UI
        await self._emit(project_id, "ASSET_READY", {
            "shot_id": shot.id,
            "video_url": f"http://localhost:8000/static/{project_id}_shot_{shot.id}_final.mp4",
            "duration": duration,
            "prompt": technical_prompt
        })

    async def _emit(self, pid, event, data):
        """Helper to reduce code verbosity"""
        await notification_manager.emit_update(pid, event, data)