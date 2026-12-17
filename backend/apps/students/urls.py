from django.urls import path
from rest_framework.routers import DefaultRouter

from .views import IDCardViewSet, StudentViewSet, verify_id_card
from .lifecycle import StudentLifecycleView
from .parent_portal import ParentPortalView, ParentStudentLinkCollectionView, ParentStudentLinkDetailView

router = DefaultRouter()
router.register("students", StudentViewSet, basename="student")
router.register("id-cards", IDCardViewSet, basename="id-card")
urlpatterns = [
    path("students/<uuid:student_id>/records/", StudentLifecycleView.as_view(), name="student-records"),
    path("students/<uuid:student_id>/records/<str:operation>/", StudentLifecycleView.as_view(), name="student-records-action"),
    path("id-cards/verify/<str:code>/", verify_id_card, name="verify-id-card"),
    path("parent-portal/", ParentPortalView.as_view(), name="parent-portal"),
    path("parent-links/", ParentStudentLinkCollectionView.as_view(), name="parent-links"),
    path("parent-links/<uuid:link_id>/", ParentStudentLinkDetailView.as_view(), name="parent-link-detail"),
    *router.urls,
]
