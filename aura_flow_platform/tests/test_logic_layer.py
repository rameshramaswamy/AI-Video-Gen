import os
import sys
import asyncio
import time

sys.path.append(os.path.join(os.path.dirname(__file__), '../backend'))

from app.services.brief_analyzer import BriefAnalyzerService
from app.services.prompt_engine import PromptEngineService
from app.services.audio_service import AudioService

async def process_shot(shot, prompt_engine, audio_service, style):
    """Helper to process a single shot concurrently"""
    print(f"   🎬 Processing Shot {shot.id} (Async)...")
    
    # 1. Prompt
    technical_prompt = prompt_engine.construct_veo_prompt(shot, style)
    
    # 2. Audio (The heavy I/O)
    audio_bytes, duration = await audio_service.generate_audio_in_memory(shot.audio_script)
    
    print(f"   ✅ Shot {shot.id} Ready: {duration}s Audio | Prompt: {technical_prompt[:30]}...")
    return {
        "id": shot.id,
        "prompt": technical_prompt,
        "duration": duration,
        "bytes_len": len(audio_bytes)
    }

async def test_async_pipeline():
    print("🚀 Starting OPTIMIZED Phase 2 Test...")
    start_time = time.time()

    analyzer = BriefAnalyzerService()
    prompt_engine = PromptEngineService()
    audio_service = AudioService()

    raw_brief = """
    Scene 1: Operator approaches the forklift. Morning light.
    Narrator: Inspect the tires before entry.
    Scene 2: Operator sits in seat. Close up.
    Narrator: Fasten your seatbelt immediately.
    Scene 3: Operator turns key. Hands visible.
    Narrator: Start the engine and check gauges.
    """

    # 1. Analyze (Sequential - logic dependency)
    project = analyzer.analyze_text(raw_brief)
    print(f"🧠 Analysis done in {time.time() - start_time:.2f}s")

    # 2. Process Shots (Parallel)
    tasks = [
        process_shot(shot, prompt_engine, audio_service, project.style_preset) 
        for shot in project.shots
    ]
    
    results = await asyncio.gather(*tasks)

    total_time = time.time() - start_time
    print(f"\n✨ Processed {len(results)} shots in {total_time:.2f} seconds.")
    print("   (Note: Sequential execution would have taken 3x longer)")

if __name__ == "__main__":
    asyncio.run(test_async_pipeline())