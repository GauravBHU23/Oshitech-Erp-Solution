from __future__ import annotations

import json
import sys
from contextlib import contextmanager
from pathlib import Path
from typing import AsyncIterator, List

from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.config import Settings, get_settings  # noqa: E402
from app.erp_client import ErpClient  # noqa: E402
from app.knowledge.retriever import retriever  # noqa: E402
from app.main import create_app  # noqa: E402
from app.providers.base import BaseProvider, ChatMessage, LLMResponse, ProviderError  # noqa: E402
from app.providers.router import ProviderRouter  # noqa: E402
from app.security import mask_pii, rate_limiter  # noqa: E402


class FakeProvider(BaseProvider):
    def __init__(self, name: str, text: str = "", should_fail: bool = False, configured: bool = True):
        self.name = name
        self.model = f"{name}-test-model"
        self._text = text
        self._fail = should_fail
        self._configured = configured
        self.last_messages: List[ChatMessage] = []

    def is_configured(self) -> bool:
        return self._configured

    async def generate(self, messages: List[ChatMessage], *, temperature=0.3, max_tokens=800, json_mode=False) -> LLMResponse:
        self.last_messages = messages
        if self._fail:
            raise ProviderError(self.name, "simulated outage")
        return LLMResponse(text=self._text, provider=self.name, model=self.model, latency_ms=12)

    async def stream(self, messages: List[ChatMessage], *, temperature=0.3, max_tokens=800) -> AsyncIterator[str]:
        self.last_messages = messages
        if self._fail:
            raise ProviderError(self.name, "simulated stream outage")
        for part in self._text.split(" "):
            yield part + " "

    async def health(self) -> dict:
        return {"configured": self._configured, "ok": not self._fail, "model": self.model}


@contextmanager
def _make_client(fake_ollama: FakeProvider, fake_cf: FakeProvider, api_key: str = "test-secret"):
    rate_limiter.reset()
    test_settings = Settings(
        ai_env="production",
        ai_service_api_key=api_key,
        ai_rate_limit_per_minute=100,
        erp_backend_order="django,fastapi",
        django_api_url="http://127.0.0.1:8000",
        fastapi_api_url="http://127.0.0.1:8001",
        ai_provider_order="ollama,cloudflare",
        ai_mask_pii=True,
    )
    app = create_app()
    app.dependency_overrides[get_settings] = lambda: test_settings
    with TestClient(app) as client:
        router = ProviderRouter(test_settings)
        router.providers = {"ollama": fake_ollama, "cloudflare": fake_cf}
        app.state.ai_router = router
        app.state.erp_client = ErpClient(test_settings)
        yield client


HEADERS = {"X-AI-API-Key": "test-secret"}


def test_mask_pii_redacts_sensitive_indian_data():
    sample = "Aadhaar 1234 5678 9012, phone +91 9876543210, email test@school.in, otp: 482910, password=MyPass!"
    cleaned, masked = mask_pii(sample)
    assert masked is True
    assert "1234 5678 9012" not in cleaned
    assert "9876543210" not in cleaned
    assert "test@school.in" not in cleaned
    assert "482910" not in cleaned
    assert "MyPass!" not in cleaned
    assert "[AADHAAR_REDACTED]" in cleaned
    assert "[PHONE_REDACTED]" in cleaned
    assert "[EMAIL_REDACTED]" in cleaned


def test_rag_retriever_matches_erp_and_stre_queries():
    fee_hits = retriever.search("fees receipt overdue kaise check kare", scope="erp")
    assert fee_hits and fee_hits[0]["id"] == "erp-fees"

    stre_hits = retriever.search("STRE admit card webcam face warning", scope="stre")
    assert stre_hits and stre_hits[0]["id"] == "stre-exam-admit"

    hindi_hits = retriever.search("लॉगिन पासवर्ड forgot", scope="all")
    assert hindi_hits and hindi_hits[0]["id"] == "erp-login"


def test_health_and_api_key_auth():
    ollama = FakeProvider("ollama", "ok")
    cf = FakeProvider("cloudflare", "ok")
    with _make_client(ollama, cf) as client:
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["service"] == "oshitech-ai"

        # Missing API key rejected in production mode
        unauth = client.post("/ai/chat", json={"message": "hello"})
        assert unauth.status_code == 401

        # Wrong API key rejected
        bad = client.post("/ai/chat", json={"message": "hello"}, headers={"X-AI-API-Key": "wrong"})
        assert bad.status_code == 401

        # Valid API key works
        status_resp = client.get("/providers/status", headers=HEADERS)
        assert status_resp.status_code == 200
        assert status_resp.json()["providers"]["ollama"]["ok"] is True


