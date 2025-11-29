from fastapi import APIRouter, Request
from sse_starlette.sse import EventSourceResponse
from app.orchestrator.notifications import notification_manager

router = APIRouter()

@router.get("/projects/{project_id}/stream")
async def message_stream(request: Request, project_id: str):
    """
    Connects frontend to Redis channel via SSE.
    """
    # Simply delegates the generator to the manager
    return EventSourceResponse(
        notification_manager.event_generator(project_id, request)
    )