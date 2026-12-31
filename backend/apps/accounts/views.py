from apps.core.protected import protected_delete_message
from django.conf import settings
from django.core.cache import cache
import uuid
from django.http import FileResponse, Http404
from .certificates import certificate_path
from django.core.files.base import ContentFile
from django.shortcuts import get_object_or_404
from django.contrib.auth import authenticate
from django.contrib.auth.hashers import check_password
from django.contrib.auth import password_validation
from django.core.exceptions import ValidationError as DjangoValidationError
from django.views.decorators.csrf import ensure_csrf_cookie
from django.utils.decorators import method_decorator
from rest_framework import parsers, status
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny, IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from rest_framework.decorators import action
from rest_framework import viewsets
from rest_framework.exceptions import PermissionDenied, ValidationError
from django.db import IntegrityError, transaction
from django.db.models import Count, ProtectedError, Q
from django.utils import timezone
from django.contrib.auth import get_user_model
from rest_framework_simplejwt.exceptions import TokenError
from rest_framework_simplejwt.serializers import TokenRefreshSerializer
from rest_framework_simplejwt.tokens import AccessToken, RefreshToken
from rest_framework_simplejwt.token_blacklist.models import BlacklistedToken, OutstandingToken

from apps.academics.models import Course
from apps.core.audit import get_client_ip, log_action, record_security_event
from apps.core.models import SecurityEvent
from apps.core.permissions import RoleAccess
from apps.core.roles import ADMIN_ONLY, Role
from apps.core.throttles import SharedNetworkThrottle, AtomicAnonRateThrottle, AtomicScopedRateThrottle
from apps.schools.models import School
from apps.students.models import ParentStudentLink, Student
from apps.students.serializers import StudentSerializer
from apps.teachers.models import Teacher
from apps.teachers.serializers import TeacherSerializer
from apps.stre import security as captcha_security

from .authentication import enforce_csrf
from .admin_login_otp import record_signin as record_admin_signin, requires_email_otp, serialize_record as serialize_login_record, start_challenge as start_admin_email_otp
from .sessions import create_session, revoke_session, revoke_user_sessions, session_is_active, touch_session
from .models import User, RegistrationRequest
from .admin_mfa import verify_admin_factor
from .email_verification import REGISTRATION_EMAIL_TOKEN_SALT
from .serializers import LoginSerializer, PasswordChangeSerializer, UserSerializer, AccountDirectorySerializer, CreateTeacherProfileSerializer, SelfProfileUpdateSerializer, RegistrationRequestCreateSerializer, RegistrationRequestReadSerializer, validate_profile_photo_file

User = get_user_model()


class LoginRateThrottle(SharedNetworkThrottle):
    scope = "login"


class LogoutRateThrottle(AtomicAnonRateThrottle):
    scope = "logout"


class RegistrationOtpSendThrottle(SharedNetworkThrottle):
    scope = "registration_otp_send"
    network_rate = "60/hour"


class RegistrationOtpVerifyThrottle(SharedNetworkThrottle):
    scope = "registration_otp_verify"


def _set_cookies(response, access, refresh=None):
    common = dict(
        httponly=True,
        secure=settings.AUTH_COOKIE_SECURE,
        samesite=settings.AUTH_COOKIE_SAMESITE,
        domain=settings.AUTH_COOKIE_DOMAIN,
    )
    response.set_cookie(
        settings.AUTH_COOKIE_ACCESS, access, max_age=15 * 60, path="/", **common
    )
    if refresh:
        response.set_cookie(
            settings.AUTH_COOKIE_REFRESH,
            refresh,
            max_age=settings.SESSION_IDLE_MINUTES * 60,
            path=settings.AUTH_REFRESH_COOKIE_PATH,
            **common,
        )
    # Clear pre-hardening names so old browser cookies cannot shadow auth state.
    response.delete_cookie("access_token", path="/", domain=settings.AUTH_COOKIE_DOMAIN)
    response.delete_cookie("refresh_token", path=settings.AUTH_REFRESH_COOKIE_PATH, domain=settings.AUTH_COOKIE_DOMAIN)


def _is_mobile_client(request):
    """The mobile app can't rely on browser-managed httpOnly cookies across
    requests the way the website does, so it reads tokens from the JSON body
    instead (and sends them back as a Bearer header — CookieJWTAuthentication
    already accepts that). Gated on this header so the website's response body
    is unchanged."""
    return request.META.get("HTTP_X_CLIENT") == "mobile"


def _session_info(refresh=None):
    info = {"idle_minutes": settings.SESSION_IDLE_MINUTES, "max_hours": settings.SESSION_MAX_HOURS}
    if refresh is not None and refresh.get("auth_time"):
        info["expires_at"] = int(refresh["auth_time"]) + settings.SESSION_MAX_HOURS * 3600
    return info


def _new_session(user):
    """Login: refresh token me login ka samay (12 ghante ki pakki seema ke liye)."""
    import time

    refresh = RefreshToken.for_user(user)
    refresh["auth_time"] = int(time.time())
    refresh["sid"] = uuid.uuid4().hex
    return refresh


def _issue_session(user):
    refresh = _new_session(user)
    create_session(user.pk, refresh["sid"])
    return refresh


