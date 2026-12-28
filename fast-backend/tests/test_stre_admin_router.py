"""Tests for app/stre/admin_router.py (Phase 3: STRE admin portal)."""
import unittest


class RouteRegistrationTests(unittest.TestCase):
    """Sanity check that every admin endpoint from Django's apps/stre/views.py
    admin surface (StreExamViewSet, StreSubjectViewSet, StreExamSlotViewSet,
    StreQuestionAdminViewSet, StreRegistrationAdminViewSet, StreDashboardView,
    StreEmailStatusView, StreBulkEmailView, StreEmailLogViewSet, StreSupportAdminViewSet,
    StreNoticeAdminViewSet) is wired."""

    def test_expected_paths_are_registered(self):
        from app.stre.admin_router import router

        paths = {r.path for r in router.routes}
        expected = {
            "/admin/exams/", "/admin/exams/{exam_id}/",
            "/admin/subjects/", "/admin/subjects/{subject_id}/",
            "/admin/exam-slots/", "/admin/exam-slots/{slot_id}/",
            "/admin/questions/", "/admin/questions/{question_id}/",
            "/admin/questions/import-template/", "/admin/questions/import/",
            "/admin/registrations/", "/admin/registrations/attendance/", "/admin/registrations/attendance/pdf/", "/admin/registrations/{reg_id}/",
            "/admin/online-monitor/", "/admin/online-monitor/{reg_id}/resolve/", "/admin/online-monitor/{reg_id}/answers/", "/admin/online-monitor/{reg_id}/reset/", "/admin/online-monitor/{reg_id}/extend/",
            "/admin/registrations/{reg_id}/attendance/",
            "/admin/registrations/{reg_id}/snapshots/",
            "/admin/registrations/{reg_id}/snapshots/{snapshot_id}/",
            "/admin/registrations/{reg_id}/mark-paid/", "/admin/registrations/{reg_id}/change-mode/", "/admin/registrations/{reg_id}/check-payment/",
            "/admin/registrations/sync-payments/", "/admin/registrations/{reg_id}/cancel/",
            "/admin/registrations/{reg_id}/issue-admit-card/", "/admin/registrations/{reg_id}/send-admit-card/",
            "/admin/registrations/generate-admit-cards/", "/admin/registrations/send-pending-admit-cards/",
            "/admin/registrations/bulk-set-login/", "/admin/exams/{exam_id}/clear-data/",
            "/admin/registrations/{reg_id}/file/{kind}/", "/admin/registrations/stats/", "/admin/registrations/export/", "/admin/registrations/payments/",
            "/admin/dashboard/", "/admin/email/", "/admin/bulk-email/",
            "/admin/email-logs/", "/admin/email-logs/summary/", "/admin/email-logs/{log_id}/",
            "/admin/email-logs/{log_id}/resend/", "/admin/email-logs/resend-failed/",
            "/admin/support/", "/admin/support/{ticket_id}/", "/admin/support/counts/",
            "/admin/notices/", "/admin/notices/{notice_id}/",
        }
        self.assertEqual(paths, expected)

    def test_mounted_under_stre_prefix_in_app(self):
        from app.main import app
        from app.stre.admin_router import router as stre_admin_router

        from tests.route_paths import route_paths
        paths = set(route_paths(app))
        self.assertIn("/api/v1/stre/admin/questions/", paths)
        self.assertIn("/api/v1/stre/admin/online-monitor/", paths)

    def test_no_literal_path_is_shadowed_by_a_parameterized_route(self):
        """Regression test for the exact bug class found in the campus app's
        fee_checkout_router: a literal sub-path (e.g. /registrations/stats/)
        mounted after a parameterized path with the same method+segment-count
        (e.g. /registrations/{reg_id}/) would otherwise be swallowed."""
        from fastapi import FastAPI
        from fastapi.testclient import TestClient

        from app.stre.admin_router import router

        app = FastAPI()
        app.include_router(router, prefix="/api/v1/stre")
        client = TestClient(app)

        literal_requests = [
            ("POST", "/api/v1/stre/admin/registrations/sync-payments/"),
            ("POST", "/api/v1/stre/admin/registrations/generate-admit-cards/"),
            ("POST", "/api/v1/stre/admin/registrations/send-pending-admit-cards/"),
            ("GET", "/api/v1/stre/admin/registrations/stats/"),
            ("GET", "/api/v1/stre/admin/registrations/attendance/"),
            ("GET", "/api/v1/stre/admin/registrations/attendance/pdf/?exam=5a71c4c1-8d5f-4ae1-90cf-0ee98c04a422"),
            ("GET", "/api/v1/stre/admin/registrations/export/"),
            ("GET", "/api/v1/stre/admin/support/counts/"),
        ]
        for method, path in literal_requests:
            response = client.request(method, path)
            # 401 (no auth) proves the literal route was matched; 422 would mean
            # Starlette tried to parse the literal segment as a {reg_id} UUID instead.
            self.assertEqual(response.status_code, 401, f"{method} {path} returned {response.status_code}, expected 401 (shadowed by a parameterized route?)")


if __name__ == "__main__":
    unittest.main()
