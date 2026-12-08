from datetime import datetime, timezone
from typing import Annotated, Any, Dict, List, Optional
from pydantic import AfterValidator, BaseModel, EmailStr, Field


def _ensure_utc_datetime(value: Optional[datetime]) -> Optional[datetime]:
    if isinstance(value, datetime) and value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


UTCDatetime = Annotated[datetime, AfterValidator(_ensure_utc_datetime)]


# --- Auth & User ---
class UserRegister(BaseModel):
    full_name: str = Field(..., min_length=2, max_length=150)
    email: EmailStr
    password: str = Field(..., min_length=6, max_length=128)
    institution: str = Field("", max_length=255)
    research_interests: str = Field("", max_length=1000)


class UserLogin(BaseModel):
    email: EmailStr
    password: str


class UserUpdate(BaseModel):
    full_name: Optional[str] = Field(None, min_length=2, max_length=150)
    institution: Optional[str] = Field(None, max_length=255)
    research_interests: Optional[str] = Field(None, max_length=1000)


class UserOut(BaseModel):
    id: int
    full_name: str
    email: str
    institution: str
    research_interests: str
    role: str
    created_at: datetime

    model_config = {"from_attributes": True}


class AuthTokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"
    user: UserOut


# --- Projects ---
class ProjectCreate(BaseModel):
    title: str = Field(..., min_length=2, max_length=300)
    topic: str = Field(..., min_length=2, max_length=500)
    objectives: str = Field("", max_length=4000)
    keywords: List[str] = Field(default_factory=list)
    domain: str = Field("Computer Science", max_length=150)


class ProjectUpdate(BaseModel):
    title: Optional[str] = Field(None, min_length=2, max_length=300)
    topic: Optional[str] = Field(None, min_length=2, max_length=500)
    objectives: Optional[str] = Field(None, max_length=4000)
    keywords: Optional[List[str]] = None
    domain: Optional[str] = Field(None, max_length=150)
    status: Optional[str] = Field(None, max_length=50)


class ProjectOut(BaseModel):
    id: int
    user_id: int
    title: str
    topic: str
    objectives: str
    keywords: List[str]
    domain: str
    status: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# --- Literature ---
class LiteratureSearchRequest(BaseModel):
    project_id: int
    query: str = Field(..., min_length=2, max_length=500)
    keywords: List[str] = Field(default_factory=list)
    sources: List[str] = Field(default=["arxiv", "semantic_scholar"])
    max_results: int = Field(10, ge=1, le=30)


class PaperOut(BaseModel):
    id: int
    project_id: int
    title: str
    authors: List[str]
    abstract: str
    publication_year: Optional[int]
    publication_date: Optional[str]
    doi: Optional[str]
    arxiv_id: Optional[str]
    semantic_scholar_id: Optional[str]
    url: Optional[str]
    source: str
    relevance_score: float
    citation_count: Optional[int]
    is_saved: bool
    created_at: UTCDatetime

    model_config = {"from_attributes": True}


# --- Summarization & Upload ---
class SummarizeRequest(BaseModel):
    project_id: int
    paper_id: Optional[int] = None
    document_id: Optional[int] = None
    title: Optional[str] = None
    text: Optional[str] = None
    force: bool = False


class PaperSummaryOut(BaseModel):
    id: int
    project_id: int
    paper_id: Optional[int]
    document_id: Optional[int]
    title: str
    research_objective: str
    problem_statement: str
    methodology: str
    dataset: str
    algorithms: str
    key_findings: str
    results: str
    limitations: str
    conclusion: str
    raw_structured_json: Dict[str, Any]
    created_at: datetime

    model_config = {"from_attributes": True}


class UploadedDocumentOut(BaseModel):
    id: int
    project_id: int
    paper_id: Optional[int]
    filename: str
    original_filename: str
    file_size: int
    page_count: int
    extracted_text: str
    created_at: UTCDatetime

    model_config = {"from_attributes": True}


