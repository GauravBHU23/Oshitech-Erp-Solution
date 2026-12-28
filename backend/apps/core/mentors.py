"""Mentors for the public About page — separate from teachers, managed by the Super Admin only."""
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny, BasePermission
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.serializers import validate_profile_photo_file
from apps.core.audit import log_action
from apps.core.roles import Role
from apps.core.throttles import AtomicScopedRateThrottle

from .models import Mentor

CONTENT_TYPES = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif", "webp": "image/webp"}


def mentor_photo_url(mentor):
    if not mentor.photo:
        return None
    return f"/api/v1/mentors/{mentor.pk}/photo/?v={int(mentor.updated_at.timestamp())}"


class IsSuperAdmin(BasePermission):
    def has_permission(self, request, view):
        return bool(request.user and request.user.is_authenticated and request.user.role == Role.SUPER_ADMIN)


class MentorSerializer(serializers.ModelSerializer):
    photo = serializers.FileField(required=False, allow_null=True, write_only=True)
    remove_photo = serializers.BooleanField(required=False, default=False, write_only=True)
    is_published = serializers.BooleanField(required=False, default=True)
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = Mentor
        fields = ["id", "name", "designation", "organization", "domain", "experience_years", "bio", "linkedin_url",
                  "display_order", "is_published", "photo", "remove_photo", "photo_url", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_photo_url(self, obj):
        return mentor_photo_url(obj)

    def validate_name(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("Enter the mentor's name.")
        return value

    def validate_photo(self, value):
        return validate_profile_photo_file(value) if value else value

    def validate_experience_years(self, value):
        if value > 70:
            raise serializers.ValidationError("Enter experience in years (0–70).")
        return value

    def _apply_photo(self, instance, photo, remove):
        if photo:
            if instance.photo:
                instance.photo.delete(save=False)
            instance.photo = photo
        elif remove and instance.photo:
            instance.photo.delete(save=False)
            instance.photo = ""

    def create(self, validated_data):
        photo = validated_data.pop("photo", None)
        validated_data.pop("remove_photo", None)
        mentor = Mentor(**validated_data)
        self._apply_photo(mentor, photo, False)
        mentor.save()
        return mentor

    def update(self, instance, validated_data):
        photo = validated_data.pop("photo", None)
        remove = validated_data.pop("remove_photo", False)
        for key, value in validated_data.items():
            setattr(instance, key, value)
        self._apply_photo(instance, photo, remove)
        instance.save()
        return instance


class MentorAdminViewSet(viewsets.ModelViewSet):
    """Super Admin: add, edit, hide and delete mentors."""

    serializer_class = MentorSerializer
    permission_classes = [IsSuperAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    pagination_class = None
    queryset = Mentor.objects.all()

    def perform_create(self, serializer):
        mentor = serializer.save()
        log_action(self.request, "mentor_created", mentor, {"name": mentor.name})

    def perform_update(self, serializer):
        mentor = serializer.save()
        log_action(self.request, "mentor_updated", mentor, {"name": mentor.name, "published": mentor.is_published})

    def perform_destroy(self, instance):
        log_action(self.request, "mentor_deleted", instance, {"name": instance.name})
        if instance.photo:
            instance.photo.delete(save=False)
        instance.delete()


class PublicMentorListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        fields = ["id", "name", "designation", "organization", "domain", "experience_years", "bio", "linkedin_url"]
        rows = []
        for mentor in Mentor.objects.filter(is_published=True):
            row = {field: getattr(mentor, field) for field in fields}
            row["id"] = str(mentor.pk)
            row["photo_url"] = mentor_photo_url(mentor)
            rows.append(row)
        return Response({"results": rows})


class PublicMentorPhotoView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AtomicScopedRateThrottle]
    throttle_scope = "public_media"

    def get(self, request, mentor_id):
        mentor = get_object_or_404(Mentor, pk=mentor_id, is_published=True)
        if not mentor.photo:
            return Response(status=404)
        extension = mentor.photo.name.rsplit(".", 1)[-1].lower()
        response = FileResponse(mentor.photo.open("rb"), content_type=CONTENT_TYPES.get(extension, "application/octet-stream"))
        response["Cache-Control"] = "public, max-age=86400"
        return response
