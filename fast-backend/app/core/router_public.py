"""Port of backend/apps/core/views.py's SiteVisitorView, PublicSiteOverviewView, AdminEmailView."""
import asyncio
import hashlib
import hmac
import logging
import smtplib
import uuid
from email.mime.text import MIMEText

from fastapi import APIRouter, Depends, Request, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.accounts.models import User
from app.config import Settings, get_settings
from app.core.audit import get_client_ip, log_action
from app.core.deps import AuthenticatedUser, get_current_user, get_db_session
from app.core.errors import ApiError
from app.core.models import SiteVisitor
from app.core.roles import ALL_SCHOOL_ROLES, Role
from app.core.schemas_public import AdminEmailIn, AdminEmailOut, PublicOverviewOut, SiteVisitorOut
from app.core.security.rate_limit import shared_ip_rate_limit
from app.schools.models import School
from app.stre.models import StreRegistration
from app.students.models import Student
from app.teachers.models import Teacher

log = logging.getLogger(__name__)
router = APIRouter(tags=["public"])


@router.post("/site-visitors/", response_model=SiteVisitorOut, dependencies=[Depends(shared_ip_rate_limit(scope="public_site_visitors", limit=60, window_seconds=60))])
async def record_site_visitor(request: Request, db: AsyncSession = Depends(get_db_session), settings: Settings = Depends(get_settings)):
    client_ip = get_client_ip(request, use_x_forwarded_for=False, num_proxies=None) or "unknown"
    visitor_hash = "v2:" + hmac.new(
        settings.django_secret_key.encode("utf-8"), f"site-visitor:{client_ip}".encode("utf-8"), hashlib.sha256,
    ).hexdigest()[:61]
    existing = (await db.execute(select(SiteVisitor).where(SiteVisitor.visitor_hash == visitor_hash))).scalar_one_or_none()
    if existing is None:
        db.add(SiteVisitor(visitor_hash=visitor_hash))
        await db.commit()
    total = (await db.execute(select(func.count()).select_from(SiteVisitor))).scalar_one()
    return SiteVisitorOut(total_visitors=total)


@router.get("/public-overview/", response_model=PublicOverviewOut, dependencies=[Depends(shared_ip_rate_limit(scope="public_site_overview", limit=60, window_seconds=60))])
async def public_overview(db: AsyncSession = Depends(get_db_session)):
    schools = (await db.execute(select(func.count()).select_from(School).where(School.is_active.is_(True)))).scalar_one()
    students = (
        await db.execute(
            select(func.count()).select_from(Student).join(User, User.id == Student.user_id).join(School, School.id == Student.school_id)
            .where(Student.is_active.is_(True), User.is_active.is_(True), School.is_active.is_(True))
        )
    ).scalar_one()
    teachers = (
        await db.execute(
            select(func.count()).select_from(Teacher).join(User, User.id == Teacher.user_id).join(School, School.id == Teacher.school_id)
            .where(Teacher.is_active.is_(True), User.is_active.is_(True), School.is_active.is_(True))
        )
    ).scalar_one()
    stre_registrations = (
        await db.execute(select(func.count()).select_from(StreRegistration).where(StreRegistration.status != "cancelled"))
    ).scalar_one()
    return PublicOverviewOut(schools=schools, students=students, teachers=teachers, stre_registrations=stre_registrations)


def _send_admin_email_sync(settings: Settings, to: str, subject: str, body: str) -> bool:
    message = MIMEText(body, "plain")
    message["Subject"] = subject
    message["From"] = settings.default_from_email
    message["To"] = to
    if not settings.email_host_user:
        log.info("Admin email (no SMTP configured) to=%s subject=%s\n%s", to, subject, body)
        return True
    try:
        if settings.email_use_ssl:
            with smtplib.SMTP_SSL(settings.email_host, settings.email_port, timeout=15) as server:
                server.login(settings.email_host_user, settings.email_host_password)
                server.send_message(message)
        else:
            with smtplib.SMTP(settings.email_host, settings.email_port, timeout=15) as server:
                if settings.email_use_tls:
                    server.starttls()
                server.login(settings.email_host_user, settings.email_host_password)
                server.send_message(message)
        return True
    except Exception:
        log.exception("Admin email delivery failed")
        return False


@router.post(
    "/admin-email/", response_model=AdminEmailOut,
    dependencies=[Depends(shared_ip_rate_limit(scope="admin_email", limit=10, window_seconds=3600))],
)
async def send_admin_email(
    body: AdminEmailIn, request: Request,
    current: AuthenticatedUser = Depends(get_current_user), db: AsyncSession = Depends(get_db_session), settings: Settings = Depends(get_settings),
):
    if current.user.role not in (Role.SUPER_ADMIN.value, Role.SCHOOL_ADMIN.value):
        raise ApiError(status.HTTP_403_FORBIDDEN, "You do not have permission to perform this action.")

    recipient_email = body.recipient_email.strip().lower()
    subject = body.subject.strip()
    message_body = body.message.strip()
    if "\r" in subject or "\n" in subject:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"subject": ["Enter a subject of up to 200 characters."]})
    if len(message_body) < 3 or len(message_body) > 5000:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"message": ["Write a message between 3 and 5000 characters."]})

    if current.user.role == Role.SCHOOL_ADMIN.value:
        allowed_roles = [r.value for r in ALL_SCHOOL_ROLES]
        belongs_to_school = bool(current.user.school_id) and (
            await db.execute(
                select(User.id).where(
                    func.lower(User.email) == recipient_email, User.school_id == current.user.school_id,
                    User.is_active.is_(True), User.role.in_(allowed_roles),
                )
            )
        ).scalar_one_or_none() is not None
        if not belongs_to_school:
            raise ApiError(status.HTTP_400_BAD_REQUEST, {"recipient_email": ["No active account found in your school for this address."]})

    sender_name = f"{current.user.first_name} {current.user.last_name}".strip() or current.user.email
    email_subject = f"Oshitech ERP | {subject}"
    email_body = (
        f"Message from: {sender_name} ({current.user.email})\n"
        f"Portal: {current.user.role}\n"
        f"Recipient account: {recipient_email}\n"
        "Action: Administrative message sent from Oshitech ERP\n\n"
        f"{message_body}\n\n— Oshitech Education ERP"
    )
    from app.core.emails import message_html, render, send_html_sync

    html = render(
        brand="erp", preheader=subject, badge="Message", badge_color="#4f46e5", title=subject, greeting="Hello,",
        intro=f"You have a message from {sender_name} ({current.user.role.replace('_', ' ')}) on Oshitech ERP.",
        custom_html=message_html(message_body),
        rows=[("From", f"{sender_name} ({current.user.email})"), ("Sent to", recipient_email)],
    )
    sent = await asyncio.to_thread(send_html_sync, recipient_email, email_subject, email_body, html, (), settings.default_from_email)
    if not sent:
        raise ApiError(status.HTTP_400_BAD_REQUEST, {"detail": "Email could not be sent. Check the SMTP settings and try again."})

    await log_action(
        db, request, "admin_email_sent", user_id=current.user.id, model_name="Email", object_id=uuid.uuid4().hex,
        school_id=current.user.school_id, changes={"to": recipient_email, "subject": subject},
    )
    return AdminEmailOut(detail="Email sent successfully.")
