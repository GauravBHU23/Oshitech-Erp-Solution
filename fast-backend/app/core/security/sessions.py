"""Direct port of backend/apps/accounts/sessions.py — compatible with Django's
django.core.cache Redis wire format so sessions created by one backend are visible
(touchable/revocable) to the other during the coexistence window.

Verified directly against Django's cache backend source
(django.core.cache.backends.redis.RedisCache / RedisSerializer):
  - Key format is "{KEY_PREFIX}:{version}:{key}" (default_key_func) — this project's
    prod.py sets KEY_PREFIX="oshitech", version defaults to 1.
  - Values are pickled (pickle.dumps/loads) EXCEPT plain `int`s, which Django's
    RedisSerializer stores as plain ints. Django's sessions.py stores floats
    (time.time()) and lists (session id lists) — both of those ARE pickled; only an
    actual Python int bypasses pickling, which never happens here.

Original (unprefixed) key scheme, now wrapped by _django_cache_key():
  auth:session:{user_id}:{session_id}      -> last-touched unix timestamp (float), sliding TTL
  auth:user-sessions:{user_id}             -> session ids retained for cleanup
  auth:current-session:{user_id}           -> the only sid accepted by either API
"""
import io
import pickle
import time
import uuid

import redis.asyncio as redis

from app.config import get_settings

_settings = get_settings()
_redis: redis.Redis | None = None

_CACHE_KEY_PREFIX = "oshitech"  # must match Django prod.py CACHES["default"]["KEY_PREFIX"]
_CACHE_VERSION = 1


def get_redis() -> redis.Redis:
    """Raw bytes (decode_responses=False) — pickle needs the exact bytes Django wrote."""
    global _redis
    if _redis is None:
        _redis = redis.from_url(_settings.redis_cache_url, decode_responses=False)
    return _redis


def _django_cache_key(key: str) -> str:
    return f"{_CACHE_KEY_PREFIX}:{_CACHE_VERSION}:{key}"


async def acquire_refresh_lock(jti: str | None, timeout: int = 60) -> bool:
    if not jti:
        return False
    return bool(await get_redis().set(_django_cache_key(f"auth:refresh-lock:{jti}"), b"1", ex=timeout, nx=True))


def _dumps(value) -> bytes:
    if type(value) is int:
        return str(value).encode()
    return pickle.dumps(value, pickle.HIGHEST_PROTOCOL)


def _loads(raw: bytes | None, *, admin_otp: bool = False):
    if raw is None:
        return None
    # Django's Redis cache stores these session primitives as pickles. Refuse
    # globals/classes and any unexpected object type before using shared cache data.
    if len(raw) > 65536:
        return None
    try:
        value = int(raw)
        return value
    except ValueError:
        pass

    class PrimitiveUnpickler(pickle.Unpickler):
        def find_class(self, module, name):
            raise pickle.UnpicklingError("Global objects are not allowed in session cache values.")

    try:
        value = PrimitiveUnpickler(io.BytesIO(raw)).load()
    except (pickle.UnpicklingError, EOFError, ValueError, TypeError, AttributeError):
        return None
    if admin_otp:
        # Only admin login challenges share this exact dictionary with Django.
        fields = {"user_id": str, "code": str, "attempts": int, "sends": int, "sent_at": float, "portal_role": str}
        if type(value) is dict and value.keys() == fields.keys() and all(
            type(value[key]) is expected for key, expected in fields.items()
        ):
            return value
        return None
    if type(value) is float or type(value) is str:
        return value
    if type(value) is list and all(type(item) is str for item in value):
        return value
    return None


_SERVER_BOOT_KEY = "auth:server-boot-id"


def _server_boot_key() -> str:
    return _django_cache_key(_SERVER_BOOT_KEY)


def _session_key(user_id: str, session_id: str) -> str:
    return _django_cache_key(f"auth:session:{user_id}:{session_id}")


def _session_boot_key(user_id: str, session_id: str) -> str:
    return _django_cache_key(f"auth:session-boot:{user_id}:{session_id}")


def _user_sessions_key(user_id: str) -> str:
    return _django_cache_key(f"auth:user-sessions:{user_id}")