def _clear_cookies(response):
    response.delete_cookie(settings.AUTH_COOKIE_ACCESS, path="/", domain=settings.AUTH_COOKIE_DOMAIN)
    response.delete_cookie(
        settings.AUTH_COOKIE_REFRESH,
        path=settings.AUTH_REFRESH_COOKIE_PATH,
        domain=settings.AUTH_COOKIE_DOMAIN,
    )
    response.delete_cookie("access_token", path="/", domain=settings.AUTH_COOKIE_DOMAIN)
    response.delete_cookie("refresh_token", path=settings.AUTH_REFRESH_COOKIE_PATH, domain=settings.AUTH_COOKIE_DOMAIN)


def _validate_password(password, user, field_name):
    try:
        password_validation.validate_password(password, user)
    except DjangoValidationError as exc:
        raise ValidationError({field_name: exc.messages}) from exc


def _next_student_roll_no(school_id, class_level):
    used = set()
    for value in Student.objects.filter(
        school_id=school_id,
        class_level=class_level,
    ).values_list("roll_no", flat=True):
        value = str(value).strip()
        if value.isdecimal() and int(value) > 0:
            used.add(int(value))
    number = 1
    while number in used:
        number += 1
    return str(number)


def _revoke_user_refresh_tokens(user):
    revoke_user_sessions(user.pk)
    # Only live, unrevoked refresh tokens can still authorize a session.
    tokens = OutstandingToken.objects.filter(
        user=user, expires_at__gt=timezone.now(), blacklistedtoken__isnull=True,
    ).values_list("pk", flat=True)
    BlacklistedToken.objects.bulk_create(
        [BlacklistedToken(token_id=pk) for pk in tokens],
        ignore_conflicts=True,
    )


@method_decorator(ensure_csrf_cookie, name="dispatch")
class CsrfView(APIView):
    """Frontend pehle isko call kare taaki csrftoken cookie set ho jaye."""

    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AtomicScopedRateThrottle]
    throttle_scope = "csrf_bootstrap"

    def get(self, request):
        return Response({"detail": "CSRF cookie set."})


class LoginView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [LoginRateThrottle]

    def post(self, request):
        enforce_csrf(request)
        s = LoginSerializer(data=request.data)
        s.is_valid(raise_exception=True)
        # Captcha + Turnstile verification runs before looking up the account or checking
        # the password, so every login attempt follows the same challenge.
        captcha_security.check_captcha_and_turnstile(
            s.validated_data["captcha_id"], s.validated_data["captcha"],
            s.validated_data["turnstile_token"], get_client_ip(request),
        )
        email = s.validated_data["email"].lower()
        password = s.validated_data["password"]
        portal_role = s.validated_data.get("portal_role")

        existing = User.objects.filter(email=email).select_related("school").first()
        if portal_role and (existing is None or existing.role != portal_role):
            # Unknown email and other-portal account get the same reply (never names the other portal).
            from .password_reset import no_account_message
            record_security_event(request, SecurityEvent.Kind.LOGIN_FAILURE, email=email, user=existing, details={"reason": "portal_role_mismatch" if existing else "unknown_email"})
            return Response({"detail": no_account_message(portal_role)}, status=status.HTTP_401_UNAUTHORIZED)
        if existing and existing.is_locked:
            record_security_event(request, SecurityEvent.Kind.ACCOUNT_LOCKED, email=email, user=existing, details={"reason": "already_locked"})
            return Response(
                {"detail": "This account is temporarily locked. Please try again later."},
                status=status.HTTP_423_LOCKED,
            )

        user = authenticate(request, email=email, password=password)
        if user is None:
            if existing:
                if not existing.is_active and check_password(password, existing.password):
                    if existing.role == Role.STUDENT and Student.objects.filter(user=existing, is_active=False).exists():
                        return Response(
                            {"detail": "Your registration is approved. The school must assign your classroom and activate your profile before you can sign in."},
                            status=status.HTTP_403_FORBIDDEN,
                        )
                    if existing.role == Role.TEACHER and Teacher.objects.filter(user=existing, is_active=False).exists():
                        return Response(
                            {"detail": "Your registration is approved. The school must assign your classes and activate your profile before you can sign in."},
                            status=status.HTTP_403_FORBIDDEN,
                        )
                    return Response(
                        {"detail": "Portal login is disabled. Contact your school administrator."},
                        status=status.HTTP_403_FORBIDDEN,
                    )
                existing.register_failed_login()
                record_security_event(request, SecurityEvent.Kind.LOGIN_FAILURE, email=email, user=existing, details={"reason": "invalid_credentials"})
                if existing.is_locked:
                    record_security_event(request, SecurityEvent.Kind.ACCOUNT_LOCKED, email=email, user=existing, details={"reason": "failed_login_threshold"})
            else:
                pending = RegistrationRequest.objects.filter(
                    email__iexact=email,
                    status=RegistrationRequest.Status.PENDING,
                ).only("password_hash", "role").first()
                if (
                    pending
                    and pending.password_hash
                    and check_password(password, pending.password_hash)
                ):
                    if portal_role and pending.role != portal_role:
                        return Response({"detail": "Invalid email or password."}, status=status.HTTP_401_UNAUTHORIZED)
                    return Response(
                        {"detail": "Your registration is waiting for school admin approval. You can sign in after your school approves it."},
                        status=status.HTTP_403_FORBIDDEN,
                    )
            if not existing:
                record_security_event(request, SecurityEvent.Kind.LOGIN_FAILURE, email=email, details={"reason": "unknown_account"})
            # Same message: attacker ko pata na chale ki email exist karta hai ya nahi
            return Response({"detail": "Invalid email or password."}, status=status.HTTP_401_UNAUTHORIZED)

        if user.school_id and not user.school.is_active:
            return Response({"detail": "This school account is inactive."}, status=status.HTTP_403_FORBIDDEN)

        if not verify_admin_factor(user, s.validated_data.get("authenticator_code", "")):
            user.register_failed_login()
            record_security_event(request, SecurityEvent.Kind.MFA_FAILURE, email=email, user=user, details={"reason": "invalid_mfa"})
            if user.is_locked:
                record_security_event(request, SecurityEvent.Kind.ACCOUNT_LOCKED, email=email, user=user, details={"reason": "mfa_failure_threshold"})
            return Response({"detail": "Enter a valid authenticator or recovery code.", "code": "admin_mfa_required"}, status=status.HTTP_400_BAD_REQUEST)

        if requires_email_otp(user):
            # Admin portal: password is right, now the emailed code is the second step.
            return start_admin_email_otp(request, user)
        user.reset_failed_logins()
        return complete_login(request, user)


