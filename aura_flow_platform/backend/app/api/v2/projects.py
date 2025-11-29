from fastapi import APIRouter, BackgroundTasks, Depends
from pydantic import BaseModel
import uuid

from app.orchestrator.workflow import ProjectOrchestrator
from app.services.flow_engine import FlowEngine
from app.services.veo_wrapper import get_veo_service

router = APIRouter()

# Dependency Injection setup
def get_orchestrator():
    # Construct dependency tree
    veo = get_veo_service()
    flow = FlowEngine(veo)
    return ProjectOrchestrator(flow)

class CreateProjectRequest(BaseModel):
    title: str
    brief: str

class ProjectResponse(BaseModel):
    project_id: str
    status: str

@router.post("/projects", response_model=ProjectResponse)
async def create_project(
    request: CreateProjectRequest, 
    background_tasks: BackgroundTasks,
    orchestrator: ProjectOrchestrator = Depends(get_orchestrator)
):
    """
    Starts a new AI Video Production process.
    """
    project_id = str(uuid.uuid4())
    
    # Run the heavy orchestration in the background
    background_tasks.add_task(
        orchestrator.run_project_workflow, 
        project_id, 
        request.brief
    )
    
    return {
        "project_id": project_id,
        "status": "INITIALIZING"
    }