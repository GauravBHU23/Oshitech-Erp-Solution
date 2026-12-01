"""Shared Redis-backed IP limits for FastAPI's public endpoints."""
import hashlib

from fastapi import HTTPException, Request, status
from redis.exceptions import RedisError

from app.core.security.sessions import get_redis

_INCREMENT_WITH_TTL = """
local count = redis.call('INCR', KEYS[1])
if count == 1 then
    redis.call('EXPIRE', KEYS[1], ARGV[1])
end
return count
"""


def shared_ip_rate_limit(*, scope: str, limit: int, window_seconds: int):
    """Return a FastAPI dependency with a cross-worker fixed-window IP limit.

    Nginx overwrites X-Forwarded-For from Cloudflare's trusted CF-Connecting-IP
    header, and Uvicorn trusts only the private proxy path in this deployment.
    Hash the address before using it in Redis keys.
    """

    async def enforce(request: Request) -> None:
        client_ip = request.client.host if request.client else "unknown"
        client_hash = hashlib.sha256(client_ip.encode("utf-8")).hexdigest()
        key = f"oshitech:fastapi:rate-limit:{scope}:{client_hash}"
        try:
            count = await get_redis().eval(_INCREMENT_WITH_TTL, 1, key, window_seconds)
        except RedisError as exc:
            # These public routes fail closed if shared rate-limit state is down.
            raise HTTPException(
                status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
                detail="Service temporarily unavailable. Please try again shortly.",
            ) from exc

        if int(count) > limit:
            raise HTTPException(
                status_code=status.HTTP_429_TOO_MANY_REQUESTS,
                detail="Too many requests. Please try again shortly.",
                headers={"Retry-After": str(window_seconds)},
            )

    return enforce
