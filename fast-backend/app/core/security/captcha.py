"""Port of backend/apps/stre/security.py's Turnstile verification AND self-hosted
text captcha — same Cloudflare siteverify call/dummy test-token shortcut, same
glyph-stroke SVG generation (no <text> element, so it can't be read out of the
markup), so both backends behave identically regardless of which one a request
lands on."""
import hashlib
import hmac
import math
import random
import uuid
from datetime import datetime, timedelta, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.core.models import StreCaptcha, StreEmailOtp

TURNSTILE_VERIFY_URL = "https://challenges.cloudflare.com/turnstile/v0/siteverify"
# Cloudflare's published always-pass test secret key and the dummy token it accepts —
# used by both backends' automated tests, never a live secret.
# https://developers.cloudflare.com/turnstile/troubleshooting/testing/
TURNSTILE_TEST_SECRET_KEY = "1x0000000000000000000000000000000AA"
TURNSTILE_TEST_TOKEN = "XXXX.DUMMY.TOKEN.XXXX"


class CaptchaError(Exception):
    pass


async def check_turnstile(token: str | None, remote_ip: str | None = None) -> None:
    """Verify a Cloudflare Turnstile token ('I'm not a robot' check)."""
    if not token:
        raise CaptchaError("Please complete the ‘I'm not a robot’ check.")
    secret = get_settings().turnstile_secret_key
    if secret == TURNSTILE_TEST_SECRET_KEY and token == TURNSTILE_TEST_TOKEN:
        # Automated tests post the literal dummy token directly (no real widget
        # involved) — accept it without a network call.
        return
    payload = {"secret": secret, "response": token}
    if remote_ip:
        payload["remoteip"] = remote_ip
    try:
        async with httpx.AsyncClient(timeout=10) as client:
            resp = await client.post(TURNSTILE_VERIFY_URL, data=payload)
            result = resp.json()
    except (httpx.HTTPError, ValueError) as exc:
        raise CaptchaError("Could not verify the check right now. Please try again.") from exc
    if not result.get("success"):
        raise CaptchaError("Verification failed. Please try the check again.")


# ---------------------------------------------------------------- self-hosted text captcha

# Har akshar lakeeron (strokes) se — 0..10 x 0..16 grid. SVG me koi <text> nahi hota.
GLYPHS = {
    "2": [[(1, 4), (3, 1), (7, 1), (9, 4), (8, 7), (1, 15), (9, 15)]],
    "3": [[(1, 2), (8, 1), (9, 4), (5, 7), (9, 10), (8, 14), (1, 15)]],
    "4": [[(7, 15), (7, 1), (1, 10), (9, 10)]],
    "5": [[(9, 1), (2, 1), (1, 7), (7, 6), (9, 10), (8, 14), (1, 15)]],
    "6": [[(8, 1), (3, 3), (1, 9), (2, 14), (7, 15), (9, 11), (6, 8), (1, 10)]],
    "7": [[(1, 1), (9, 1), (4, 15)], [(3, 8), (8, 8)]],
    "8": [[(5, 8), (1, 4), (5, 1), (9, 4), (5, 8), (1, 12), (5, 15), (9, 12), (5, 8)]],
    "9": [[(9, 6), (4, 8), (1, 5), (4, 1), (8, 2), (9, 8), (6, 15), (2, 14)]],
    "A": [[(1, 15), (5, 1), (9, 15)], [(3, 10), (7, 10)]],
    "C": [[(9, 3), (6, 1), (2, 3), (1, 8), (2, 13), (6, 15), (9, 13)]],
    "E": [[(9, 1), (1, 1), (1, 15), (9, 15)], [(1, 8), (7, 8)]],
    "H": [[(1, 1), (1, 15)], [(9, 1), (9, 15)], [(1, 8), (9, 8)]],
    "K": [[(1, 1), (1, 15)], [(9, 1), (1, 9), (9, 15)]],
    "M": [[(1, 15), (1, 1), (5, 9), (9, 1), (9, 15)]],
    "N": [[(1, 15), (1, 1), (9, 15), (9, 1)]],
    "P": [[(1, 15), (1, 1), (7, 1), (9, 4), (7, 8), (1, 8)]],
    "R": [[(1, 15), (1, 1), (7, 1), (9, 4), (7, 8), (1, 8), (9, 15)]],
    "T": [[(1, 1), (9, 1)], [(5, 1), (5, 15)]],
    "W": [[(1, 1), (3, 15), (5, 7), (7, 15), (9, 1)]],
    "X": [[(1, 1), (9, 15)], [(9, 1), (1, 15)]],
    "Y": [[(1, 1), (5, 8), (9, 1)], [(5, 8), (5, 15)]],
}
CAPTCHA_LENGTH = 5
CAPTCHA_VALID_MINUTES = 5


def _hash(value: str) -> str:
    return hmac.new(get_settings().django_secret_key.encode(), str(value).strip().upper().encode(), hashlib.sha256).hexdigest()