def complete_login(request, user):
    """Issue the session after every check has passed (password, authenticator, email OTP)."""
    # Ek account, ek hi active session: naya login hote hi purane saare (kisi bhi
    # device/browser ke) sessions revoke ho jaate hain.
    _revoke_user_refresh_tokens(user)
    refresh = _issue_session(user)
    body = {"user": UserSerializer(user).data, "session": _session_info(refresh)}
    if requires_email_otp(user):
        _record, previous = record_admin_signin(request, user)
        body["last_sign_in"] = serialize_login_record(previous)
    access = str(refresh.access_token)
    if _is_mobile_client(request):
        body["tokens"] = {"access": access, "refresh": str(refresh)}
    response = Response(body)
    _set_cookies(response, access, str(refresh))
    return response


class LoginCaptchaView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AtomicScopedRateThrottle]
    throttle_scope = "login_captcha"

    def get(self, request):
        captcha, svg = captcha_security.new_captcha()
        return Response({"id": str(captcha.pk), "svg": svg})


class RefreshView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AtomicScopedRateThrottle]
    throttle_scope = "session_refresh"

    def post(self, request):
        enforce_csrf(request)
        token = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH)
        if not token and _is_mobile_client(request) and isinstance(request.data, dict):
            token = request.data.get("refresh")
        if not token:
            return Response({"detail": "No refresh token."}, status=status.HTTP_401_UNAUTHORIZED)
        import time

        try:
            current = RefreshToken(token)
        except TokenError:
            response = Response({"detail": "Your session has expired. Please sign in again."}, status=status.HTTP_401_UNAUTHORIZED)
            _clear_cookies(response)
            return response
        auth_time = current.get("auth_time")
        if not auth_time or time.time() - int(auth_time) > settings.SESSION_MAX_HOURS * 3600:
            try:
                current.blacklist()
            except TokenError:
                pass
            response = Response({"detail": "Your session has ended. Please sign in again."}, status=status.HTTP_401_UNAUTHORIZED)
            _clear_cookies(response)
            return response
        if not session_is_active(current.get("user_id"), current.get("sid")):
            response = Response({"detail": "Your session has expired. Please sign in again."}, status=status.HTTP_401_UNAUTHORIZED)
            _clear_cookies(response)
            return response
        refresh_lock = f"auth:refresh-lock:{current.get('jti', '')}"
        if not current.get("jti") or not cache.add(refresh_lock, "1", timeout=60):
            return Response({"detail": "This refresh token is already being used. Please retry shortly."}, status=status.HTTP_409_CONFLICT)
        user = User.objects.select_related("school").filter(pk=current.get("user_id")).first()
        if user is None or not user.is_active or (user.school_id and not user.school.is_active):
            if user is not None:
                _revoke_user_refresh_tokens(user)
            else:
                revoke_session(current.get("user_id"), current.get("sid"))
            response = Response({"detail": "Your account is no longer active. Please contact your administrator."}, status=status.HTTP_401_UNAUTHORIZED)
            _clear_cookies(response)
            return response
        ser = TokenRefreshSerializer(data={"refresh": token})
        try:
            ser.is_valid(raise_exception=True)
        except TokenError:
            response = Response({"detail": "Invalid token."}, status=status.HTTP_401_UNAUTHORIZED)
            _clear_cookies(response)
            return response
        data = ser.validated_data
        touch_session(current.get("user_id"), current.get("sid"))
        body = {"detail": "refreshed", "session": _session_info(current)}
        new_refresh = data.get("refresh")
        if _is_mobile_client(request):
            body["tokens"] = {"access": data["access"], "refresh": new_refresh or token}
        response = Response(body)
        _set_cookies(response, data["access"], new_refresh)
        return response


