import os
import shutil
import uuid
import logging
from contextlib import contextmanager

logger = logging.getLogger(__name__)

class WorkspaceManager:
    """
    Manages a temporary directory for a specific generation job.
    Ensures rigorous cleanup even if the job crashes.
    """
    def __init__(self, base_dir: str = "/tmp"):
        self.base_dir = base_dir
        self.job_id = uuid.uuid4().hex
        self.work_dir = os.path.join(self.base_dir, f"aura_job_{self.job_id}")

    def __enter__(self):
        os.makedirs(self.work_dir, exist_ok=True)
        logger.debug(f"📂 Created workspace: {self.work_dir}")
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        if os.path.exists(self.work_dir):
            shutil.rmtree(self.work_dir)
            logger.debug(f"🧹 Cleaned workspace: {self.work_dir}")

    def get_path(self, filename: str) -> str:
        """Returns a full safe path inside the workspace"""
        return os.path.join(self.work_dir, filename)