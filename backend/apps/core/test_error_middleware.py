import json

from django.core.exceptions import ValidationError
from django.db import IntegrityError, OperationalError
from django.db.models import ProtectedError
from django.http import HttpResponse
from django.test import RequestFactory, SimpleTestCase

from apps.core.error_middleware import RequestIdMiddleware


class RequestIdMiddlewareTests(SimpleTestCase):
    def setUp(self):
        self.middleware = RequestIdMiddleware(lambda request: HttpResponse("ok"))
        self.factory = RequestFactory()

    def call(self, path="/api/v1/x/"):
        request = self.factory.get(path)
        self.middleware(request)
        return request

    def test_every_response_gets_a_reference_header(self):
        request = self.factory.get("/api/v1/x/")
        response = self.middleware(request)
        self.assertRegex(response["X-Request-ID"], r"^[0-9A-F]{8}$")
        self.assertEqual(response["X-Request-ID"], request.request_id)

    def test_unhandled_error_becomes_json_with_reference(self):
        request = self.call()
        with self.assertLogs("oshitech.errors", level="ERROR") as logs:
            response = self.middleware.process_exception(request, ValueError("boom"))
        body = json.loads(response.content)
        self.assertEqual(response.status_code, 500)
        self.assertEqual(body["code"], "server_error")
        self.assertEqual(body["reference"], request.request_id)
        self.assertIn(f"ref={request.request_id}", logs.output[0])

    def test_database_down_is_503_busy_with_retry_after(self):
        request = self.call()
        with self.assertLogs("oshitech.errors", level="ERROR"):
            response = self.middleware.process_exception(request, OperationalError("connection is closed"))
        self.assertEqual(response.status_code, 503)
        self.assertEqual(response["Retry-After"], "5")
        self.assertEqual(json.loads(response.content)["code"], "service_busy")

    def test_protected_and_duplicate_are_409(self):
        request = self.call()
        response = self.middleware.process_exception(request, ProtectedError("linked", set()))
        self.assertEqual((response.status_code, json.loads(response.content)["code"]), (409, "protected"))
        response = self.middleware.process_exception(request, IntegrityError("dup"))
        self.assertEqual((response.status_code, json.loads(response.content)["code"]), (409, "conflict"))

    def test_non_api_paths_are_left_to_django(self):
        request = self.call("/admin/")
        self.assertIsNone(self.middleware.process_exception(request, ValueError("boom")))

    def test_invalid_id_is_400_not_500(self):
        request = self.call()
        response = self.middleware.process_exception(request, ValidationError("“abc” is not a valid UUID."))
        self.assertEqual(response.status_code, 400)
        self.assertIn("not a valid UUID", json.loads(response.content)["detail"])
