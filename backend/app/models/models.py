from datetime import datetime, timezone
from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    JSON,
    String,
    Text,
)
from sqlalchemy.orm import relationship

from app.database.session import Base


def utcnow():
    return datetime.now(timezone.utc)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    full_name = Column(String(150), nullable=False)
    email = Column(String(255), unique=True, index=True, nullable=False)
    hashed_password = Column(String(255), nullable=False)
    institution = Column(String(255), default="", nullable=False)
    research_interests = Column(Text, default="", nullable=False)
    role = Column(String(50), default="researcher", nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    projects = relationship("ResearchProject", back_populates="user", cascade="all, delete-orphan")


class ResearchProject(Base):
    __tablename__ = "research_projects"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(300), nullable=False)
    topic = Column(String(500), nullable=False)
    objectives = Column(Text, default="", nullable=False)
    keywords = Column(JSON, default=list, nullable=False)
    domain = Column(String(150), default="Computer Science", nullable=False)
    status = Column(String(50), default="active", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    user = relationship("User", back_populates="projects")
    sessions = relationship("ResearchSession", back_populates="project", cascade="all, delete-orphan")
    papers = relationship("ResearchPaper", back_populates="project", cascade="all, delete-orphan")
    documents = relationship("UploadedDocument", back_populates="project", cascade="all, delete-orphan")
    summaries = relationship("PaperSummary", back_populates="project", cascade="all, delete-orphan")
    gaps = relationship("ResearchGap", back_populates="project", cascade="all, delete-orphan")
    methodologies = relationship("MethodologyRecommendation", back_populates="project", cascade="all, delete-orphan")
    citations = relationship("Citation", back_populates="project", cascade="all, delete-orphan")
    reports = relationship("GeneratedReport", back_populates="project", cascade="all, delete-orphan")


class ResearchSession(Base):
    __tablename__ = "research_sessions"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    query = Column(Text, nullable=False)
    status = Column(String(50), default="pending", nullable=False)  # pending, running, completed, failed, partial
    execution_plan = Column(JSON, default=list, nullable=False)
    shared_state = Column(JSON, default=dict, nullable=False)
    current_step = Column(String(150), default="Initializing", nullable=False)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("ResearchProject", back_populates="sessions")
    agent_logs = relationship("AgentExecutionLog", back_populates="session", cascade="all, delete-orphan")


class ResearchPaper(Base):
    __tablename__ = "research_papers"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("research_sessions.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(600), nullable=False)
    authors = Column(JSON, default=list, nullable=False)
    abstract = Column(Text, default="", nullable=False)
    publication_year = Column(Integer, nullable=True)
    publication_date = Column(String(50), nullable=True)
    doi = Column(String(200), nullable=True)
    arxiv_id = Column(String(100), nullable=True)
    semantic_scholar_id = Column(String(100), nullable=True)
    url = Column(String(1000), nullable=True)
    source = Column(String(50), default="arxiv", nullable=False)  # arxiv, semantic_scholar, uploaded
    relevance_score = Column(Float, default=0.0, nullable=False)
    citation_count = Column(Integer, nullable=True)
    is_saved = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("ResearchProject", back_populates="papers")


class UploadedDocument(Base):
    __tablename__ = "uploaded_documents"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    paper_id = Column(Integer, ForeignKey("research_papers.id", ondelete="SET NULL"), nullable=True)
    filename = Column(String(300), nullable=False)
    original_filename = Column(String(300), nullable=False)
    file_path = Column(String(1000), nullable=False)
    file_size = Column(Integer, nullable=False)
    page_count = Column(Integer, default=0, nullable=False)
    extracted_text = Column(Text, default="", nullable=False)
    chunks_json = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("ResearchProject", back_populates="documents")


class PaperSummary(Base):
    __tablename__ = "paper_summaries"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    paper_id = Column(Integer, ForeignKey("research_papers.id", ondelete="SET NULL"), nullable=True)
    document_id = Column(Integer, ForeignKey("uploaded_documents.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(600), nullable=False)
    research_objective = Column(Text, default="", nullable=False)
    problem_statement = Column(Text, default="", nullable=False)
    methodology = Column(Text, default="", nullable=False)
    dataset = Column(Text, default="", nullable=False)
    algorithms = Column(Text, default="", nullable=False)
    key_findings = Column(Text, default="", nullable=False)
    results = Column(Text, default="", nullable=False)
    limitations = Column(Text, default="", nullable=False)
    conclusion = Column(Text, default="", nullable=False)
    raw_structured_json = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("ResearchProject", back_populates="summaries")


class ResearchGap(Base):
    __tablename__ = "research_gaps"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("research_sessions.id", ondelete="SET NULL"), nullable=True)
    gap_title = Column(String(400), nullable=False)
    description = Column(Text, nullable=False)
    why_it_matters = Column(Text, default="", nullable=False)
    supporting_papers = Column(JSON, default=list, nullable=False)
    future_directions = Column(JSON, default=list, nullable=False)
    research_questions = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("ResearchProject", back_populates="gaps")


class MethodologyRecommendation(Base):
    __tablename__ = "methodology_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("research_sessions.id", ondelete="SET NULL"), nullable=True)
    recommended_methodology = Column(String(300), nullable=False)
    approach_type = Column(String(100), default="Mixed-Method", nullable=False)
    research_design = Column(Text, default="", nullable=False)
    data_collection_approach = Column(Text, default="", nullable=False)
    suggested_datasets = Column(JSON, default=list, nullable=False)
    algorithms_and_models = Column(JSON, default=list, nullable=False)
    tools_and_technologies = Column(JSON, default=list, nullable=False)
    evaluation_metrics = Column(JSON, default=list, nullable=False)
    expected_challenges = Column(JSON, default=list, nullable=False)
    rationale = Column(Text, default="", nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("ResearchProject", back_populates="methodologies")


class Citation(Base):
    __tablename__ = "citations"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    paper_id = Column(Integer, ForeignKey("research_papers.id", ondelete="SET NULL"), nullable=True)
    paper_title = Column(String(600), nullable=False)
    ieee_text = Column(Text, nullable=False)
    apa_text = Column(Text, nullable=False)
    mla_text = Column(Text, nullable=False)
    bibtex_text = Column(Text, default="", nullable=False)
    missing_fields = Column(JSON, default=list, nullable=False)
    source_url = Column(String(1000), nullable=True)
    is_consistent = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)

    project = relationship("ResearchProject", back_populates="citations")


class GeneratedReport(Base):
    __tablename__ = "generated_reports"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("research_sessions.id", ondelete="SET NULL"), nullable=True)
    title = Column(String(500), nullable=False)
    sections_json = Column(JSON, default=dict, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
    updated_at = Column(DateTime(timezone=True), default=utcnow, onupdate=utcnow, nullable=False)

    project = relationship("ResearchProject", back_populates="reports")


class AgentExecutionLog(Base):
    __tablename__ = "agent_execution_logs"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("research_sessions.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    agent_name = Column(String(120), nullable=False)
    step_number = Column(Integer, nullable=False)
    task_description = Column(Text, nullable=False)
    status = Column(String(50), default="pending", nullable=False)  # pending, running, completed, failed
    attempt_count = Column(Integer, default=0, nullable=False)
    input_summary = Column(Text, default="", nullable=False)
    output_summary = Column(Text, default="", nullable=False)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime(timezone=True), nullable=True)
    completed_at = Column(DateTime(timezone=True), nullable=True)
    duration_ms = Column(Integer, nullable=True)

    session = relationship("ResearchSession", back_populates="agent_logs")


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    document_ids = Column(JSON, default=list, nullable=False)
    role = Column(String(20), nullable=False)  # user, assistant
    content = Column(Text, nullable=False)
    sources_json = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)


class TopicRecommendation(Base):
    __tablename__ = "topic_recommendations"

    id = Column(Integer, primary_key=True, index=True)
    project_id = Column(Integer, ForeignKey("research_projects.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(500), nullable=False)
    relevance_explanation = Column(Text, nullable=False)
    related_gaps = Column(JSON, default=list, nullable=False)
    research_questions = Column(JSON, default=list, nullable=False)
    recommended_methodologies = Column(JSON, default=list, nullable=False)
    created_at = Column(DateTime(timezone=True), default=utcnow, nullable=False)
