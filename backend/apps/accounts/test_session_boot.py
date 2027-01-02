from django.core.cache import cache
from django.test import SimpleTestCase

from apps.accounts.sessions import (
    create_session,
    get_server_boot_id,
    revoke_session,
    rotate_server_boot_id,
    session_is_active,
    touch_session,
)


class ServerBootSessionTests(SimpleTestCase):
    def setUp(self):
        cache.clear()

    def test_rotating_boot_id_invalidates_existing_sessions(self):
        first_boot = get_server_boot_id()
        create_session("user-1", "sid-1")
        self.assertTrue(session_is_active("user-1", "sid-1"))
        self.assertTrue(touch_session("user-1", "sid-1"))

        second_boot = rotate_server_boot_id()
        self.assertNotEqual(first_boot, second_boot)
        self.assertFalse(session_is_active("user-1", "sid-1"))
        self.assertFalse(touch_session("user-1", "sid-1"))

        # Fresh login after restart works under the new boot ID
        create_session("user-1", "sid-2")
        self.assertTrue(session_is_active("user-1", "sid-2"))
        revoke_session("user-1", "sid-2")
        self.assertFalse(session_is_active("user-1", "sid-2"))
