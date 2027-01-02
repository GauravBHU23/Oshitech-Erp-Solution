import unittest
from unittest.mock import patch

from app.core.security import sessions


class _FakeRedis:
    def __init__(self):
        self.data = {}

    async def get(self, key):
        return self.data.get(key)

    async def set(self, key, value, ex=None, nx=False):
        if nx and key in self.data:
            return False
        self.data[key] = value
        return True

    async def delete(self, key):
        self.data.pop(key, None)


class FastApiServerBootSessionTests(unittest.IsolatedAsyncioTestCase):
    async def test_rotating_boot_id_invalidates_existing_sessions(self):
        fake = _FakeRedis()
        with patch.object(sessions, "get_redis", return_value=fake):
            first_boot = await sessions.get_server_boot_id()
            await sessions.create_session("user-1", "sid-1")
            self.assertTrue(await sessions.session_is_active("user-1", "sid-1"))
            self.assertTrue(await sessions.touch_session("user-1", "sid-1"))

            second_boot = await sessions.rotate_server_boot_id()
            self.assertNotEqual(first_boot, second_boot)
            self.assertIn("oshitech:1:auth:server-boot-id", fake.data)
            self.assertFalse(await sessions.session_is_active("user-1", "sid-1"))
            self.assertFalse(await sessions.touch_session("user-1", "sid-1"))

            await sessions.create_session("user-1", "sid-2")
            self.assertTrue(await sessions.session_is_active("user-1", "sid-2"))


if __name__ == "__main__":
    unittest.main()
