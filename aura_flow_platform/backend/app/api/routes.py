import json
import base64
import logging
from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy.orm import Session
from google.cloud import pubsub_v1

from app.db.session import get_db
from app.db.models import VideoAsset, AssetStatus
from app.services.veo_wrapper import get_veo_service, IVeoService
from app.services.gemini_wrapper import GeminiService
from app.core.config import settings
from pydantic import BaseModel

router = APIRouter()
logger = logging.getLogger("aura-flow")

# Initialize Pub/Sub Publisher
publisher = pubsub_v1.PublisherClient()
topic_path = publisher.topic_path(settings.PROJECT_ID, "video-generation-jobs")

# --- Schemas ---
class GenerateRequest(BaseModel):
    project_id: str
    prompt: str

class GenerateResponse(BaseModel):
    asset_id: int
    status: str
    message: str

# --- Endpoints ---

@router.post("/generate", response_model=GenerateResponse, status_code=202)
def request_generation(
    request: GenerateRequest, 
    db: Session = Depends(get_db)
):
    """
    User Endpoint: Creates DB record and pushes event to Pub/Sub.
    Returns immediately.
    """
    # 1. Create Record
    new_asset = VideoAsset(
        project_id=request.project_id,
        prompt=request.prompt,
        status=AssetStatus.PENDING
    )
    db.add(new_asset)
    db.commit()
    db.refresh(new_asset)

    # 2. Publish Message
    message_data = json.dumps({"asset_id": new_asset.id}).encode("utf-8")
    try:
        publisher.publish(topic_path, message_data)
        logger.info(f"Published job for Asset {new_asset.id}")
    except Exception as e:
        logger.error(f"PubSub Error: {e}")
        raise HTTPException(status_code=500, detail="Failed to queue job")

    return {
        "asset_id": new_asset.id,
        "status": "QUEUED",
        "message": "Job submitted to processing queue."
    }

@router.post("/events/worker")
async def worker_handler(
    request: Request,
    db: Session = Depends(get_db),
    veo_service: IVeoService = Depends(get_veo_service) # Dependency Injection
):
    """
    System Endpoint: Triggered by Pub/Sub Push Subscription.
    This performs the heavy GPU work.
    """
    # 1. Parse Pub/Sub Message
    body = await request.json()
    if not body:
        msg = "no Pub/Sub message received"
        print(f"error: {msg}")
        return f"Bad Request: {msg}", 400

    if not isinstance(body, dict) or "message" not in body:
        msg = "invalid Pub/Sub message format"
        print(f"error: {msg}")
        return f"Bad Request: {msg}", 400

    pubsub_message = body["message"]
    data = base64.b64decode(pubsub_message["data"]).decode("utf-8")
    payload = json.loads(data)
    asset_id = payload.get("asset_id")

    logger.info(f"👷 Worker processing Asset {asset_id}")

    # 2. Business Logic
    asset = db.query(VideoAsset).filter(VideoAsset.id == asset_id).first()
    if not asset:
        return "Asset not found", 404
    
    # --- IDEMPOTENCY CHECK START ---
    # We lock the row for update to prevent race conditions
    asset = db.query(VideoAsset).with_for_update().filter(VideoAsset.id == asset_id).first()
    
    if not asset:
        logger.error(f"Asset {asset_id} not found.")
        return "Asset not found", 404

    # If status is already PROCESSING or COMPLETED, ignore this duplicate message
    if asset.status in [AssetStatus.PROCESSING, AssetStatus.COMPLETED]:
        logger.warning(f"⚠️ Duplicate event received for Asset {asset_id}. Status is {asset.status}. Skipping.")
        return "Duplicate Event", 200
    
    # Mark as PROCESSING immediately
    asset.status = AssetStatus.PROCESSING
    db.commit()
    # --- IDEMPOTENCY CHECK END ---


    try:
        # Update Status
        asset.status = AssetStatus.PROCESSING
        db.commit()

        # Generate (Mock or Real based on DI)
        gcs_target = f"gs://{settings.ASSET_BUCKET}/{asset.project_id}"
        video_uri = veo_service.generate_video(asset.prompt, gcs_target) # Pass prompt, receive URI

        # Success
        asset.gcs_uri = video_uri
        asset.status = AssetStatus.COMPLETED
        db.commit()
        logger.info(f"✅ Job Complete: {video_uri}")
        
    except Exception as e:
        logger.error(f"❌ Job Failed: {e}")
        asset.status = AssetStatus.FAILED
        db.commit()
        # Return 200 even on logic failure to acknowledge Pub/Sub (stopping retries)
        # Return 500 if you WANT Pub/Sub to retry
        return "Processing failed", 200 

    return "OK", 200