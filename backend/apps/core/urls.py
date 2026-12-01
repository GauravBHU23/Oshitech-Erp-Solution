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
)
from .student_notifications import StudentParentNotificationsView

router = DefaultRouter()
router.register("audit-logs", AuditLogViewSet, basename="audit-log")
urlpatterns = [
    path("admin-email/", AdminEmailView.as_view(), name="admin-email"),
    path("site-visitors/", SiteVisitorView.as_view(), name="site-visitors"),
    path("notifications/", StudentParentNotificationsView.as_view(), name="student-parent-notifications"),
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
    *router.urls,
]
