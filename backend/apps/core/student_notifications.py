from django.db import transaction
from django.utils import timezone
from rest_framework.exceptions import PermissionDenied, ValidationError
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.models import StudentParentNotification
from apps.core.roles import Role


class StudentParentNotificationsView(APIView):
    permission_classes = [IsAuthenticated]

    def _queryset(self, user):
        if user.role not in (Role.STUDENT, Role.PARENT):
            raise PermissionDenied("Notifications are available to student and parent accounts.")
        if not user.school_id:
            return StudentParentNotification.objects.none()
        return StudentParentNotification.objects.filter(user=user, school_id=user.school_id)

    def get(self, request):
        queryset = self._queryset(request.user)
        rows = queryset.order_by("-created_at")[:100]
        items = [{
            "key": row.event_key,
            "kind": row.kind,
            "title": row.title,
            "body": row.body,
            "created_at": row.created_at.isoformat(),
            "href": row.href,
            "is_read": row.read_at is not None,
        } for row in rows]
        return Response({
            "items": items,
            "unread_count": queryset.filter(read_at__isnull=True).count(),
        })

    @transaction.atomic
    def post(self, request):
        queryset = self._queryset(request.user)
        keys = request.data.get("keys")
        if not isinstance(keys, list) or len(keys) > 100 or any(not isinstance(key, str) for key in keys):
            raise ValidationError({"keys": "Provide up to 100 notification keys."})
        updated = queryset.filter(event_key__in=set(keys), read_at__isnull=True).update(read_at=timezone.now())
        return Response({"marked_read": updated})