def test_chat_uses_ollama_and_masks_pii():
    ollama = FakeProvider("ollama", "Aap /fees section mein receipt dekh sakte hain.")
    cf = FakeProvider("cloudflare", "fallback")
    with _make_client(ollama, cf) as client:
        resp = client.post(
            "/ai/chat",
            headers=HEADERS,
            json={
                "message": "Meri fee receipt check karo phone 9876543210 aadhaar 1234 5678 9012",
                "language": "hinglish",
                "scope": "erp",
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["provider"] == "ollama"
        assert data["pii_masked"] is True
        assert any(s["id"] == "erp-fees" for s in data["sources"])
        # Ensure raw PII never reached the provider prompt
        sent_user_prompt = ollama.last_messages[-1].content
        assert "9876543210" not in sent_user_prompt
        assert "1234 5678 9012" not in sent_user_prompt


def test_chat_falls_back_to_cloudflare_when_ollama_down():
    ollama = FakeProvider("ollama", should_fail=True)
    cf = FakeProvider("cloudflare", "Cloudflare backup se jawab mil gaya!")
    with _make_client(ollama, cf) as client:
        resp = client.post(
            "/ai/chat",
            headers=HEADERS,
            json={"message": "STRE exam kab hai?", "scope": "stre"},
        )
        assert resp.status_code == 200
        data = resp.json()
        assert data["provider"] == "cloudflare"
        assert "Cloudflare backup" in data["reply"]


def test_chat_stream_sse_events():
    ollama = FakeProvider("ollama", "Hello Oshitech")
    cf = FakeProvider("cloudflare", "fallback")
    with _make_client(ollama, cf) as client:
        with client.stream("POST", "/ai/chat/stream", headers=HEADERS, json={"message": "login help"}) as resp:
            assert resp.status_code == 200
            body = "".join(resp.iter_text())
        assert "event: meta" in body
        assert "event: token" in body
        assert "event: done" in body
        assert "Hello" in body


def test_stre_mcq_generator_parses_structured_json():
    fake_json = json.dumps(
        {
            "questions": [
                {
                    "question": "What is the SI unit of force?",
                    "options": ["Joule", "Newton", "Watt", "Pascal"],
                    "correct_option": "B",
                    "explanation": "Force is measured in Newtons (N).",
                }
            ]
        }
    )
    ollama = FakeProvider("ollama", f"```json\n{fake_json}\n```")
    cf = FakeProvider("cloudflare", "unused")
    with _make_client(ollama, cf) as client:
        resp = client.post(
            "/ai/stre/generate-mcqs",
            headers=HEADERS,
            json={
                "subject": "Science",
                "class_band": "6-8",
                "section": "B",
                "topic": "Force and Motion",
                "count": 1,
                "marks_per_question": 2.0,
            },
        )
        assert resp.status_code == 200
        data = resp.json()
        assert len(data["questions"]) == 1
        q = data["questions"][0]
        assert q["correct_option"] == "B"
        assert q["marks"] == 2.0
        assert q["class_band"] == "6-8"


def test_writers_and_report_summary_endpoints():
    ollama = FakeProvider("ollama", '{"title":"Holiday Notice","body":"School closed tomorrow."}')
    cf = FakeProvider("cloudflare", "unused")
    with _make_client(ollama, cf) as client:
        n = client.post("/ai/draft/notice", headers=HEADERS, json={"topic": "Diwali holiday"})
        assert n.status_code == 200
        assert n.json()["title"] == "Holiday Notice"

    ollama2 = FakeProvider("ollama", '{"suggested_reply":"Please check /fees.","detected_intent":"fees","suggested_priority":"high"}')
    with _make_client(ollama2, cf) as client:
        s = client.post(
            "/ai/draft/support-reply",
            headers=HEADERS,
            json={"ticket_subject": "Payment stuck", "ticket_message": "Paid via UPI yesterday"},
        )
        assert s.status_code == 200
        assert s.json()["suggested_priority"] == "high"

    ollama3 = FakeProvider("ollama", '{"headline":"Attendance dropped","insights":["Class 8 at 72%"],"recommended_actions":["Call parents"]}')
    with _make_client(ollama3, cf) as client:
        r = client.post(
            "/ai/summarize/report",
            headers=HEADERS,
            json={"report_type": "attendance", "metrics": {"avg_pct": 72}},
        )
        assert r.status_code == 200
        assert r.json()["headline"] == "Attendance dropped"


def test_erp_backend_order_prefers_django_then_fastapi(monkeypatch):
    import asyncio
    import httpx

    calls = []
    seen_headers = []

    class MockResponse:
        def __init__(self, status_code: int, payload: dict):
            self.status_code = status_code
            self._payload = payload

        def json(self):
            return self._payload

    class MockAsyncClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def get(self, url, params=None, headers=None):
            calls.append(url)
            seen_headers.append(headers or {})
            if ":8000" in url:
                raise httpx.ConnectError("django down")
            return MockResponse(200, {"results": [{"title": "Holiday", "body": "Closed Friday"}]})

    monkeypatch.setattr(httpx, "AsyncClient", MockAsyncClient)

    cfg = Settings(
        erp_backend_order="django,fastapi",
        django_api_url="http://127.0.0.1:8000",
        fastapi_api_url="http://127.0.0.1:8001",
    )
    erp = ErpClient(cfg)
    backend, notices = asyncio.run(erp.fetch_public_notices_text())
    assert calls[0].startswith("http://127.0.0.1:8000/")  # Django tried FIRST
    assert seen_headers[0].get("X-Forwarded-Proto") == "https"
    assert calls[1].startswith("http://127.0.0.1:8001/")  # FastAPI fallback
    assert backend == "fastapi"
    assert "Holiday" in notices


def test_health_reports_django_primary_order():
    ollama = FakeProvider("ollama", "ok")
    cf = FakeProvider("cloudflare", "ok")
    with _make_client(ollama, cf) as client:
        h = client.get("/health")
        assert h.status_code == 200
        assert h.json()["erp_backend_order"] == ["django", "fastapi"]


def test_cloudflare_handles_dict_json_response(monkeypatch):
    import asyncio
    import httpx
    from app.providers.cloudflare import CloudflareWorkersAIProvider

    class MockResp:
        status_code = 200

        def json(self):
            return {
                "success": True,
                "result": {
                    "response": {
                        "questions": [
                            {
                                "question": "Light travels in a?",
                                "options": ["Curve", "Straight line", "Circle", "Wave only"],
                                "correct_option": "B",
                                "explanation": "Rectilinear propagation.",
                            }
                        ]
                    }
                },
            }

    class MockClient:
        def __init__(self, *args, **kwargs):
            pass

        async def __aenter__(self):
            return self

        async def __aexit__(self, *args):
            return False

        async def post(self, *args, **kwargs):
            return MockResp()

    monkeypatch.setattr(httpx, "AsyncClient", MockClient)
    cfg = Settings(cloudflare_account_id="abc123", cloudflare_api_token="tok123")
    provider = CloudflareWorkersAIProvider(cfg)
    out = asyncio.run(provider.generate([ChatMessage("user", "make mcq")], json_mode=True))
    assert out.provider == "cloudflare"
    assert "Straight line" in out.text


def test_mcp_is_read_only_guardrail():
    from app.mcp_client import is_read_only_tool

    assert is_read_only_tool("get_fee_invoice_summary") is True
    assert is_read_only_tool("django_list_students") is True
    assert is_read_only_tool("fastapi_search_students") is True
    assert is_read_only_tool("delete_notice") is False
    assert is_read_only_tool("django_publish_exam_results") is False
    assert is_read_only_tool("record_fee_payment") is False
    assert is_read_only_tool("undo_promotion") is False


def test_copilot_blocks_write_action_and_executes_read_django_primary():
    from app.mcp_client import OshitechMcpClient

    class FakeMcp(OshitechMcpClient):
        async def call_tool(self, tool_suffix, arguments, *, erp_token=None):
            return "django", f"django_{tool_suffix}", '{"overdue_count": 12, "pending_amount": 45000}'

    # 1. Write action MUST be blocked with requires_confirmation
    ollama_write = FakeProvider(
        "ollama",
        '{"tool":"delete_notice","args":{},"requires_confirmation":true,"reason":"destructive"}',
    )
    cf = FakeProvider("cloudflare", "unused")
    with _make_client(ollama_write, cf) as client:
        client.app.state.mcp_client = FakeMcp(get_settings())
        r = client.post(
            "/ai/copilot",
            headers={**HEADERS, "X-ERP-Token": "erp-jwt"},
            json={"question": "Purani notice delete kar do"},
        )
        assert r.status_code == 200
        assert r.json()["mode"] == "requires_confirmation"

    # 2. Read action executes on Django primary and summarizes
    class SeqProvider(FakeProvider):
        def __init__(self):
            super().__init__("ollama")
            self.calls = 0

        async def generate(self, messages, **kwargs):
            self.calls += 1
            if self.calls == 1:
                return LLMResponse(
                    text='{"tool":"get_fee_invoice_summary","args":{"status":"overdue"},"requires_confirmation":false}',
                    provider="ollama",
                    model="seq",
                    latency_ms=5,
                )
            return LLMResponse(
                text="Abhi 12 overdue invoices hain (total Rs 45,000 pending).",
                provider="ollama",
                model="seq",
                latency_ms=8,
            )

    with _make_client(SeqProvider(), cf) as client:
        client.app.state.mcp_client = FakeMcp(get_settings())
        r2 = client.post(
            "/ai/copilot",
            headers={**HEADERS, "X-ERP-Token": "erp-jwt"},
            json={"question": "Overdue fees summary batao"},
        )
        assert r2.status_code == 200
        d = r2.json()
        assert d["mode"] == "read_executed"
        assert d["backend_used"] == "django"
        assert d["tool_selected"] == "django_get_fee_invoice_summary"
        assert "45,000" in d["answer"]


def test_ollama_only_order_never_calls_cloudflare():
    import asyncio

    ollama = FakeProvider("ollama", should_fail=True)
    cf = FakeProvider("cloudflare", "should never be called")
    cfg = Settings(ai_provider_order="ollama")
    router = ProviderRouter(cfg)
    router.providers = {"ollama": ollama, "cloudflare": cf}

    # Even if a caller asks for preferred="cloudflare", strict order blocks it
    try:
        asyncio.run(router.generate([ChatMessage("user", "hi")], preferred="cloudflare"))
        assert False, "Expected ProviderError when ollama fails in ollama-only mode"
    except ProviderError as exc:
        assert "ollama" in str(exc)
