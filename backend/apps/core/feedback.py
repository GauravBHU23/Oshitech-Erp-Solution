"""Public website feedback → testimonials. Anyone can post (captcha + rate limit);
published entries are listed publicly; the Super Admin can hide or delete them."""
import uuid

from django.db.models import Avg, Count
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.core.audit import log_action
from apps.core.mentors import IsSuperAdmin
from apps.core.throttles import AtomicScopedRateThrottle
from apps.core.audit import get_client_ip
from apps.accounts.serializers import validate_profile_photo_file

from .models import WebsiteFeedback

PUBLIC_LIMIT = 60


class WebsiteFeedbackThrottle(AtomicScopedRateThrottle):
    scope = "website_feedback"


class PublicListThrottle(AtomicScopedRateThrottle):
    scope = "public_site_overview"


class WebsiteFeedbackCreateSerializer(serializers.ModelSerializer):
    photo = serializers.ImageField(required=False, allow_null=True, write_only=True)

    class Meta:
        model = WebsiteFeedback
        fields = ["name", "designation", "rating", "message", "photo"]

    def validate_name(self, value):
        value = " ".join(value.split())
        if len(value) < 2:
            raise serializers.ValidationError("Enter your name.")
        return value

    def validate_designation(self, value):
        return " ".join(value.split())

    def validate_rating(self, value):
        if value < 1 or value > 5:
            raise serializers.ValidationError("Choose a rating from 1 to 5 stars.")
        return value

    def validate_message(self, value):
        value = value.strip()
        if len(value) < 10:
            raise serializers.ValidationError("Write at least 10 characters.")
        return value

    def validate_photo(self, value):
        if not value:
            return value
        value = validate_profile_photo_file(value)
        header = value.read(12)
        value.seek(0)
        extension = ".jpg" if header.startswith(b"\xff\xd8\xff") else ".png" if header.startswith(b"\x89PNG\r\n\x1a\n") else ".gif" if header.startswith((b"GIF87a", b"GIF89a")) else ".webp"
        value.name = f"{uuid.uuid4().hex}{extension}"
        return value


class WebsiteFeedbackAdminSerializer(serializers.ModelSerializer):
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = WebsiteFeedback
        fields = ["id", "name", "designation", "rating", "message", "photo_url", "is_published", "created_at"]
        read_only_fields = ["id", "name", "designation", "rating", "message", "created_at"]

    def get_photo_url(self, obj):
        return f"/api/v1/website-feedback/{obj.pk}/photo/?v={int(obj.updated_at.timestamp())}" if obj.photo else None


def public_row(item):
    return {"id": str(item.pk), "name": item.name, "designation": item.designation,
            "rating": item.rating, "message": item.message,
            "photo_url": f"/api/v1/website-feedback/{item.pk}/photo/?v={int(item.updated_at.timestamp())}" if item.photo else None,
            "created_at": item.created_at}


class PublicWebsiteFeedbackView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    parser_classes = [MultiPartParser, FormParser, JSONParser]

    def get_throttles(self):
        return [WebsiteFeedbackThrottle()] if self.request.method == "POST" else [PublicListThrottle()]

    def get(self, request):
        published = WebsiteFeedback.objects.filter(is_published=True)
        summary = published.aggregate(count=Count("id"), average=Avg("rating"))
        return Response({
            "count": summary["count"],
            "average": round(summary["average"], 1) if summary["average"] else None,
            "results": [public_row(item) for item in published[:PUBLIC_LIMIT]],
        })

    def post(self, request):
        if not request.user.is_authenticated:
            from apps.stre import security as captcha_security

            captcha_security.check_captcha_and_turnstile(
                request.data.get("captcha_id"), request.data.get("captcha"),
                request.data.get("turnstile_token"), get_client_ip(request),
            )
        serializer = WebsiteFeedbackCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        item = serializer.save(is_published=True)
        return Response(public_row(item), status=201)


class WebsiteFeedbackAdminViewSet(viewsets.ModelViewSet):
    """Super Admin: review all feedback, hide/show it, or delete spam."""

    serializer_class = WebsiteFeedbackAdminSerializer
    permission_classes = [IsSuperAdmin]
    http_method_names = ["get", "patch", "delete", "head", "options"]
    pagination_class = None
    queryset = WebsiteFeedback.objects.all()

    def perform_update(self, serializer):
        item = serializer.save()
        log_action(self.request, "website_feedback_updated", item, {"published": item.is_published})

    def perform_destroy(self, instance):
        log_action(self.request, "website_feedback_deleted", instance, {"name": instance.name, "rating": instance.rating})
        if instance.photo:
            instance.photo.delete(save=False)
        instance.delete()


class PublicWebsiteFeedbackPhotoView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [PublicListThrottle]

    def get(self, request, feedback_id):
        item = get_object_or_404(WebsiteFeedback, pk=feedback_id, is_published=True)
        if not item.photo:
            return Response(status=404)
        extension = item.photo.name.rsplit(".", 1)[-1].lower()
        content_types = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif", "webp": "image/webp"}
        response = FileResponse(item.photo.open("rb"), content_type=content_types.get(extension, "application/octet-stream"))
        response["Cache-Control"] = "public, max-age=86400"
        response["X-Content-Type-Options"] = "nosniff"
        return response
