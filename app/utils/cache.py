"""Redis cache utilities"""
import json
import logging
from typing import Any, Optional

import redis
from redis.connection import ConnectionPool

from app.config import get_settings

logger = logging.getLogger(__name__)
settings = get_settings()

# Create connection pool
pool = ConnectionPool.from_url(
    settings.redis_url,
    max_connections=50,  # above the 40 threads that serve requests
    socket_timeout=5,
    socket_connect_timeout=5,
    retry_on_timeout=True,
    health_check_interval=30,
)

# Redis client
redis_client = redis.Redis(connection_pool=pool, decode_responses=True)


class CacheService:
    """Redis cache service for similarity results"""
    
    # Increase when the stored format or the scoring rules change; old entries are then ignored
    CACHE_VERSION = "v3"
    LEAD_SCORE_VERSION = "v3"
    
    SIMILARITY_ENGINES = ("content", "collaborative", "hybrid")
    
    @staticmethod
    def _similarity_key(engine: str, vehicle_type: str, vehicle_id: int) -> str:
        return f"similarity:{engine}:{vehicle_type}:{vehicle_id}:{CacheService.CACHE_VERSION}"
    
    @staticmethod
    def get_similarity(engine: str, vehicle_type: str, vehicle_id: int) -> Optional[dict]:
        """Get the cached result of one engine for a vehicle, or None"""
        key = CacheService._similarity_key(engine, vehicle_type, vehicle_id)
        try:
            cached = redis_client.get(key)
            return json.loads(cached) if cached else None
        except Exception as e:
            logger.error(f"Error getting {key}: {e}")
            return None
    
    @staticmethod
    def set_similarity(engine: str, vehicle_type: str, vehicle_id: int, data: dict) -> bool:
        """Cache the result of one engine; collaborative results change slowly and live longer"""
        key = CacheService._similarity_key(engine, vehicle_type, vehicle_id)
        ttl = settings.cache_ttl_precomputed if engine == "collaborative" else settings.cache_ttl_ondemand
        try:
            redis_client.setex(key, ttl, json.dumps(data))
            return True
        except Exception as e:
            logger.error(f"Error setting {key}: {e}")
            return False
    
    @staticmethod
    def invalidate_similarity(vehicle_type: str, vehicle_id: int) -> bool:
        """Remove the cached results of all engines for a vehicle"""
        try:
            redis_client.delete(*(
                CacheService._similarity_key(engine, vehicle_type, vehicle_id)
                for engine in CacheService.SIMILARITY_ENGINES
            ))
            return True
        except Exception as e:
            logger.error(f"Error invalidating cache for {vehicle_type}:{vehicle_id}: {e}")
            return False
    
    @staticmethod
    def check_connection() -> bool:
        """Check if Redis connection is healthy"""
        try:
            return redis_client.ping()
        except Exception:
            return False

    # ── Lead Scoring ────────────────────────────────────────────────────────

    @staticmethod
    def _lead_score_key(inquiry_id: int) -> str:
        return f"lead_score:inquiry:{inquiry_id}:{CacheService.LEAD_SCORE_VERSION}"

    @staticmethod
    def get_lead_score(inquiry_id: int) -> Optional[dict]:
        """Get cached lead score for an inquiry"""
        try:
            key = CacheService._lead_score_key(inquiry_id)
            cached = redis_client.get(key)
            if cached:
                logger.debug(f"Lead score cache HIT: {key}")
                return json.loads(cached)
            logger.debug(f"Lead score cache MISS: {key}")
            return None
        except Exception as e:
            logger.error(f"Error getting lead score cache for inquiry {inquiry_id}: {e}")
            return None

    @staticmethod
    def set_lead_score(inquiry_id: int, data: dict, ttl: Optional[int] = None) -> bool:
        """Cache lead score for an inquiry"""
        try:
            key = CacheService._lead_score_key(inquiry_id)
            ttl = ttl or settings.cache_ttl_lead_score
            redis_client.setex(key, ttl, json.dumps(data))
            logger.debug(f"Cached lead score {key} with TTL {ttl}s")
            return True
        except Exception as e:
            logger.error(f"Error setting lead score cache for inquiry {inquiry_id}: {e}")
            return False

    @staticmethod
    def invalidate_lead_score(inquiry_id: int) -> bool:
        """Remove cached lead score for an inquiry (call when inquiry state changes)"""
        try:
            key = CacheService._lead_score_key(inquiry_id)
            redis_client.delete(key)
            logger.debug(f"Invalidated lead score cache: {key}")
            return True
        except Exception as e:
            logger.error(f"Error invalidating lead score cache for inquiry {inquiry_id}: {e}")
            return False