class LogoutView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [LogoutRateThrottle]

    def post(self, request):
        enforce_csrf(request)
        token = request.COOKIES.get(settings.AUTH_COOKIE_REFRESH)
        if not token and _is_mobile_client(request) and isinstance(request.data, dict):
            token = request.data.get("refresh")
        if token:
            try:
                refresh = RefreshToken(token)
                refresh.blacklist()
                revoke_session(refresh.get("user_id"), refresh.get("sid"))
            except TokenError:
                pass
        access = request.COOKIES.get(settings.AUTH_COOKIE_ACCESS)
        if access:
            try:
                access_token = AccessToken(access)
                revoke_session(access_token.get("user_id"), access_token.get("sid"))
            except TokenError:
                pass
        response = Response({"detail": "Logged out."})
        _clear_cookies(response)
        return response


class PasswordChangeView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = PasswordChangeSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        user = request.user
        current_password = serializer.validated_data["current_password"]
        new_password = serializer.validated_data["new_password"]

        if not user.check_password(current_password):
            raise ValidationError({"current_password": "Current password is incorrect."})
        if user.check_password(new_password):
            raise ValidationError({"new_password": "Choose a password different from your current password."})
        _validate_password(new_password, user, "new_password")

        with transaction.atomic():
            user.set_password(new_password)
            user.save(update_fields=["password"])
            _revoke_user_refresh_tokens(user)
            refresh = _issue_session(user)
            log_action(request, "account_password_changed", user, {"role": user.role})

        response = Response({"detail": "Password updated. Other signed-in sessions have been revoked."})
        _set_cookies(response, str(refresh.access_token), str(refresh))
        return response


class MeView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        data = UserSerializer(request.user).data
        data["session"] = _session_info()
        return Response(data)


class AccountDirectoryView(APIView):
    permission_classes = [IsAuthenticated, RoleAccess]

    def get_allowed_roles(self, request):
        return ADMIN_ONLY

    def get(self, request):
        queryset = User.objects.select_related("school", "student_profile__classroom__course", "student_profile__classroom__academic_year", "teacher_profile").prefetch_related("teacher_profile__assignments__classroom__course", "teacher_profile__assignments__classroom__academic_year", "teacher_profile__assignments__subject").order_by("role", "first_name", "last_name", "email")
        if request.user.role != Role.SUPER_ADMIN:
            queryset = queryset.filter(school_id=request.user.school_id)
        role_counts = dict(queryset.order_by().values("role").annotate(total=Count("id")).values_list("role", "total"))
        search = request.query_params.get("search", "").strip()
        role = request.query_params.get("role", "").strip()
        if search:
            queryset = queryset.filter(Q(email__icontains=search) | Q(first_name__icontains=search) | Q(last_name__icontains=search) | Q(phone__icontains=search))
        if role in Role.values:
            queryset = queryset.filter(role=role)
        paginator = PageNumberPagination()
        paginator.page_size = 100
        page = paginator.paginate_queryset(queryset, request, view=self)
        response = paginator.get_paginated_response(AccountDirectorySerializer(page, many=True).data)
        response.data["role_counts"] = role_counts
        return response




class AccountManagementView(APIView):
    permission_classes = [IsAuthenticated, RoleAccess]

    def get_allowed_roles(self, request):
        return ADMIN_ONLY

    def get_target(self, request, user_id):
        queryset = User.objects.select_related("school")
        if request.user.role != Role.SUPER_ADMIN:
            queryset = queryset.filter(school_id=request.user.school_id)
        target = get_object_or_404(queryset, pk=user_id)
        if target.role == Role.SUPER_ADMIN and request.user.role != Role.SUPER_ADMIN:
            raise PermissionDenied("Only a platform Super Admin can manage this account.")
        if target.pk == request.user.pk:
            raise PermissionDenied("You cannot block or delete your own account.")
        return target

    def patch(self, request, user_id):
        target = self.get_target(request, user_id)
        common_fields = {"email", "first_name", "last_name", "phone"}
        profile_fields = {
            Role.STUDENT: {"admission_no", "roll_no", "class_level", "classroom", "date_of_birth", "gender", "father_name", "mother_name", "guardian_phone", "blood_group", "address", "is_active"},
            Role.TEACHER: {"employee_id", "phone", "qualification", "joining_date", "is_public", "is_active"},
        }.get(target.role, set())
        allowed_fields = common_fields | profile_fields | {"profile_photo"}
        unknown = set(request.data.keys()) - allowed_fields
        if unknown:
            raise ValidationError({field: "This field cannot be changed here." for field in sorted(unknown)})
        if "email" in request.data:
            email = str(request.data["email"]).strip().lower()
            if User.objects.filter(email__iexact=email).exclude(pk=target.pk).exists():
                raise ValidationError({"email": "An account with this email already exists."})
        clean_phone = ""
        if "phone" in request.data:
            # Kuch bhi save karne se pehle phone check karo (aadha update na ho)
            from apps.core.validators import normalize_mobile
            from rest_framework import serializers as drf_serializers
            try:
                clean_phone = normalize_mobile(str(request.data["phone"]))
            except drf_serializers.ValidationError as exc:
                raise ValidationError({"phone": exc.detail}) from exc

        profile = None
        profile_serializer_class = None
        if target.role == Role.STUDENT:
            profile = Student.objects.filter(user=target).first()
            profile_serializer_class = StudentSerializer
        elif target.role == Role.TEACHER:
            profile = Teacher.objects.filter(user=target).first()
            profile_serializer_class = TeacherSerializer

        if profile and profile_serializer_class:
            profile_data = {key: value for key, value in request.data.items() if key in (common_fields | profile_fields)}
            serializer = profile_serializer_class(profile, data=profile_data, partial=True, context={"request": request})
            serializer.is_valid(raise_exception=True)
            serializer.save()
        else:
            for field in ("email", "first_name", "last_name"):
                if field in request.data:
                    setattr(target, field, str(request.data[field]).strip())
            target.save()

        if "phone" in request.data:
            target.phone = clean_phone
            target.save(update_fields=["phone"])
            if target.role == Role.TEACHER and profile:
                profile.phone = target.phone
                profile.save(update_fields=["phone", "updated_at"])
        if "profile_photo" in request.data:
            photo = validate_profile_photo_file(request.data["profile_photo"])
            old_photo = target.profile_photo
            target.profile_photo = photo
            target.save(update_fields=["profile_photo"])
            if old_photo:
                old_photo.delete(save=False)
        log_action(request, "account_updated", target, {"fields": sorted(request.data.keys())})
        return Response(AccountDirectorySerializer(target).data)

    def delete(self, request, user_id):
        target = self.get_target(request, user_id)
        if target.role == Role.SCHOOL_ADMIN and request.user.role != Role.SUPER_ADMIN:
            raise PermissionDenied("Only a platform Super Admin can delete a school administrator account.")
        try:
            target.delete()
        except ProtectedError as exc:
            raise ValidationError({"detail": protected_delete_message(exc.protected_objects, "This account")
                                   + " Block the account instead to remove its portal access."})
        log_action(request, "account_deleted", target, {"role": target.role, "email": target.email})
        return Response(status=status.HTTP_204_NO_CONTENT)


