"""Settings-only checks. No database, broker or mail connection is opened."""
import os
import runpy
from unittest import TestCase
from unittest.mock import patch

from django.core.exceptions import ImproperlyConfigured


class StagingIsolationTests(TestCase):
    def load(self, url):
        with patch.dict(os.environ, {"STAGING_DATABASE_URL": url}):
            return runpy.run_module("config.settings.staging")

    def test_wrong_target(self):
        for url in ("", "postgresql://localhost/erp", "mysql://localhost/erp_staging",
                    "postgresql://localhost/erp_staging?dbname=erp"):
            with self.subTest(url=url), self.assertRaises(ImproperlyConfigured):
                self.load(url)

    def test_wrong_cache(self):
        with patch.dict(os.environ, {"STAGING_REDIS_CACHE_URL": "redis://localhost:6379/2"}):
            with self.assertRaises(ImproperlyConfigured):
                self.load("postgresql://localhost/erp_staging")

    def test_no_external_delivery(self):
        cfg = self.load("postgresql://localhost/erp_staging")
        self.assertEqual(cfg["DATABASES"]["default"]["NAME"], "erp_staging")
        self.assertEqual(cfg["CELERY_BROKER_URL"], "memory://")
        self.assertEqual(cfg["CELERY_RESULT_BACKEND"], "cache+memory://")
        self.assertFalse(cfg["CELERY_BEAT_SCHEDULE"])
        self.assertIn("dummy", cfg["EMAIL_BACKEND"])
        self.assertEqual(cfg["MEDIA_ROOT"].name, "media-staging")
        self.assertFalse(cfg["CASHFREE_APP_ID"] or cfg["RAZORPAY_KEY_ID"])
