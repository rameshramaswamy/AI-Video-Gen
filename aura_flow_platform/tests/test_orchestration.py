import asyncio
import aiohttp
import json
import sys
import os

# Add backend to path so we can import models if needed, though this test is HTTP based
sys.path.append(os.path.join(os.path.dirname(__file__), '../backend'))

BASE_URL = "http://localhost:8000"

async def listen_to_stream(project_id):
    """Simulates the SSE Client"""
    url = f"{BASE_URL}/api/v2/projects/{project_id}/stream"
    print(f"🎧 Listening to stream: {url}")
    
    async with aiohttp.ClientSession() as session:
        async with session.get(url) as response:
            async for line in response.content:
                if line:
                    decoded = line.decode('utf-8').strip()
                    if decoded.startswith("data:"):
                        # SSE format is "data: {json}"
                        json_str = decoded[5:]
                        data = json.loads(json_str)
                        event_type = data.get("event")
                        payload = data.get("data")
                        
                        print(f"\n🔔 EVENT received: [{event_type}]")
                        if event_type == "ASSET_READY":
                            print(f"   🎬 Clip Ready! URL: {payload.get('video_url')}")
                        elif event_type == "STATUS":
                            print(f"   ℹ️  Status: {payload.get('step')}")
                            if payload.get("step") == "COMPLETED":
                                print("\n✅ Project Finished. Exiting Listener.")
                                return

async def run_test():
    print("🚀 Starting Phase 4 Integration Test...")
    
    # 1. Create Project
    async with aiohttp.ClientSession() as session:
        payload = {
            "title": "Orchestration Demo",
            "brief": "Scene 1: A futuristic drone flying over a city. Audio: The future of delivery is here."
        }
        async with session.post(f"{BASE_URL}/api/v2/projects", json=payload) as resp:
            if resp.status != 200:
                print(f"❌ Failed to create project: {await resp.text()}")
                return
            
            result = await resp.json()
            project_id = result["project_id"]
            print(f"✅ Project Created: {project_id}")

    # 2. Connect to Stream (Blocks until complete)
    await listen_to_stream(project_id)

if __name__ == "__main__":
    # Ensure backend is running!
    # Uvicorn needs to be running in a separate terminal:
    # cd aura_flow_platform/backend && uvicorn main:app --reload
    
    try:
        asyncio.run(run_test())
    except KeyboardInterrupt:
        pass
    except Exception as e:
        print(f"Test Failed (Is Backend Running?): {e}")