class AccountManagementActionView(APIView):
    permission_classes = [IsAuthenticated, RoleAccess]

    def get_allowed_roles(self, request):
        return ADMIN_ONLY

    def post(self, request, user_id, action_name):
        manager = AccountManagementView()
        target = manager.get_target(request, user_id)
        if action_name == "create-teacher-profile":
            if target.role != Role.TEACHER:
                raise ValidationError({"role": "Only teacher accounts can have a teacher profile."})
            if not target.school_id:
                raise ValidationError({"school": "Link this account to a school before creating its teacher profile."})
            if Teacher.objects.filter(user=target).exists():
                raise ValidationError({"detail": "This account already has a teacher profile."})
            serializer = CreateTeacherProfileSerializer(
                data=request.data,
                context={"school_id": target.school_id},
            )
            serializer.is_valid(raise_exception=True)
            with transaction.atomic():
                profile = Teacher.objects.create(
                    user=target,
                    school=target.school,
                    phone=target.phone,
                    is_active=False,
                    **serializer.validated_data,
                )
                log_action(request, "teacher_profile_created", profile)
            return Response(AccountDirectorySerializer(target).data, status=status.HTTP_201_CREATED)
        if action_name in {"block", "unblock"}:
            if target.role == Role.SCHOOL_ADMIN and request.user.role != Role.SUPER_ADMIN:
                raise PermissionDenied("Only a platform Super Admin can change a school administrator's account status.")
            blocked = action_name == "block"
            if not blocked and target.role == Role.STUDENT and Student.objects.filter(user=target, withdrawal__isnull=False).exists():
                raise ValidationError("Portal access cannot be restored from this screen after withdrawal.")
            if target.is_active == (not blocked):
                return Response({"detail": "The account is already in this status."})
            target.is_active = not blocked
            target.save(update_fields=["is_active"])
            log_action(request, "account_blocked" if blocked else "account_unblocked", target, {"role": target.role})
            return Response({"detail": "Portal access blocked." if blocked else "Portal access restored."})
        if action_name == "reset-password":
            if target.role == Role.SCHOOL_ADMIN and request.user.role != Role.SUPER_ADMIN:
                raise PermissionDenied("Only a platform Super Admin can reset a school administrator's password.")
            password = request.data.get("password", "")
            if not password:
                raise ValidationError({"password": "A temporary password is required."})
            _validate_password(password, target, "password")
            with transaction.atomic():
                target.set_password(password)
                target.save(update_fields=["password"])
                _revoke_user_refresh_tokens(target)
                log_action(request, "account_password_reset", target, {"role": target.role})
            return Response({"detail": "Password reset. Share the temporary password securely."})
        raise ValidationError({"action": "Invalid account action."})


