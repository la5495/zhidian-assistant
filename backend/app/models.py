"""ORM 模型：用户、档案、简历、岗位、快照、匹配结果、会话与消息。"""
from datetime import datetime, timezone

from sqlalchemy import (
    JSON,
    Boolean,
    Column,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
)

from .database import Base


def utcnow() -> datetime:
    return datetime.now(timezone.utc).replace(tzinfo=None)


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True)
    username = Column(String(64), unique=True, nullable=False, index=True)
    email = Column(String(128), unique=True, nullable=True)
    password_hash = Column(String(255), nullable=False)
    display_name = Column(String(64), nullable=True)
    is_active = Column(Boolean, default=True, nullable=False)
    is_admin = Column(Boolean, default=False, nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class Profile(Base):
    __tablename__ = "profiles"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), unique=True, nullable=False, index=True)
    name = Column(String(64))
    gender = Column(String(8))
    birth_date = Column(String(7))  # YYYY-MM
    education = Column(String(16))
    degree = Column(String(16))
    school = Column(String(128))
    major = Column(String(128))
    graduation_month = Column(String(7))  # YYYY-MM
    is_fresh_graduate = Column(Boolean, nullable=True)
    political_status = Column(String(16))
    hometown = Column(String(64))
    language_level = Column(String(32))
    target_cities = Column(JSON, default=list)
    expected_industry = Column(String(128))
    resume_id = Column(Integer, ForeignKey("resumes.id"), nullable=True)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False)


class Resume(Base):
    __tablename__ = "resumes"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    filename = Column(String(255), nullable=False)
    file_path = Column(String(255), nullable=False)
    file_size = Column(Integer, default=0)
    mime_type = Column(String(64))
    raw_text = Column(Text)
    parsed_json = Column(JSON, default=dict)
    confidence_json = Column(JSON, default=dict)
    source_quotes_json = Column(JSON, default=dict)
    status = Column(String(16), default="uploaded", nullable=False)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class DataSnapshot(Base):
    __tablename__ = "data_snapshots"

    id = Column(Integer, primary_key=True)
    collected_at = Column(DateTime, nullable=False, default=utcnow)
    mode = Column(String(32), default="public-unauthenticated")
    source_pages = Column(JSON, default=list)
    total_jobs = Column(Integer, default=0)
    coverage_note = Column(Text)
    operator = Column(String(64), default="collect_public.py")


class Job(Base):
    __tablename__ = "jobs"

    id = Column(Integer, primary_key=True)
    source_job_id = Column(String(64), unique=True, nullable=False, index=True)
    snapshot_id = Column(Integer, ForeignKey("data_snapshots.id"), nullable=True)
    title = Column(String(255), nullable=False)
    company = Column(String(255))
    company_nature = Column(String(32))
    location = Column(String(255))
    education = Column(String(32))
    major_requirement = Column(Text)
    recruit_type = Column(String(32))
    graduation_year = Column(String(32))
    political_status = Column(String(64))
    age_limit = Column(String(64))
    language_req = Column(String(64))
    work_experience = Column(String(64))
    deadline = Column(Date, nullable=True)
    deadline_kind = Column(String(16))
    salary = Column(String(64))
    description = Column(Text)
    source_url = Column(String(512), nullable=False)
    source_policy_class = Column(String(32))
    publish_date = Column(Date, nullable=True)
    collected_at = Column(DateTime, default=utcnow, nullable=False)
    is_expired = Column(Boolean, default=False, nullable=False, index=True)
    raw_json = Column(JSON)

    __table_args__ = (
        UniqueConstraint("source_job_id", name="uq_jobs_source_job_id"),
    )


class MatchResult(Base):
    __tablename__ = "match_results"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    job_id = Column(Integer, ForeignKey("jobs.id"), nullable=False, index=True)
    verdict = Column(String(16), nullable=False)
    confidence = Column(Float, default=0.0)
    reasons_json = Column(JSON, default=list)
    missing_json = Column(JSON, default=list)
    evidence_json = Column(JSON, default=dict)
    profile_hash = Column(String(64), index=True)
    created_at = Column(DateTime, default=utcnow, nullable=False)

    __table_args__ = (
        UniqueConstraint("user_id", "job_id", name="uq_match_user_job"),
    )


class ChatSession(Base):
    __tablename__ = "chat_sessions"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    title = Column(String(128), default="新对话")
    created_at = Column(DateTime, default=utcnow, nullable=False)
    updated_at = Column(DateTime, default=utcnow, onupdate=utcnow, nullable=False, index=True)


class ChatMessage(Base):
    __tablename__ = "chat_messages"

    id = Column(Integer, primary_key=True)
    session_id = Column(Integer, ForeignKey("chat_sessions.id"), nullable=False, index=True)
    role = Column(String(16), nullable=False)
    content = Column(Text, default="")
    citations_json = Column(JSON, default=list)
    jobs_json = Column(JSON, default=list)
    created_at = Column(DateTime, default=utcnow, nullable=False)


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id = Column(Integer, primary_key=True)
    user_id = Column(Integer, nullable=True, index=True)
    action = Column(String(64), nullable=False)
    detail = Column(Text)
    created_at = Column(DateTime, default=utcnow, nullable=False, index=True)