# --- Research Gaps ---
class GapAnalyzeRequest(BaseModel):
    project_id: int
    summary_ids: List[int] = Field(default_factory=list)


class ResearchGapOut(BaseModel):
    id: int
    project_id: int
    gap_title: str
    description: str
    why_it_matters: str
    supporting_papers: List[str]
    future_directions: List[str]
    research_questions: List[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Methodology & Topic Recommendations ---
class MethodologyRequest(BaseModel):
    project_id: int
    gap_ids: List[int] = Field(default_factory=list)
    focus_note: str = ""


class MethodologyOut(BaseModel):
    id: int
    project_id: int
    recommended_methodology: str
    approach_type: str
    research_design: str
    data_collection_approach: str
    suggested_datasets: List[str]
    algorithms_and_models: List[str]
    tools_and_technologies: List[str]
    evaluation_metrics: List[str]
    expected_challenges: List[str]
    rationale: str
    created_at: datetime

    model_config = {"from_attributes": True}


class TopicRecommendRequest(BaseModel):
    project_id: int


class TopicRecommendationOut(BaseModel):
    id: int
    project_id: int
    title: str
    relevance_explanation: str
    related_gaps: List[str]
    research_questions: List[str]
    recommended_methodologies: List[str]
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Chat ---
class ChatAskRequest(BaseModel):
    project_id: int
    question: str = Field(..., min_length=2, max_length=2000)
    document_ids: List[int] = Field(default_factory=list)


class ChatMessageOut(BaseModel):
    id: int
    project_id: int
    document_ids: List[int]
    role: str
    content: str
    sources_json: List[Dict[str, Any]]
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Paper Comparison ---
class PaperCompareRequest(BaseModel):
    project_id: int
    paper_ids: List[int] = Field(default_factory=list)
    summary_ids: List[int] = Field(default_factory=list)


# --- Citations ---
class CitationGenerateRequest(BaseModel):
    project_id: int
    paper_ids: List[int] = Field(default_factory=list)
    report_id: Optional[int] = None


class CitationOut(BaseModel):
    id: int
    project_id: int
    paper_id: Optional[int]
    paper_title: str
    ieee_text: str
    apa_text: str
    mla_text: str
    bibtex_text: str
    missing_fields: List[str]
    source_url: Optional[str]
    is_consistent: bool
    created_at: datetime

    model_config = {"from_attributes": True}


# --- Reports ---
class ReportGenerateRequest(BaseModel):
    project_id: int
    title: Optional[str] = None
    session_id: Optional[int] = None


class ReportUpdateRequest(BaseModel):
    title: Optional[str] = None
    sections_json: Optional[Dict[str, Any]] = None


class ReportSectionRegenerateRequest(BaseModel):
    section_key: str
    instructions: str = ""


class ReportOut(BaseModel):
    id: int
    project_id: int
    session_id: Optional[int]
    title: str
    sections_json: Dict[str, Any]
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


# --- Supervisor Research Session ---
class ResearchStartRequest(BaseModel):
    project_id: int
    query: str = Field(..., min_length=3, max_length=1000)
    max_papers: int = Field(8, ge=3, le=15)
    include_sources: List[str] = Field(default=["arxiv", "semantic_scholar"])


class AgentLogOut(BaseModel):
    id: int
    session_id: int
    agent_name: str
    step_number: int
    task_description: str
    status: str
    attempt_count: int
    input_summary: str
    output_summary: str
    error_message: Optional[str]
    started_at: Optional[datetime]
    completed_at: Optional[datetime]
    duration_ms: Optional[int]

    model_config = {"from_attributes": True}


class ResearchSessionOut(BaseModel):
    id: int
    project_id: int
    query: str
    status: str
    execution_plan: List[Dict[str, Any]]
    shared_state: Dict[str, Any]
    current_step: str
    error_message: Optional[str]
    started_at: Optional[UTCDatetime]
    completed_at: Optional[UTCDatetime]
    created_at: UTCDatetime
    agent_logs: List[AgentLogOut] = Field(default_factory=list)

    model_config = {"from_attributes": True}