class ProfileView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [parsers.JSONParser, parsers.MultiPartParser, parsers.FormParser]

    def _data(self, user):
        data = UserSerializer(user).data
        teacher = Teacher.objects.filter(user=user).first() if user.role == Role.TEACHER else None
        data["qualification"] = teacher.qualification if teacher else ""
        data["experience"] = teacher.get_experience_display() if teacher and teacher.experience else ""
        data["is_public"] = teacher.is_public if teacher else False
        return data

    def get(self, request):
        return Response(self._data(request.user))

    def patch(self, request):
        serializer = SelfProfileUpdateSerializer(data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        values = serializer.validated_data
        user = request.user
        old_photo = user.profile_photo
        for field in ("first_name", "last_name", "phone"):
            if field in values:
                setattr(user, field, values[field])
        if "profile_photo" in values:
            user.profile_photo = values["profile_photo"]
        user.save()
        if "profile_photo" in values and old_photo:
            old_photo.delete(save=False)
        if user.role == Role.TEACHER:
            teacher = Teacher.objects.filter(user=user).first()
            if teacher:
                if "phone" in values:
                    teacher.phone = values["phone"]
                if "qualification" in values:
                    teacher.qualification = values["qualification"]
                if "is_public" in values:
                    teacher.is_public = values["is_public"]
                teacher.save()
        log_action(request, "profile_updated", user, {"fields": sorted(values.keys())})
        return Response(self._data(user))


class NotificationPreferencesView(APIView):
    """Per-user family alert preference; provider delivery remains opt-in."""
    permission_classes = [IsAuthenticated]

    def get(self, request):
        return Response({"family_alert_channel": request.user.family_alert_channel})

    def patch(self, request):
        channel = str(request.data.get("family_alert_channel", "")).lower().strip()
        allowed = {choice[0] for choice in User.FamilyAlertChannel.choices}
        if channel not in allowed:
            raise ValidationError({"family_alert_channel": "Choose off, sms or whatsapp."})
        request.user.family_alert_channel = channel
        request.user.save(update_fields=["family_alert_channel"])
        log_action(request, "notification_preferences_updated", request.user, {"family_alert_channel": channel})
        return Response({"family_alert_channel": channel})


class ProfilePhotoView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, user_id):
        user = get_object_or_404(User.objects.select_related("school"), pk=user_id)
        is_owner = request.user.pk == user.pk
        is_super_admin = request.user.role == Role.SUPER_ADMIN
        is_school_admin = request.user.role == Role.SCHOOL_ADMIN and request.user.school_id == user.school_id
        is_exam_controller = request.user.role == Role.EXAM_CONTROLLER and request.user.school_id == user.school_id
        is_linked_parent = (
            request.user.role == Role.PARENT
            and user.role == Role.STUDENT
            and request.user.school_id == user.school_id
            and ParentStudentLink.objects.filter(
                parent=request.user, student__user=user, school_id=request.user.school_id,
                student__is_active=True, is_active=True,
            ).exists()
        )
        is_teacher_of_student = (
            request.user.role == Role.TEACHER
            and request.user.school_id == user.school_id
            and user.role == Role.STUDENT
            and Student.objects.filter(user=user).filter(
                Q(classroom__class_teacher__user=request.user) | Q(classroom__assignments__teacher__user=request.user)
            ).exists()
        )
        if not user.profile_photo or not (is_owner or is_super_admin or is_school_admin or is_exam_controller or is_teacher_of_student or is_linked_parent):
            return Response(status=status.HTTP_404_NOT_FOUND)
        extension = user.profile_photo.name.rsplit(".", 1)[-1].lower()
        content_type = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif", "webp": "image/webp"}.get(extension, "application/octet-stream")
        return FileResponse(user.profile_photo.open("rb"), content_type=content_type)


class RegistrationPhotoView(APIView):
    permission_classes = [IsAuthenticated, RoleAccess]

    def get_allowed_roles(self, request):
        return ADMIN_ONLY

    def get(self, request, registration_id):
        application = get_object_or_404(RegistrationRequest, pk=registration_id)
        if request.user.role != Role.SUPER_ADMIN and request.user.school_id != application.school_id:
            raise PermissionDenied("You do not have permission to view this application photo.")
        if not application.profile_photo:
            return Response(status=status.HTTP_404_NOT_FOUND)
        extension = application.profile_photo.name.rsplit(".", 1)[-1].lower()
        content_type = {"jpg": "image/jpeg", "jpeg": "image/jpeg", "png": "image/png", "gif": "image/gif", "webp": "image/webp"}.get(extension, "application/octet-stream")
        return FileResponse(application.profile_photo.open("rb"), content_type=content_type)




def find_or_create_school(name, request):
    """Link to an existing active school with the same name (ignoring case/commas), else create it."""
    import re
    import secrets

    def norm(text):
        return " ".join(re.split(r"[^a-z0-9]+", (text or "").lower())).strip()

    wanted = norm(name)
    for school in School.objects.filter(is_active=True).only("id", "name"):
        if norm(school.name) == wanted:
            return school
    for _ in range(20):
        code = f"SCH{secrets.randbelow(900000) + 100000}"
        if not School.objects.filter(code__iexact=code).exists():
            break
    school = School.objects.create(name=name[:200], code=code)
    log_action(request, "school_created_from_registration", school, {"name": school.name, "code": school.code})
    return school

def rank_schools(rows, query):
    """Forgiving school search: word by word, ignoring commas and small spelling slips.

    "Banaras Hindu University Varanasi Uttar Prdesh" still finds
    "Banaras Hindu University Varanasi, Uttar Pardesh".
    """
    import re
    from difflib import SequenceMatcher

    def words(text):
        return [w for w in re.split(r"[^a-z0-9]+", (text or "").lower()) if w]

    wanted = [w for w in words(query) if len(w) >= 2] or words(query)
    if not wanted:
        return rows
    scored = []
    for row in rows:
        have = words(f"{row['name']} {row.get('city') or ''} {row.get('code') or ''}")
        joined = " ".join(have)
        initials = "".join(h[0] for h in words(row["name"]))
        score = 0.0
        for w in wanted:
            if any(h.startswith(w) or w in h for h in have) or (len(w) >= 2 and w in initials):
                score += 1
            elif len(w) >= 4 and any(SequenceMatcher(None, w, h).ratio() >= 0.75 for h in have):
                score += 0.8
        if " ".join(wanted) in joined:
            score += 1
        # keep schools that match at least half the typed words (min one)
        if score >= max(0.8, len(wanted) / 2):
            scored.append((score, row))
    scored.sort(key=lambda item: (-item[0], item[1]["name"]))
    return [row for _, row in scored]

