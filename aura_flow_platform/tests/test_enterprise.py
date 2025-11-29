import asyncio
import sys
import os

sys.path.append(os.path.join(os.path.dirname(__file__), '../backend'))

from app.core.security.quotas import quota_manager
from app.services.quality_control import QualityControlService
from app.core.config import settings

# Force Mock Mode for QC check
settings.MOCK_MODE = True

async def test_quota_system():
    print("💰 Testing Token Bucket Quota System...")
    user_id = "enterprise_client_001"
    
    # 1. Deduct small amount (Should Pass)
    try:
        await quota_manager.check_and_deduct(user_id, estimated_cost=50)
        print("   ✅ Small request approved.")
    except Exception as e:
        print(f"   ❌ Small request failed: {e}")

    # 2. Deduct massive amount (Should Fail)
    try:
        # Default limit is 1000. We ask for 2000.
        await quota_manager.check_and_deduct(user_id, estimated_cost=2000)
        print("   ❌ Large request incorrectly approved!")
    except Exception as e:
        if "429" in str(e) or "exceeded" in str(e):
            print("   ✅ Large request correctly blocked (429).")
        else:
            print(f"   ⚠️ Unexpected error: {e}")

async def test_qc_service():
    print("\n🛡️ Testing Quality Control (Gemini Vision)...")
    qc = QualityControlService()
    
    # Simulate a video path (In mock mode, file existence checks might be skipped or mocked)
    # We rely on the Mock behavior defined in the service
    is_safe = await qc.verify_asset_safety("dummy_video.mp4")
    
    if is_safe:
        print("   ✅ Video passed Safety Check.")
    else:
        print("   ❌ Video rejected by Safety Check.")

if __name__ == "__main__":
    try:
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        loop.run_until_complete(asyncio.gather(
            test_quota_system(),
            test_qc_service()
        ))
    except Exception as e:
        print(f"Test Failed: {e}")