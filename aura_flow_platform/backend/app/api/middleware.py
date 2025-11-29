import time
import json
import logging
import uuid
from fastapi import Request
from starlette.middleware.base import BaseHTTPMiddleware
from app.core.config import settings

# Create a specific logger for Audit trails
audit_logger = logging.getLogger("audit")
audit_logger.setLevel(logging.INFO)

class AuditMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request: Request, call_next):
        start_time = time.time()
        request_id = str(uuid.uuid4())
        
        # 1. Process Request
        response = await call_next(request)
        
        # 2. Filter: Only Log "Write" operations or specific endpoints
        if request.method in ["POST", "PUT", "DELETE"]:
            process_time = time.time() - start_time
            
            # Extract User info (simulated from headers for now)
            user_id = request.headers.get("X-User-ID", "anonymous")
            project_id = "unknown"
            
            # Try to grab project_id from path params if possible (simplified parsing)
            path_parts = request.url.path.split('/')
            if "projects" in path_parts:
                try:
                    idx = path_parts.index("projects")
                    if idx + 1 < len(path_parts):
                        project_id = path_parts[idx + 1]
                except:
                    pass

            # 3. Structured JSON Log
            audit_entry = {
                "log_type": "AUDIT_TRAIL",
                "timestamp": time.time(),
                "request_id": request_id,
                "user_id": user_id,
                "action": request.method,
                "resource": request.url.path,
                "project_id": project_id,
                "status_code": response.status_code,
                "latency_ms": round(process_time * 1000, 2),
                "client_ip": request.client.host
            }
            
            # This print/log will be picked up by Cloud Logging agent
            # and can be routed to BigQuery based on jsonPayload.log_type = "AUDIT_TRAIL"
            print(json.dumps(audit_entry))
            
        return response