class RegistrationOptionsView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AtomicScopedRateThrottle]
    throttle_scope = "registration_options"

    def get(self, request):
        code = request.query_params.get("school_code", "").strip()
        by_name = request.query_params.get("role") in ("teacher", "student")
        if by_name and not request.query_params.get("school_id"):
            schools = School.objects.filter(is_active=True)
            query = request.query_params.get("q", "").strip()[:100]
            rows = list(schools.order_by("name").values("id", "name", "city", "code"))
            if query:
                rows = rank_schools(rows, query)
            return Response({"schools": [{"id": r["id"], "name": r["name"], "city": r["city"]} for r in rows[:100]]})
        if by_name:
            from rest_framework.fields import UUIDField
            school_id = UUIDField().run_validation(request.query_params.get("school_id"))
            school = School.objects.filter(pk=school_id, is_active=True).first()
        else:
            school = School.objects.filter(code__iexact=code, is_active=True).first()
        if not school:
            return Response({"detail": "Enter a valid code for an active school."}, status=status.HTTP_404_NOT_FOUND)
        from apps.academics.models import AcademicYear
        return Response({"school": {"id": str(school.pk), "name": school.name, "code": "" if by_name else school.code}, "courses": list(Course.objects.filter(school=school, is_active=True).values("id", "name", "code")), "academic_years": list(AcademicYear.objects.filter(school=school).values("id", "name"))})


class RegistrationOtpSendView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [RegistrationOtpSendThrottle]

    def post(self, request):
        from django.core.validators import validate_email
        from apps.stre import emails as registration_emails

        email = str(request.data.get("email", "")).strip().lower()
        role = str(request.data.get("role", "")).strip().lower()
        if role not in (Role.STUDENT, Role.TEACHER):
            raise ValidationError({"role": "Choose student or teacher registration."})
        try:
            validate_email(email)
        except DjangoValidationError as exc:
            raise ValidationError({"email": "Enter a valid email address."}) from exc
        pending = RegistrationRequest.objects.filter(
            email__iexact=email, status=RegistrationRequest.Status.PENDING
        ).exists()
        if User.objects.filter(email__iexact=email).exists() or pending:
            raise ValidationError({"email": "This email is already linked to an account or pending registration."})

        code = captcha_security.create_otp(email)
        if not registration_emails.send_otp(email, code, purpose=f"{role} registration"):
            raise ValidationError({"email": "Could not send the OTP email. Please check the address and try again."})
        return Response({
            "detail": f"OTP sent to {email}. It is valid for {captcha_security.OTP_VALID_MINUTES} minutes.",
            "resend_after": captcha_security.OTP_RESEND_SECONDS,
        })


class RegistrationOtpVerifyView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [RegistrationOtpVerifyThrottle]

    def post(self, request):
        email = str(request.data.get("email", "")).strip().lower()
        code = "".join(ch for ch in str(request.data.get("code", "")) if ch.isdigit())
        if len(code) != 6:
            raise ValidationError({"code": "Enter the 6-digit OTP from your email."})
        token = captcha_security.verify_otp(
            email, code, token_salt=REGISTRATION_EMAIL_TOKEN_SALT
        )
        return Response({"email_token": token, "detail": "Email verified."})


class RegistrationCreateView(APIView):
    permission_classes = [AllowAny]
    authentication_classes = []
    throttle_classes = [AtomicScopedRateThrottle]
    throttle_scope = "registration_create"
    parser_classes = [parsers.JSONParser, parsers.MultiPartParser, parsers.FormParser]

    def post(self, request):
        captcha_security.check_captcha_and_turnstile(
            request.data.get("captcha_id"), request.data.get("captcha"),
            request.data.get("turnstile_token"), get_client_ip(request),
        )
        serializer = RegistrationRequestCreateSerializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        application = serializer.save()
        log_action(request, "registration_submitted", application, {"role": application.role})
        detail = "Registration submitted. Your account will be activated after school administrator approval." if application.school_id else "Registration submitted to the platform administrator for school verification and approval."
        return Response({"id": str(application.pk), "detail": detail}, status=status.HTTP_201_CREATED)


