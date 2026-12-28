from django.urls import path
from rest_framework.routers import DefaultRouter

from . import views
from .fee_checkout_views import FeeCashfreeWebhookView, FeePhonePeWebhookView, StartFeeCheckoutView, VerifyFeeCheckoutView

router = DefaultRouter()
router.register("notices", views.NoticeViewSet, basename="notice")
router.register("timetable", views.TimetableViewSet, basename="timetable")
router.register("homework", views.HomeworkViewSet, basename="homework")
router.register("leave-requests", views.LeaveRequestViewSet, basename="leave-request")
router.register("fee-structures", views.FeeStructureViewSet, basename="fee-structure")
router.register("fee-invoices", views.FeeInvoiceViewSet, basename="fee-invoice")
router.register("fee-payments", views.FeePaymentViewSet, basename="fee-payment")
router.register("library-books", views.LibraryBookViewSet, basename="library-book")
router.register("library-loans", views.LibraryLoanViewSet, basename="library-loan")
router.register("parent-teacher-appointments", views.ParentTeacherAppointmentViewSet, basename="parent-teacher-appointment")
router.register("transport-vehicles", views.TransportVehicleViewSet, basename="transport-vehicle")
router.register("transport-routes", views.TransportRouteViewSet, basename="transport-route")
router.register("transport-stops", views.TransportStopViewSet, basename="transport-stop")
router.register("transport-assignments", views.StudentTransportAssignmentViewSet, basename="transport-assignment")
router.register("inventory-items", views.InventoryItemViewSet, basename="inventory-item")
router.register("inventory-transactions", views.InventoryTransactionViewSet, basename="inventory-transaction")
router.register("salary-structures", views.SalaryStructureViewSet, basename="salary-structure")
router.register("payroll-runs", views.PayrollRunViewSet, basename="payroll-run")
router.register("payslips", views.PayslipViewSet, basename="payslip")
urlpatterns = [
    path("public-notices/", views.PublicNoticesView.as_view(), name="public-notices"),
    path("notice-files/<uuid:notice_id>/", views.NoticeFileView.as_view(), name="notice-file"),
    path("fee-invoices/<uuid:invoice_id>/checkout/", StartFeeCheckoutView.as_view(), name="fee-checkout-start"),
    path("fee-checkouts/<uuid:checkout_id>/verify/", VerifyFeeCheckoutView.as_view(), name="fee-checkout-verify"),
    path("fee-checkouts/cashfree-webhook/", FeeCashfreeWebhookView.as_view(), name="fee-cashfree-webhook"),
    path("fee-checkouts/phonepe-webhook/", FeePhonePeWebhookView.as_view(), name="fee-phonepe-webhook"),
    *router.urls,
]
