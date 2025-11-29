import time
import logging
from fastapi import HTTPException
from app.core.redis_client import redis_connector

logger = logging.getLogger(__name__)

class QuotaManager:
    """
    Manages usage limits using a Token Bucket algorithm via Redis.
    Structure: User starts with X credits. Every request costs Y credits.
    Refills are handled by a separate scheduled job or lazy-refill logic.
    For this implementation, we use a simple 'Daily Cap'.
    """
    
    def __init__(self):
        self.default_daily_limit = 1000 # credits
        self.cost_per_second_video = 10 # 1 sec video = 10 credits

    async def check_and_deduct(self, user_id: str, estimated_cost: int):
        """
        Atomically checks if user has enough credits and deducts them.
        """
        redis = await redis_connector.get_client()
        key = f"quota:{user_id}:daily"
        
        # Lua script for atomicity (Check + Decrement)
        # ARGV[1] = cost
        # ARGV[2] = limit
        lua_script = """
        local current = tonumber(redis.call('get', KEYS[1]) or '0')
        local limit = tonumber(ARGV[2])
        local cost = tonumber(ARGV[1])
        
        if current + cost > limit then
            return -1
        else
            return redis.call('incrby', KEYS[1], cost)
        end
        """
        
        script = redis.register_script(lua_script)
        new_usage = await script(keys=[key], args=[estimated_cost, self.default_daily_limit])
        
        if new_usage == -1:
            logger.warning(f"⛔ Quota Exceeded for user {user_id}")
            raise HTTPException(
                status_code=429, 
                detail="Daily generation quota exceeded. Upgrade your plan."
            )
        
        # Set expiry for the key to midnight (simplification: 24h TTL)
        await redis.expire(key, 86400)
        
        logger.info(f"💰 Credits deducted: {estimated_cost} for {user_id}. Usage: {new_usage}/{self.default_daily_limit}")
        return True

    def estimate_cost(self, duration_seconds: float) -> int:
        return int(duration_seconds * self.cost_per_second_video)

quota_manager = QuotaManager()