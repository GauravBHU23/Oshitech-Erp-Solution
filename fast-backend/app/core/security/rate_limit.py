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
        await _count(scope, client_ip, limit, window_seconds)

    return enforce


async def _count(scope: str, identity: str, limit: int, window_seconds: int) -> None:
    client_hash = hashlib.sha256(identity.encode("utf-8")).hexdigest()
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


def shared_school_limit(scope: str, field: str, limit: int, network_limit: int, seconds: int = 60):
    """Cap traffic per network before allocating a counter for each email or token."""
    network = shared_ip_rate_limit(scope=scope + ":network", limit=network_limit, window_seconds=seconds)

    async def enforce(request: Request) -> None:
        await network(request)
        try:
            body = await request.json()
        except ValueError as exc:
            raise HTTPException(400, "Invalid JSON.") from exc
        value = str(body.get(field, "")) if isinstance(body, dict) else ""
        if field in ("email", "registration_no"):
            value = value.strip().lower()
        await _count(scope, value, limit, seconds)

    return enforce
