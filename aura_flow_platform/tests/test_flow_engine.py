import asyncio
import os
import sys

sys.path.append(os.path.join(os.path.dirname(__file__), '../backend'))

from app.services.flow_engine import FlowEngine
from app.services.veo_wrapper import get_veo_service
from app.core.config import settings

# Force Mock Mode for testing logic without GPU costs
settings.MOCK_MODE = True 

async def test_scene_extension():
    print("🌊 Starting Flow Engine Test (Scene Extension)...")
    
    # 1. Setup
    veo_service = get_veo_service() # Uses MockVeoService
    engine = FlowEngine(veo_service)
    
    # 2. Define Request
    # User wants a 18-second video. Veo limit is 8s.
    # Expectation: 3 segments (8s, 8s, 2s) -> Stitched.
    prompt = "A drone flying over a solar farm in the Australian outback"
    target_duration = 18.0 
    
    # 3. Create Dummy Audio (to simulate Phase 2 output)
    dummy_audio = "test_audio.wav"
    _create_dummy_audio(dummy_audio, duration=18.0)

    try:
        # 4. Generate Segments (The Loop)
        print(f"\n1️⃣  Generating Segments for {target_duration}s...")
        clips = await engine.generate_long_form_scene(
            project_id="test-proj-001",
            prompt=prompt,
            target_duration=target_duration
        )
        print(f"   ✅ Generated {len(clips)} clips: {clips}")
        
        # 5. Assembly (Stitch + Mux)
        print(f"\n2️⃣  Assembling Final Cut...")
        final_video = await engine.assemble_final_cut(
            clips=clips,
            audio_path=dummy_audio,
            output_filename="flow_engine_result.mp4"
        )
        
        print(f"\n🎉 SUCCESS! Final video created: {final_video}")
        print(f"   (Check this file to see the stitched testsrc patterns)")

    except Exception as e:
        print(f"\n❌ FAILED: {e}")
    finally:
        # Cleanup
        if os.path.exists(dummy_audio):
            os.remove(dummy_audio)
        for clip in clips:
            if os.path.exists(clip):
                os.remove(clip)
            # Remove last frame images
            img = clip.replace(".mp4", "_lastframe.jpg")
            if os.path.exists(img):
                os.remove(img)

def _create_dummy_audio(path, duration):
    """Generates silent audio for testing muxing"""
    import subprocess
    cmd = [
        "ffmpeg", "-f", "lavfi", "-i", f"anullsrc=r=24000:cl=mono", 
        "-t", str(duration), "-y", path
    ]
    subprocess.run(cmd, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)

if __name__ == "__main__":
    # Check for FFmpeg first
    import shutil
    if not shutil.which("ffmpeg"):
        print("❌ Error: FFmpeg is not installed. Test will fail.")
        sys.exit(1)
        
    asyncio.run(test_scene_extension())