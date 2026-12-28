from unittest import TestCase
from web_cluster import routes, target


class WebClusterTests(TestCase):
    def test_scaling(self):
        self.assertEqual(target(3, 2, 0, 2000), 3)
        self.assertEqual(target(3, 3, 0, 2000), 4)
        self.assertEqual(target(4, 3, 0, 2000), 5)
        self.assertEqual(target(5, 3, 0, 2000), 5)
        self.assertEqual(target(4, 4, 0, 1100), 4)
        self.assertEqual(target(4, 0, 89, 2000), 4)
        self.assertEqual(target(4, 0, 90, 2000), 3)
        self.assertEqual(target(3, 0, 90, 2000), 3)
        self.assertEqual(target(3, 0, 15, 900), 2)
        self.assertEqual(target(2, 0, 90, 900), 2)
        self.assertEqual(target(2, 0, 90, 1400), 2)
        self.assertEqual(target(2, 0, 1, 1800), 3)
        self.assertEqual(target(3, 0, 0, 800), 3)

    def test_routes(self):
        cfg = routes({51000, 51001})["http"]
        self.assertNotIn("middlewares", cfg["routers"]["api"])
        self.assertIn("Method(`GET`)", cfg["routers"]["ready"]["rule"])
        pool = cfg["services"]["django"]["loadBalancer"]
        self.assertEqual(len(pool["servers"]), 2)
        self.assertEqual(pool["healthCheck"]["timeout"], "8s")