class RegistrationRequestViewSet(viewsets.ModelViewSet):
    queryset = RegistrationRequest.objects.select_related("school", "reviewed_by")
    serializer_class = RegistrationRequestReadSerializer
    permission_classes = [IsAuthenticated, RoleAccess]
    http_method_names = ["get", "post", "head", "options"]
    filterset_fields = ["status", "role"]

    def get_allowed_roles(self, request):
        return ADMIN_ONLY

    def get_queryset(self):
        qs = self.queryset
        if self.request.user.role == Role.SUPER_ADMIN:
            return qs
        return qs.filter(school_id=self.request.user.school_id)

    def create(self, request, *args, **kwargs):
        raise PermissionDenied("Registration requests cannot be submitted through this endpoint.")

    @action(detail=True, methods=["get"])
    def certificate(self, request, pk=None):
        application = self.get_object()
        if application.role != Role.TEACHER or not application.details.get("has_qualification_certificate"):
            raise Http404
        try:
            stream = certificate_path(application.pk).open("rb")
        except FileNotFoundError:
            raise Http404 from None
        response = FileResponse(stream, content_type="application/pdf", as_attachment=True, filename="qualification.pdf")
        response["Cache-Control"] = "private, no-store"
        return response

    @action(detail=True, methods=["post"])
    def approve(self, request, pk=None):
        application = self.get_object()
        if not application.school_id:
            if request.user.role != Role.SUPER_ADMIN:
                raise PermissionDenied("A platform administrator must link this school.")
            typed_name = " ".join(str(application.details.get("school_name", "")).split())
            raw_id = request.data.get("school_id")
            if raw_id and raw_id != "__new__":
                from rest_framework.fields import UUIDField
                school_id = UUIDField().run_validation(raw_id)
                school = School.objects.filter(pk=school_id, is_active=True).first()
                if school is None:
                    raise ValidationError({"school_id": "That school is no longer active. Select another school."})
            elif raw_id == "__new__" or request.data.get("create_school"):
                if not typed_name:
                    raise ValidationError({"school_id": "This application has no school name. Select a school from the list."})
                school = find_or_create_school(typed_name, request)
            else:
                raise ValidationError({"school_id": "Select the school to link, or choose “Create new school”."})
            application.school = school
        if application.status != RegistrationRequest.Status.PENDING:
            raise ValidationError("This registration has already been reviewed.")
        details = application.details
        generated_roll_no = None
        try:
            with transaction.atomic():
                if application.role == Role.STUDENT:
                    # Serialize admissions for the same school so two simultaneous
                    # approvals cannot allocate the same class roll number.
                    School.objects.select_for_update().get(pk=application.school_id)
                    generated_roll_no = _next_student_roll_no(
                        application.school_id,
                        details["class_level"],
                    )
                user = User(email=application.email, first_name=application.first_name, last_name=application.last_name, phone=application.phone, role=application.role, school=application.school, is_active=False)
                user.password = application.password_hash
                user.save()
                if application.profile_photo:
                    application.profile_photo.open("rb")
                    user.profile_photo = ContentFile(application.profile_photo.read(), name=application.profile_photo.name.rsplit("/", 1)[-1])
                    user.save(update_fields=["profile_photo"])
                if application.role == Role.STUDENT:
                    Student.objects.create(school=application.school, user=user, admission_no=f"REG-{str(application.pk)[:8].upper()}", roll_no=generated_roll_no, class_level=details["class_level"], date_of_birth=details["date_of_birth"], gender=details.get("gender", ""), caste_category=details.get("caste_category", ""), state_code=details.get("state_code", ""), father_name=details.get("father_name") or details.get("guardian_name", ""), mother_name=details.get("mother_name", ""), guardian_phone=details["guardian_phone"], address=details["address"], is_active=False)
                else:
                    Teacher.objects.create(
                        school=application.school,
                        user=user,
                        employee_id=f"REG-{str(application.pk)[:8].upper()}",
                        phone=application.phone,
                        qualification=details["qualification"],
                        experience=details.get("experience", ""),
                        gender=details.get("gender", ""),
                        caste_category=details.get("caste_category", ""),
                        state_code=details.get("state_code", ""),
                        is_active=False,
                    )
                # Keep Aadhaar only while an application is pending review.
                details.pop("aadhaar_encrypted", None)
                application.details = details
                application.status = RegistrationRequest.Status.APPROVED
                application.reviewed_by = request.user
                application.reviewed_at = timezone.now()
                application.password_hash = ""
                application.save(update_fields=["school", "status", "reviewed_by", "reviewed_at", "password_hash", "details"])
                if application.profile_photo:
                    application.profile_photo.delete(save=True)
        except IntegrityError as exc:
            raise ValidationError("An account or profile already exists. Contact your school administrator.") from exc
        log_action(request, "registration_approved", application, {"role": application.role, "email": application.email, "roll_no": generated_roll_no})
        if generated_roll_no is not None:
            return Response({"detail": f"Registration approved. Student roll number {generated_roll_no} was generated automatically. Assign a class to activate the profile.", "roll_no": generated_roll_no})
        return Response({"detail": "Registration approved. Assign a class or teaching responsibilities to activate the profile."})

    @action(detail=True, methods=["post"])
    def reject(self, request, pk=None):
        application = self.get_object()
        if application.status != RegistrationRequest.Status.PENDING:
            raise ValidationError("This registration has already been reviewed.")
        application.status = RegistrationRequest.Status.REJECTED
        has_certificate = application.details.get("has_qualification_certificate")
        application.reviewed_by = request.user
        application.reviewed_at = timezone.now()
        application.password_hash = ""
        application.details = {}
        application.save(update_fields=["status", "reviewed_by", "reviewed_at", "password_hash", "details"])
        if has_certificate:
            transaction.on_commit(lambda: certificate_path(application.pk).unlink(missing_ok=True))
        if application.profile_photo:
            application.profile_photo.delete(save=True)
        log_action(request, "registration_rejected", application, {"role": application.role, "email": application.email})
        return Response({"detail": "Registration rejected."})
