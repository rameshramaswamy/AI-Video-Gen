import os
import redis.asyncio as redis
from app.core.config import settings

class RedisClient:
    def __init__(self):
        # In prod, fetch from Secret Manager or Env
        self.redis_url = os.getenv("REDIS_URL", "redis://localhost:6379")
        self.client = None

    async def get_client(self):
        if self.client is None:
            self.client = redis.from_url(self.redis_url, decode_responses=True)
        return self.client

    async def close(self):
        if self.client:
            await self.client.close()

# Singleton
redis_connector = RedisClient()