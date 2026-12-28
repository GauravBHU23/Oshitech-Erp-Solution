from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import (
    AdminEmailView,
    AdminOverviewView,
    AuditLogViewSet,
    PublicSiteOverviewView,
    SiteVisitorView,
    SupportRequestMessagesView,
    SupportRequestCollectionView,
    SupportRequestDetailView,
    PublicSupportRequestTrackingView,
    WebsiteLiveChatMessagesView,
    WebsiteLiveChatMessageDetailView,
    WebsiteLiveChatCloseView,
    WebsiteLiveChatReopenView,
    WebsiteLiveChatStartView,
    CommunicationHubView,
    CommunicationReadView,
    SecurityEventsView,
    SecurityAlertsView,
    SecurityAlertAcknowledgeView,
    ScheduledReportViewSet,
)
from .student_notifications import StudentParentNotificationsView
from .mentors import MentorAdminViewSet, PublicMentorListView, PublicMentorPhotoView
from .webteam import PublicWebTeamListView, PublicWebTeamPhotoView, WebTeamAdminViewSet
from .feedback import PublicWebsiteFeedbackPhotoView, PublicWebsiteFeedbackView, WebsiteFeedbackAdminViewSet

router = DefaultRouter()
router.register("audit-logs", AuditLogViewSet, basename="audit-log")
router.register("manage/mentors", MentorAdminViewSet, basename="mentor-admin")
router.register("manage/web-team", WebTeamAdminViewSet, basename="web-team-admin")
router.register("manage/website-feedback", WebsiteFeedbackAdminViewSet, basename="website-feedback-admin")
router.register("scheduled-reports", ScheduledReportViewSet, basename="scheduled-report")
urlpatterns = [
    path("admin-email/", AdminEmailView.as_view(), name="admin-email"),
    path("site-visitors/", SiteVisitorView.as_view(), name="site-visitors"),
    path("notifications/", StudentParentNotificationsView.as_view(), name="student-parent-notifications"),
    path("communication/", CommunicationHubView.as_view(), name="communication-hub"),
    path("communication/<uuid:message_id>/read/", CommunicationReadView.as_view(), name="communication-read"),
    path("mentors/", PublicMentorListView.as_view(), name="public-mentors"),
    path("web-team/", PublicWebTeamListView.as_view(), name="public-web-team"),
    path("web-team/<uuid:member_id>/photo/", PublicWebTeamPhotoView.as_view(), name="public-web-team-photo"),
    path("website-feedback/", PublicWebsiteFeedbackView.as_view(), name="public-website-feedback"),
    path("website-feedback/<uuid:feedback_id>/photo/", PublicWebsiteFeedbackPhotoView.as_view(), name="public-website-feedback-photo"),
    path("mentors/<uuid:mentor_id>/photo/", PublicMentorPhotoView.as_view(), name="public-mentor-photo"),
    path("public-overview/", PublicSiteOverviewView.as_view(), name="public-overview"),
    path("live-chat/", WebsiteLiveChatStartView.as_view(), name="live-chat-start"),
    path("live-chat/<uuid:request_id>/messages/", WebsiteLiveChatMessagesView.as_view(), name="live-chat-messages"),
    path("live-chat/<uuid:request_id>/messages/<str:message_id>/", WebsiteLiveChatMessageDetailView.as_view(), name="live-chat-message-detail"),
    path("live-chat/<uuid:request_id>/close/", WebsiteLiveChatCloseView.as_view(), name="live-chat-close"),
    path("live-chat/<uuid:request_id>/reopen/", WebsiteLiveChatReopenView.as_view(), name="live-chat-reopen"),
    path("support-requests/", SupportRequestCollectionView.as_view(), name="support-requests"),
    path("support-requests/<uuid:request_id>/track/", PublicSupportRequestTrackingView.as_view(), name="support-request-track"),
    path("support-requests/<uuid:request_id>/messages/", SupportRequestMessagesView.as_view(), name="support-request-messages"),
    path("support-requests/<uuid:request_id>/", SupportRequestDetailView.as_view(), name="support-request-detail"),
    path("admin-overview/", AdminOverviewView.as_view(), name="admin-overview"),
    path("security-events/", SecurityEventsView.as_view(), name="security-events"),
    path("security-events/alerts/", SecurityAlertsView.as_view(), name="security-alerts"),
    path("security-events/alerts/<str:fingerprint>/acknowledge/", SecurityAlertAcknowledgeView.as_view(), name="security-alert-acknowledge"),
    *router.urls,
]
