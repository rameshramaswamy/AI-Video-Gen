from fastapi import FastAPI
from app.api.routes import router
from app.core.config import settings
from app.core.logging_config import setup_logging

setup_logging() # Call this before creating app
app = FastAPI(title="Aura Flow Engine", version="0.1.0")

app.include_router(router, prefix="/api/v1")

@app.get("/health")
def health_check():
    return {"status": "healthy", "service": "aura-flow-gen"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)