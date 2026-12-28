from unittest import IsolatedAsyncioTestCase
from unittest.mock import AsyncMock, MagicMock, patch

from fastapi import HTTPException

from app.core.security.rate_limit import shared_school_limit


class SchoolLimits(IsolatedAsyncioTestCase):
    async def test_independent_budgets(self):
        counts = {}

        async def increment(script, n, key, seconds):
            counts[key] = counts.get(key, 0) + 1
            return counts[key]

        request = MagicMock()
        request.client.host = "192.0.2.1"
        request.json = AsyncMock(return_value={"token": "first"})
        save = shared_school_limit("stre_exam", "token", 1, 3)
        submit = shared_school_limit("stre_submit", "token", 1, 3)
        with patch("app.core.security.rate_limit.get_redis") as redis:
            redis.return_value.eval = increment
            await save(request)
            with self.assertRaises(HTTPException) as exc:
                await save(request)
            self.assertEqual(exc.exception.status_code, 429)
            await submit(request)
            request.json.return_value = {"token": "second"}
            await save(request)
            request.json.return_value = {"token": "third"}
            with self.assertRaises(HTTPException) as exc:
                await save(request)
            self.assertEqual(exc.exception.status_code, 429)
