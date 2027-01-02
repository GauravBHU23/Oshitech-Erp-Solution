"""Server-side state for revocable, idle-expiring, single-current-session JWTs.
All sessions also bind to a shared Redis `auth:server-boot-id` token that is
rotated whenever the server starts or stops, forcing every portal to log in
again after a restart (while remaining consistent across multiple workers)."""
import time
import uuid

from django.conf import settings
from django.core.cache import cache

_SERVER_BOOT_KEY = "auth:server-boot-id"


def _session_key(user_id, session_id):
    return f"auth:session:{user_id}:{session_id}"


def _session_boot_key(user_id, session_id):
    return f"auth:session-boot:{user_id}:{session_id}"


def _user_sessions_key(user_id):
    return f"auth:user-sessions:{user_id}"


def _current_session_key(user_id):
    return f"auth:current-session:{user_id}"


def _idle_timeout():
    return settings.SESSION_IDLE_MINUTES * 60


def _session_list_timeout():
    return settings.SESSION_MAX_HOURS * 3600 + _idle_timeout()


def get_server_boot_id():
    boot_id = cache.get(_SERVER_BOOT_KEY)
    if not boot_id:
        boot_id = uuid.uuid4().hex
        cache.set(_SERVER_BOOT_KEY, boot_id, timeout=None)
    return str(boot_id)


def rotate_server_boot_id():
    """Rotate the shared server boot ID so every existing portal session is invalidated."""
    boot_id = uuid.uuid4().hex
    cache.set(_SERVER_BOOT_KEY, boot_id, timeout=None)
    return boot_id


def create_session(user_id, session_id):
    """Register the latest sid; every older sid stops authenticating immediately."""
    uid = str(user_id)
    timeout = _idle_timeout()
    cache.set(_session_key(uid, session_id), time.time(), timeout=timeout)
    cache.set(_session_boot_key(uid, session_id), get_server_boot_id(), timeout=timeout)
    cache.set(_current_session_key(uid), session_id, timeout=timeout)
    key = _user_sessions_key(uid)
    session_ids = cache.get(key, [])
    if session_id not in session_ids:
        session_ids.append(session_id)
    cache.set(key, session_ids, timeout=_session_list_timeout())


def touch_session(user_id, session_id):
    """Return false for revoked, idle-expired, or pre-restart sessions; renew active ones."""
    if not user_id or not session_id:
        return False
    uid = str(user_id)
    key = _session_key(uid, session_id)
    boot_key = _session_boot_key(uid, session_id)
    current_key = _current_session_key(uid)
    if cache.get(current_key) != session_id or cache.get(key) is None:
        return False
    current_boot = get_server_boot_id()
    if cache.get(boot_key) != current_boot:
        return False
    timeout = _idle_timeout()
    cache.set(key, time.time(), timeout=timeout)
    cache.set(boot_key, current_boot, timeout=timeout)
    cache.set(current_key, session_id, timeout=timeout)
    return True


def session_is_active(user_id, session_id):
    if not user_id or not session_id:
        return False
    uid = str(user_id)
    return (
        cache.get(_current_session_key(uid)) == session_id
        and cache.get(_session_key(uid, session_id)) is not None
        and cache.get(_session_boot_key(uid, session_id)) == get_server_boot_id()
    )


def revoke_session(user_id, session_id):
    if not user_id or not session_id:
        return
    uid = str(user_id)
    cache.delete(_session_key(uid, session_id))
    cache.delete(_session_boot_key(uid, session_id))
    current_key = _current_session_key(uid)
    if cache.get(current_key) == session_id:
        cache.delete(current_key)
    key = _user_sessions_key(uid)
    session_ids = cache.get(key, [])
    if session_id in session_ids:
        session_ids.remove(session_id)
        if session_ids:
            cache.set(key, session_ids, timeout=_session_list_timeout())
        else:
            cache.delete(key)


def revoke_user_sessions(user_id):
    uid = str(user_id)
    key = _user_sessions_key(uid)
    cache.delete(_current_session_key(uid))
    for session_id in cache.get(key, []):
        cache.delete(_session_key(uid, session_id))
        cache.delete(_session_boot_key(uid, session_id))
    cache.delete(key)
