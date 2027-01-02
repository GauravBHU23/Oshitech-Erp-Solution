from django.urls import path
from rest_framework.routers import DefaultRouter

from . import candidate_auth, results, views

router = DefaultRouter()
router.register("admin/exams", views.StreExamViewSet, basename="stre-exam")
router.register("admin/exam-slots", views.StreExamSlotViewSet, basename="stre-exam-slot")
router.register("admin/questions", views.StreQuestionAdminViewSet, basename="stre-question")
router.register("admin/subjects", views.StreSubjectViewSet, basename="stre-subject")
router.register("admin/registrations", views.StreRegistrationAdminViewSet, basename="stre-registration")
router.register("admin/email-logs", views.StreEmailLogViewSet, basename="stre-email-log")
router.register("admin/feedback", views.StreFeedbackAdminViewSet, basename="stre-feedback")
router.register("admin/support", views.StreSupportAdminViewSet, basename="stre-support")
router.register("admin/notices", views.StreNoticeAdminViewSet, basename="stre-notice")

urlpatterns = [
    path("public/", views.PublicInfoView.as_view()),
    path("notices/", views.StrePublicNoticesView.as_view()),
    path("notice-files/<uuid:notice_id>/", views.StreNoticeFileView.as_view()),
    path("support/", views.StreSupportCreateView.as_view()),
    path("register/", views.RegisterView.as_view()),
    path("otp/send/", views.StreOtpSendView.as_view()),
    path("otp/verify/", views.StreOtpVerifyView.as_view()),
    path("captcha/", views.StreCaptchaView.as_view()),
    path("status/", views.StatusView.as_view()),
    path("pay/order/", views.PayOrderView.as_view()),
    path("pay/verify/", views.PayVerifyView.as_view()),
    path("pay/manual/", views.PayManualView.as_view()),
    path("pay/failed/", views.PayFailedView.as_view()),
    path("pay/cashfree-webhook/", views.CashfreeWebhookView.as_view()),
    path("pay/phonepe-webhook/", views.PhonePeWebhookView.as_view()),
    path("admit-card/download/", views.AdmitCardDownloadView.as_view()),
    path("admit-card/", views.AdmitCardView.as_view()),
    path("registration/download/", views.RegistrationDownloadView.as_view()),
    path("receipt/download/", views.ReceiptDownloadView.as_view()),
    path("question-paper/download/", views.QuestionPaperDownloadView.as_view()),
    path("files/<str:token>/<str:kind>/", views.CandidateFileView.as_view()),
    path("verify/<str:roll_no>/", views.VerifyRollView.as_view()),
    path("result/", results.PublicResultView.as_view()),
    path("result/objection/", results.ResultObjectionView.as_view()),
    path("admin/results/regrade/", results.ResultRegradeView.as_view()),
    path("certificate/verify/<str:code>/", results.CertificateVerifyView.as_view()),
    path("admin/results/", results.ResultListView.as_view()),
    path("admin/results/save/", results.ResultSaveView.as_view()),
    path("admin/results/upload/", results.ResultUploadView.as_view()),
    path("admin/results/template/", results.ResultTemplateView.as_view()),
    path("admin/results/publish/", results.ResultPublishView.as_view()),
    path("admin/results/export/", results.ResultExportView.as_view()),
    path("admin/results/<uuid:registration_id>/", results.ResultDeleteView.as_view()),
    path("admin/dashboard/", views.StreDashboardView.as_view()),
    path("admin/email/", views.StreEmailStatusView.as_view()),
    path("admin/bulk-email/", views.StreBulkEmailView.as_view()),
    path("admin/online-monitor/", views.StreOnlineMonitorView.as_view()),
    path("admin/online-monitor/<uuid:registration_id>/resolve/", views.StreOnlineIssueResolveView.as_view()),
    path("admin/online-monitor/<uuid:registration_id>/answers/", views.StreOnlineAnswerSheetView.as_view()),
    path("admin/online-monitor/<uuid:registration_id>/reset/", views.StreOnlineAttemptResetView.as_view()),
    path("admin/online-monitor/<uuid:registration_id>/extend/", views.StreOnlineAttemptExtendView.as_view()),
    path("exam/ping/", views.ExamHeartbeatView.as_view()),
    path("exam/report-issue/", views.ExamIssueReportView.as_view()),
    path("exam/candidate/", views.ExamCandidateProfileView.as_view()),
    path("exam/system-check/", views.ExamSystemCheckView.as_view()),
    path("exam/snapshot/", views.ExamSnapshotUploadView.as_view()),
    path("exam/warning/", views.ExamWarningView.as_view()),
    path("exam/start/", views.ExamSessionStartView.as_view()),
    path("exam/state/", views.ExamSessionStateView.as_view()),
    path("exam/answer/", views.ExamAnswerSaveView.as_view()),
    path("exam/advance-section/", views.ExamAdvanceSectionView.as_view()),
    path("exam/submit/", views.ExamSubmitView.as_view()),
    path("exam/feedback/", views.ExamFeedbackView.as_view()),
    path("candidate/login/", candidate_auth.StreCandidateLoginView.as_view()),
    path("candidate/logout/", candidate_auth.StreCandidateLogoutView.as_view()),
    path("candidate/me/", candidate_auth.StreCandidateMeView.as_view()),
    path("candidate/photo/", candidate_auth.StreCandidatePhotoView.as_view()),
    path("candidate/recovery-otp/", candidate_auth.StreRecoveryOtpSendView.as_view()),
    path("candidate/forgot-registration-no/", candidate_auth.StreForgotRegNoView.as_view()),
    *router.urls,
]
