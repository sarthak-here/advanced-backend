import json
import logging
from typing import Any, Optional

from app.redis_client import redis_client
from app.config import settings

logger = logging.getLogger(__name__)


class CacheService:
    @staticmethod
    async def get(key: str) -> Optional[Any]:
        try:
            value = await redis_client.get(key)
            return json.loads(value) if value else None
        except Exception as e:
            logger.warning(f"Cache GET failed for {key}: {e}")
            return None

    @staticmethod
    async def set(key: str, value: Any, ttl: int = settings.CACHE_TTL) -> None:
        try:
            await redis_client.setex(key, ttl, json.dumps(value, default=str))
        except Exception as e:
            logger.warning(f"Cache SET failed for {key}: {e}")

    @staticmethod
    async def delete(key: str) -> None:
        try:
            await redis_client.delete(key)
        except Exception as e:
            logger.warning(f"Cache DELETE failed for {key}: {e}")

    @staticmethod
    async def delete_pattern(pattern: str) -> None:
        try:
            keys = await redis_client.keys(pattern)
            if keys:
                await redis_client.delete(*keys)
        except Exception as e:
            logger.warning(f"Cache pattern DELETE failed for {pattern}: {e}")
