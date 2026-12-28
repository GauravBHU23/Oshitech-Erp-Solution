import unittest

from monitor_delhi import (
    FAILURE_THRESHOLD,
    HEALTHY,
    classify_status,
    initial_state,
    record_observation,
)


class DelhiMonitorTests(unittest.TestCase):
    def test_classifies_peer_and_database_states(self):
        self.assertEqual(classify_status(True, True, True, True), HEALTHY)
        self.assertEqual(classify_status(False, False, False, False), "delhi_unreachable")
        self.assertEqual(classify_status(True, False, False, False), "postgres_unavailable")
        self.assertEqual(classify_status(False, True, True, True), "status_inconsistent")
        self.assertEqual(classify_status(True, True, False, True), "public_site_unhealthy")

    def test_requires_consecutive_failures_and_resets_on_recovery(self):
        state = initial_state()
        for _ in range(FAILURE_THRESHOLD - 1):
            record_observation(state, "delhi_unreachable")
        self.assertEqual(state["consecutive_failures"], FAILURE_THRESHOLD - 1)

        record_observation(state, "delhi_unreachable")
        self.assertEqual(state["consecutive_failures"], FAILURE_THRESHOLD)

        record_observation(state, HEALTHY)
        self.assertEqual(state["consecutive_failures"], 0)
        self.assertIsNone(state["candidate_status"])


if __name__ == "__main__":
    unittest.main()
