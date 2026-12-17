"""Port of backend/apps/accounts/management/commands/createstreadmin.py — create
(or reset) an Upcoming Exam (STRE) portal admin account.

Run: ./venv/Scripts/python.exe scripts/createstreadmin.py admin@example.com --first-name Exam --last-name Admin"""
import argparse
import asyncio
import getpass
import sys
import uuid
from datetime import datetime, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from sqlalchemy import select

from app.accounts.models import User
from app.core.roles import Role
from app.core.security.password_validation import user_similarity_attributes, validate_password_strength
from app.core.security.passwords import hash_password
from app.db.base import async_session_maker


async def main(email: str, first_name: str, last_name: str) -> None:
    email = email.strip().lower()
    async with async_session_maker() as db:
        user = (await db.execute(select(User).where(User.email == email))).scalar_one_or_none()
        if user and user.role != Role.STRE_ADMIN.value:
            print("This email belongs to another type of account. Use a different email.", file=sys.stderr)
            sys.exit(1)

        password = getpass.getpass("Password: ")
        if password != getpass.getpass("Password (again): "):
            print("Passwords do not match.", file=sys.stderr)
            sys.exit(1)

        similarity_attrs = user_similarity_attributes(first_name=user.first_name, last_name=user.last_name, email=user.email) if user else None
        errors = validate_password_strength(password, similarity_attrs)
        if errors:
            print(" ".join(errors), file=sys.stderr)
            sys.exit(1)

        if user is None:
            user = User(
                id=uuid.uuid4(), email=email, role=Role.STRE_ADMIN.value, first_name=first_name, last_name=last_name,
                date_joined=datetime.now(timezone.utc),
            )
            db.add(user)
        user.is_active = True
        user.password = hash_password(password)
        user.failed_login_attempts = 0
        user.locked_until = None
        await db.commit()
        print(f"Exam portal admin ready: {email}  (login at /login/stre-admin)")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Create (or reset) an Upcoming Exam (STRE) portal admin account.")
    parser.add_argument("email")
    parser.add_argument("--first-name", default="Exam")
    parser.add_argument("--last-name", default="Admin")
    args = parser.parse_args()
    asyncio.run(main(args.email, args.first_name, args.last_name))
