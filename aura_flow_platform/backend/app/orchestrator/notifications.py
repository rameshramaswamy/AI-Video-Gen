import logging
import json
import asyncio
from typing import AsyncGenerator, Dict, Any

# We assume the Redis Connector from the optimization step exists.
# If running locally without Redis, this needs a fallback, but for Enterprise code
# we assume the infrastructure is present.
from app.core.redis_client import redis_connector

logger = logging.getLogger(__name__)

class NotificationManager:
    """
    Enterprise Notification System.
    
    Features:
    1. Distributed Broadcasting: Uses Redis Pub/Sub so events reach users across any server instance.
    2. History Replay: Stores events in a Redis List so users who refresh the page don't lose the timeline.
    3. Heartbeats: Sends 'ping' events to keep LB/Proxy connections alive during idle periods.
    """

    def __init__(self):
        # Time-To-Live for project history in seconds (24 Hours)
        self.history_ttl = 86400 
        self.heartbeat_interval = 15.0

    async def emit_update(self, project_id: str, event_type: str, data: Dict[str, Any]):
        """
        Publishes an event to the distributed bus and archives it for history.
        
        Args:
            project_id: The unique project UUID.
            event_type: e.g., "STATUS", "ASSET_READY", "ERROR".
            data: The payload dictionary.
        """
        try:
            redis = await redis_connector.get_client()
            
            channel_key = f"project:{project_id}:events"
            history_key = f"project:{project_id}:history"
            
            # Serialize payload once
            # SSE format expects 'data' to be a string
            payload_str = json.dumps({
                "event": event_type,
                "data": json.dumps(data) # Double serialize: data field is a JSON string
            })
            
            # Use a Pipeline for atomicity and network efficiency
            async with redis.pipeline() as pipe:
                # 1. Archive in History List (Append to Right)
                await pipe.rpush(history_key, payload_str)
                # 2. Refresh Expiry on History
                await pipe.expire(history_key, self.history_ttl)
                # 3. Broadcast to active listeners
                await pipe.publish(channel_key, payload_str)
                
                await pipe.execute()
                
            logger.debug(f"📡 Redis Emitted: {event_type} for {project_id}")

        except Exception as e:
            logger.error(f"❌ Notification Emit Failed: {e}")
            # Non-blocking failure: If Redis is down, we log but don't crash the workflow

    async def event_generator(self, project_id: str, request) -> AsyncGenerator[Dict, None]:
        """
        The SSE Generator.
        Replays history first, then streams live events.
        """
        redis = await redis_connector.get_client()
        channel_key = f"project:{project_id}:events"
        history_key = f"project:{project_id}:history"

        # --- PHASE 1: REPLAY HISTORY ---
        # Solves "The Refresh Bug"
        try:
            # Fetch all items in the list (0 to -1)
            history = await redis.lrange(history_key, 0, -1)
            if history:
                logger.info(f"↺ Replaying {len(history)} events for {project_id}")
                for msg_str in history:
                    # Check disconnection early
                    if await request.is_disconnected():
                        return

                    # Parse the outer wrapper to get the SSE structure
                    msg = json.loads(msg_str)
                    yield {
                        "event": msg["event"],
                        "data": msg["data"]
                    }
        except Exception as e:
            logger.error(f"History Replay Failed: {e}")
            # Continue to live stream even if history fails

        # --- PHASE 2: LIVE STREAM ---
        pubsub = redis.pubsub()
        await pubsub.subscribe(channel_key)
        logger.info(f"🔌 Client subscribed to {channel_key}")

        try:
            while True:
                # 1. Check client connection status
                if await request.is_disconnected():
                    logger.info(f"👋 Client disconnected: {project_id}")
                    break

                try:
                    # 2. Wait for message with timeout (Heartbeat logic)
                    # ignore_subscribe_messages=True filters out the initial subscription confirmation
                    message = await asyncio.wait_for(
                        pubsub.get_message(ignore_subscribe_messages=True), 
                        timeout=self.heartbeat_interval
                    )

                    if message and message["type"] == "message":
                        # message['data'] is the payload_str we published in emit_update
                        payload = json.loads(message["data"])
                        yield {
                            "event": payload["event"],
                            "data": payload["data"]
                        }

                except asyncio.TimeoutError:
                    # 3. Send Keep-Alive Ping
                    # Prevents Load Balancers (GCP/AWS) from closing idle connections
                    # during long video generation steps.
                    yield {
                        "event": "ping",
                        "data": ""
                    }
                except Exception as inner_e:
                    logger.error(f"Stream Error: {inner_e}")
                    # Brief pause to prevent tight loop on error
                    await asyncio.sleep(1)

        finally:
            # Clean up subscription resource
            await pubsub.unsubscribe(channel_key)
            await pubsub.close()

# Singleton Instance
notification_manager = NotificationManager()