"""Public Web Team page — people who build and run the website. Managed by the Super Admin."""
from django.http import FileResponse
from django.shortcuts import get_object_or_404
from rest_framework import serializers, viewsets
from rest_framework.parsers import FormParser, JSONParser, MultiPartParser
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView

from apps.accounts.serializers import validate_profile_photo_file
from apps.core.audit import log_action
from apps.core.throttles import AtomicScopedRateThrottle

from .mentors import CONTENT_TYPES, IsSuperAdmin
from .models import WebTeamMember

PUBLIC_FIELDS = ["name", "role", "group", "organization", "skills", "email", "linkedin_url", "github_url", "portfolio_url"]


def member_photo_url(member):
    if not member.photo:
        return None
    return f"/api/v1/web-team/{member.pk}/photo/?v={int(member.updated_at.timestamp())}"


class WebTeamMemberSerializer(serializers.ModelSerializer):
    photo = serializers.FileField(required=False, allow_null=True, write_only=True)
    remove_photo = serializers.BooleanField(required=False, default=False, write_only=True)
    is_published = serializers.BooleanField(required=False, default=True)
    photo_url = serializers.SerializerMethodField()

    class Meta:
        model = WebTeamMember
        fields = ["id", *PUBLIC_FIELDS, "display_order", "is_published", "photo", "remove_photo", "photo_url", "created_at", "updated_at"]
        read_only_fields = ["id", "created_at", "updated_at"]

    def get_photo_url(self, obj):
        return member_photo_url(obj)

    def validate_name(self, value):
        value = value.strip()
        if len(value) < 2:
            raise serializers.ValidationError("Enter the member's name.")
        return value

    def validate_photo(self, value):
        return validate_profile_photo_file(value) if value else value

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
        member = WebTeamMember(**validated_data)
        self._apply_photo(member, photo, False)
        member.save()
        return member

    def update(self, instance, validated_data):
        photo = validated_data.pop("photo", None)
        remove = validated_data.pop("remove_photo", False)
        for key, value in validated_data.items():
            setattr(instance, key, value)
        self._apply_photo(instance, photo, remove)
        instance.save()
        return instance


class WebTeamAdminViewSet(viewsets.ModelViewSet):
    """Super Admin: add, edit, hide and delete web team members."""

    serializer_class = WebTeamMemberSerializer
    permission_classes = [IsSuperAdmin]
    parser_classes = [MultiPartParser, FormParser, JSONParser]
    pagination_class = None
    queryset = WebTeamMember.objects.all()

    def perform_create(self, serializer):
        member = serializer.save()
        log_action(self.request, "web_team_member_created", member, {"name": member.name})

    def perform_update(self, serializer):
        member = serializer.save()
        log_action(self.request, "web_team_member_updated", member, {"name": member.name, "published": member.is_published})

    def perform_destroy(self, instance):
        log_action(self.request, "web_team_member_deleted", instance, {"name": instance.name})
        if instance.photo:
            instance.photo.delete(save=False)
        instance.delete()


class PublicWebTeamListView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []

    def get(self, request):
        rows = []
        for member in WebTeamMember.objects.filter(is_published=True):
            row = {field: getattr(member, field) for field in PUBLIC_FIELDS}
            row["id"] = str(member.pk)
            row["photo_url"] = member_photo_url(member)
            rows.append(row)
        return Response({"results": rows})


class PublicWebTeamPhotoView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AtomicScopedRateThrottle]
    throttle_scope = "public_media"

    def get(self, request, member_id):
        member = get_object_or_404(WebTeamMember, pk=member_id, is_published=True)
        if not member.photo:
            return Response(status=404)
        extension = member.photo.name.rsplit(".", 1)[-1].lower()
        response = FileResponse(member.photo.open("rb"), content_type=CONTENT_TYPES.get(extension, "application/octet-stream"))
        response["Cache-Control"] = "public, max-age=86400"
        return response
