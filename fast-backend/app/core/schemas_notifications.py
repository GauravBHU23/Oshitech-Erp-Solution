"""Port of backend/apps/core/student_notifications.py's StudentParentNotificationsView."""
from pydantic import BaseModel, Field


class NotificationItemOut(BaseModel):
    key: str
    kind: str
    title: str
    body: str
    created_at: str
    href: str
    is_read: bool


class NotificationListOut(BaseModel):
    items: list[NotificationItemOut]
    unread_count: int


class NotificationMarkReadIn(BaseModel):
    keys: list[str] = Field(max_length=100)


class NotificationMarkReadOut(BaseModel):
    marked_read: int