def _current_session_key(user_id: str) -> str:
    return _django_cache_key(f"auth:current-session:{user_id}")


def _idle_timeout() -> int:
    return _settings.session_idle_minutes * 60


def _session_list_timeout() -> int:
    return _settings.session_max_hours * 3600 + _idle_timeout()


async def get_server_boot_id() -> str:
    r = get_redis()
    boot_id = _loads(await r.get(_server_boot_key()))
    if not boot_id:
        boot_id = uuid.uuid4().hex
        await r.set(_server_boot_key(), _dumps(boot_id))
    return str(boot_id)


async def rotate_server_boot_id() -> str:
    """Rotate the shared server boot ID so every existing portal session is invalidated."""
    boot_id = uuid.uuid4().hex
    await get_redis().set(_server_boot_key(), _dumps(boot_id))
    return boot_id


async def create_session(user_id: str, session_id: str) -> None:
    uid = str(user_id)
    r = get_redis()
    timeout = _idle_timeout()
    await r.set(_session_key(uid, session_id), _dumps(time.time()), ex=timeout)
    await r.set(_session_boot_key(uid, session_id), _dumps(await get_server_boot_id()), ex=timeout)
    await r.set(_current_session_key(uid), _dumps(session_id), ex=timeout)
    key = _user_sessions_key(uid)
    session_ids: list[str] = _loads(await r.get(key)) or []
    if session_id not in session_ids:
        session_ids.append(session_id)
    await r.set(key, _dumps(session_ids), ex=_session_list_timeout())


async def touch_session(user_id: str | None, session_id: str | None) -> bool:
    """False for revoked, idle-expired, or pre-restart sessions; renews active ones."""
    if not user_id or not session_id:
        return False
    uid = str(user_id)
    r = get_redis()
    key = _session_key(uid, session_id)
    boot_key = _session_boot_key(uid, session_id)
    if _loads(await r.get(_current_session_key(uid))) != session_id:
        return False
    if await r.get(key) is None:
        return False
    current_boot = await get_server_boot_id()
    if _loads(await r.get(boot_key)) != current_boot:
        return False
    timeout = _idle_timeout()
    await r.set(key, _dumps(time.time()), ex=timeout)
    await r.set(boot_key, _dumps(current_boot), ex=timeout)
    await r.set(_current_session_key(uid), _dumps(session_id), ex=timeout)
    return True


async def session_is_active(user_id: str | None, session_id: str | None) -> bool:
    """Read-only liveness check — does NOT renew the TTL (mirrors Django's
    session_is_active, used by refresh-token validation before touch_session renews it)."""
    if not user_id or not session_id:
        return False
    r = get_redis()
    uid = str(user_id)
    current_sid = _loads(await r.get(_current_session_key(uid)))
    if current_sid != session_id or await r.get(_session_key(uid, session_id)) is None:
        return False
    return _loads(await r.get(_session_boot_key(uid, session_id))) == await get_server_boot_id()


async def revoke_session(user_id: str | None, session_id: str | None) -> None:
    if not user_id or not session_id:
        return
    uid = str(user_id)
    r = get_redis()
    await r.delete(_session_key(uid, session_id))
    await r.delete(_session_boot_key(uid, session_id))
    current_key = _current_session_key(uid)
    if _loads(await r.get(current_key)) == session_id:
        await r.delete(current_key)
    key = _user_sessions_key(uid)
    session_ids: list[str] = _loads(await r.get(key)) or []
    if session_id in session_ids:
        session_ids.remove(session_id)
        if session_ids:
            await r.set(key, _dumps(session_ids), ex=_session_list_timeout())
        else:
            await r.delete(key)


async def revoke_user_sessions(user_id: str) -> None:
    uid = str(user_id)
    r = get_redis()
    key = _user_sessions_key(uid)
    await r.delete(_current_session_key(uid))
    session_ids: list[str] = _loads(await r.get(key)) or []
    for session_id in session_ids:
        await r.delete(_session_key(uid, session_id))
        await r.delete(_session_boot_key(uid, session_id))
    await r.delete(key)