def _captcha_svg(text: str) -> str:
    rnd = random.SystemRandom()
    width, height = 190, 60
    parts = [f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" viewBox="0 0 {width} {height}">',
             f'<rect width="{width}" height="{height}" rx="10" fill="#f5f3ff"/>']
    for _ in range(6):  # pichhe ki noise lines
        pts = " ".join(f"{rnd.randint(0, width)},{rnd.randint(0, height)}" for _ in range(3))
        parts.append(f'<polyline points="{pts}" fill="none" stroke="hsl({rnd.randint(200, 300)},55%,75%)" stroke-width="{rnd.uniform(1, 2):.1f}"/>')
    x = 14
    for ch in text:
        scale = rnd.uniform(1.9, 2.4)
        angle = math.radians(rnd.uniform(-22, 22))
        ox, oy = x + rnd.uniform(-2, 2), rnd.uniform(6, 14)
        color = f"hsl({rnd.randint(220, 290)},60%,{rnd.randint(28, 42)}%)"
        for stroke in GLYPHS[ch]:
            pts = []
            for gx, gy in stroke:
                gx, gy = (gx - 5) * scale + rnd.uniform(-1.1, 1.1), (gy - 8) * scale * 0.95 + rnd.uniform(-1.1, 1.1)
                rx, ry = gx * math.cos(angle) - gy * math.sin(angle), gx * math.sin(angle) + gy * math.cos(angle)
                pts.append(f"{ox + 11 + rx:.1f},{oy + 18 + ry:.1f}")
            parts.append(f'<polyline points="{" ".join(pts)}" fill="none" stroke="{color}" stroke-width="{rnd.uniform(2.4, 3.2):.1f}" stroke-linecap="round" stroke-linejoin="round"/>')
        x += rnd.randint(31, 36)
    for _ in range(3):  # upar ki kat-peet lines
        y1, y2 = rnd.randint(10, height - 10), rnd.randint(10, height - 10)
        parts.append(f'<path d="M0 {y1} Q {width / 2} {rnd.randint(0, height)} {width} {y2}" fill="none" stroke="hsl({rnd.randint(220, 290)},45%,55%)" stroke-width="1.4" opacity=".7"/>')
    for _ in range(25):
        parts.append(f'<circle cx="{rnd.randint(0, width)}" cy="{rnd.randint(0, height)}" r="{rnd.uniform(.6, 1.6):.1f}" fill="hsl({rnd.randint(200, 300)},50%,60%)"/>')
    parts.append("</svg>")
    return "".join(parts)


async def new_captcha(db: AsyncSession) -> tuple[StreCaptcha, str]:
    alphabet = list(GLYPHS)
    text = "".join(random.SystemRandom().choice(alphabet) for _ in range(CAPTCHA_LENGTH))
    captcha = StreCaptcha(
        id=uuid.uuid4(), answer_hash=_hash(text),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=CAPTCHA_VALID_MINUTES),
        created_at=datetime.now(timezone.utc),
    )
    db.add(captcha)
    await db.commit()
    return captcha, _captcha_svg(text)


async def check_captcha(db: AsyncSession, captcha_id, answer: str) -> None:
    """Captcha ek hi baar chalta hai; galat ho ya expire ho to naya lena padega."""
    captcha = None
    if captcha_id:
        try:
            captcha = (await db.execute(select(StreCaptcha).where(StreCaptcha.id == captcha_id))).scalar_one_or_none()
        except Exception:  # noqa: BLE001 — malformed UUID string
            captcha = None
    if captcha is None:
        raise CaptchaError("Please complete the captcha.")
    not_expired = captcha.expires_at >= datetime.now(timezone.utc)
    hash_match = hmac.compare_digest(captcha.answer_hash, _hash(answer or ""))
    valid = not_expired and hash_match
    await db.delete(captcha)
    await db.commit()
    if not valid:
        raise CaptchaError("Captcha did not match. Please try the new one.")


async def check_captcha_and_turnstile(db: AsyncSession, captcha_id, answer: str, turnstile_token: str | None, remote_ip: str | None = None) -> None:
    """Dono layers: pehle text captcha check karo, phir Turnstile verify karo.
    Captcha ek hi baar chalta hai (delete ho jata hai), isliye usko pehle check karte hain
    taaki turnstile network-call se pehle hi obvious galti pakdi jaye."""
    await check_captcha(db, captcha_id, answer)
    await check_turnstile(turnstile_token, remote_ip)


def _test_captcha_answer() -> str:
    return "".join(random.SystemRandom().choice(list(GLYPHS)) for _ in range(CAPTCHA_LENGTH))


async def make_test_captcha_fields(db: AsyncSession) -> dict:
    """Tests ke liye: ek fresh, jawab-pata text captcha + Turnstile test token."""
    answer = _test_captcha_answer()
    captcha = StreCaptcha(
        id=uuid.uuid4(), answer_hash=_hash(answer),
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=5), created_at=datetime.now(timezone.utc),
    )
    db.add(captcha)
    await db.commit()
    return {"captcha_id": str(captcha.id), "captcha": answer, "turnstile_token": TURNSTILE_TEST_TOKEN}
