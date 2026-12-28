"""Port of backend/apps/subscriptions/serializers.py."""
import uuid

from pydantic import BaseModel, EmailStr, Field, field_validator

from app.subscriptions.plans import PLAN_CATALOG


class PlanOut(BaseModel):
    code: str
    name: str
    amount: str
    term: str
    modules: list[str]


class CatalogOut(BaseModel):
    plans: list[PlanOut]
    currency: str = "INR"
    grace_days: int = 3
    reminder_days: int = 7


class CheckoutIn(BaseModel):
    plan: str
    school: uuid.UUID | None = None

    @field_validator("plan")
    @classmethod
    def _valid_plan(cls, value: str) -> str:
        if value not in PLAN_CATALOG:
            raise ValueError("This is not a valid choice.")
        return value


class PublicCheckoutIn(CheckoutIn):
    school_name: str = Field(max_length=200)
    school_code: str = Field(max_length=20, pattern=r"^[A-Za-z0-9-]{3,20}$")
    admin_name: str = Field(max_length=150)
    email: EmailStr
    phone: str = Field(max_length=15)
    password: str = Field(min_length=10)


class CheckoutOut(BaseModel):
    provider: str = "cashfree"
    checkout_id: str
    subscription_id: str
    subscription_session_id: str | None = None
    mode: str | None = None
    redirect_url: str | None = None
    plan: str
