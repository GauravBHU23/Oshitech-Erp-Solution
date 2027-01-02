from __future__ import annotations

from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

Language = Literal["en", "hi", "hinglish"]
Scope = Literal["all", "erp", "stre", "public"]


class ChatHistoryItem(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(min_length=1, max_length=2000)


class ChatRequest(BaseModel):
    message: str = Field(min_length=1, max_length=2000)
    history: List[ChatHistoryItem] = Field(default_factory=list, max_length=10)
    language: Language = "hinglish"
    scope: Scope = "all"
    extra_context: Optional[str] = Field(default=None, max_length=6000)
    use_live_notices: bool = False
    preferred_provider: Optional[Literal["ollama", "cloudflare"]] = None


class ChatSource(BaseModel):
    id: str
    title: str
    category: str
    score: float


class ChatResponse(BaseModel):
    reply: str
    provider: str
    model: str
    pii_masked: bool = False
    erp_backend_used: Optional[str] = None
    sources: List[ChatSource] = Field(default_factory=list)
    latency_ms: int


class NoticeDraftRequest(BaseModel):
    topic: str = Field(min_length=3, max_length=500)
    audience: Literal["everyone", "students", "parents", "teachers", "staff"] = "everyone"
    category: Literal["notice", "circular", "holiday", "event", "exam"] = "notice"
    class_level: Optional[str] = Field(default=None, max_length=50)
    key_date: Optional[str] = Field(default=None, max_length=100)
    tone: Literal["formal", "friendly", "urgent"] = "formal"
    language: Language = "en"
    school_name: Optional[str] = Field(default="Oshitech School", max_length=120)
    preferred_provider: Optional[Literal["ollama", "cloudflare"]] = None


class NoticeDraftResponse(BaseModel):
    title: str
    body: str
    provider: str
    model: str
    pii_masked: bool = False
    latency_ms: int


class SupportReplyRequest(BaseModel):
    ticket_subject: str = Field(min_length=2, max_length=200)
    ticket_message: str = Field(min_length=2, max_length=3000)
    category: Optional[str] = Field(default="general", max_length=80)
    portal: Optional[str] = Field(default="erp", max_length=50)
    tone: Literal["helpful", "formal", "apologetic"] = "helpful"
    language: Language = "hinglish"
    preferred_provider: Optional[Literal["ollama", "cloudflare"]] = None


class SupportReplyResponse(BaseModel):
    suggested_reply: str
    detected_intent: str
    suggested_priority: Literal["low", "medium", "high"]
    provider: str
    model: str
    pii_masked: bool = False
    latency_ms: int


class HomeworkDraftRequest(BaseModel):
    subject: str = Field(min_length=2, max_length=100)
    class_level: str = Field(min_length=1, max_length=50)
    topic: str = Field(min_length=2, max_length=300)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    language: Language = "en"
    include_quiz: bool = True
    preferred_provider: Optional[Literal["ollama", "cloudflare"]] = None


class HomeworkDraftResponse(BaseModel):
    title: str
    instructions: str
    practice_questions: List[str] = Field(default_factory=list)
    provider: str
    model: str
    latency_ms: int


class RemarksRequest(BaseModel):
    student_name: str = Field(default="Student", max_length=100)
    class_level: Optional[str] = Field(default=None, max_length=40)
    percentage: float = Field(ge=0, le=100)
    attendance_percentage: Optional[float] = Field(default=None, ge=0, le=100)
    strong_subjects: List[str] = Field(default_factory=list, max_length=10)
    weak_subjects: List[str] = Field(default_factory=list, max_length=10)
    language: Language = "en"
    preferred_provider: Optional[Literal["ollama", "cloudflare"]] = None


class RemarksResponse(BaseModel):
    remark: str
    next_steps: List[str] = Field(default_factory=list)
    provider: str
    model: str
    latency_ms: int


class TranslateRequest(BaseModel):
    text: str = Field(min_length=1, max_length=4000)
    target_language: Language = "hi"
    preferred_provider: Optional[Literal["ollama", "cloudflare"]] = None


class TranslateResponse(BaseModel):
    translated_text: str
    target_language: Language
    provider: str
    model: str
    pii_masked: bool = False
    latency_ms: int


class McqGenerateRequest(BaseModel):
    subject: str = Field(min_length=2, max_length=100)
    class_band: Literal["3-5", "6-8", "9-12", "higher"] = "6-8"
    section: str = Field(default="A", max_length=20)
    topic: str = Field(min_length=2, max_length=250)
    count: int = Field(default=5, ge=1, le=15)
    difficulty: Literal["easy", "medium", "hard"] = "medium"
    marks_per_question: float = Field(default=1.0, gt=0, le=10)
    language: Language = "en"
    preferred_provider: Optional[Literal["ollama", "cloudflare"]] = None


class McqItem(BaseModel):
    subject: str
    class_band: str
    section: str
    question: str
    options: List[str] = Field(min_length=4, max_length=4)
    correct_option: Literal["A", "B", "C", "D"]
    marks: float
    explanation: str = ""


class McqGenerateResponse(BaseModel):
    questions: List[McqItem]
    raw_fallback: Optional[str] = None
    provider: str
    model: str
    latency_ms: int


class ReportSummaryRequest(BaseModel):
    report_type: Literal["attendance", "fees", "exams", "stre", "overview"] = "overview"
    period_label: str = Field(default="Last 30 days", max_length=100)
    metrics: Dict[str, Any] = Field(default_factory=dict)
    language: Language = "hinglish"
    preferred_provider: Optional[Literal["ollama", "cloudflare"]] = None


class ReportSummaryResponse(BaseModel):
    headline: str
    insights: List[str] = Field(default_factory=list)
    recommended_actions: List[str] = Field(default_factory=list)
    provider: str
    model: str
    pii_masked: bool = False
    latency_ms: int
