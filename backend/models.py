from datetime import datetime

from sqlalchemy import CheckConstraint, Column, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import relationship

from backend.database import Base


class Candidate(Base):
    __tablename__ = "candidates"
    __table_args__ = (
        CheckConstraint(
            "graduation_year is null or (graduation_year >= 2000 and graduation_year <= 2100)",
            name="ck_candidate_graduation_year",
        ),
    )

    id = Column(Integer, primary_key=True, index=True, autoincrement=True)
    name = Column(String, nullable=False)
    email = Column(String, unique=True, index=True, nullable=False)
    password = Column(String, nullable=False)
    role = Column(Enum("candidate", "admin", name="candidate_role"), nullable=False, default="candidate", index=True)
    phone = Column(String, nullable=True)
    skills = Column(String, nullable=True)
    experience = Column(String, nullable=True)
    university = Column(String(180), nullable=True)
    degree = Column(String(180), nullable=True)
    graduation_year = Column(Integer, nullable=True)
    target_roles_json = Column(Text, nullable=False, default="[]")
    linkedin_url = Column(String(500), nullable=True)
    github_url = Column(String(500), nullable=True)
    bio = Column(String(1000), nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_login_at = Column(DateTime, nullable=True)

    custom_interviews = relationship("CustomInterview", back_populates="candidate")


class InterviewTemplate(Base):
    __tablename__ = "interview_templates"

    id = Column(Integer, primary_key=True, index=True)
    template_key = Column(String, unique=True, index=True, nullable=False)
    title = Column(String, nullable=False)
    interview_type = Column(String, nullable=False, default="normal", index=True)
    company = Column(String, nullable=True, index=True)
    role_label = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    config_json = Column(Text, nullable=True)
    is_active = Column(String, nullable=False, default="yes", index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class CustomInterview(Base):
    __tablename__ = "custom_interviews"

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False, index=True)
    title = Column(String, nullable=False)
    target_role = Column(String, nullable=True)
    company = Column(String, nullable=True)
    interview_type = Column(String, nullable=False, default="normal", index=True)
    details_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)

    candidate = relationship("Candidate", back_populates="custom_interviews")


class InterviewSession(Base):
    __tablename__ = "interview_sessions"

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False, index=True)
    template_id = Column(Integer, ForeignKey("interview_templates.id"), nullable=True, index=True)
    custom_interview_id = Column(Integer, ForeignKey("custom_interviews.id"), nullable=True, index=True)
    interview_type = Column(String, nullable=False, default="normal", index=True)
    company = Column(String, nullable=True, index=True)
    role_key = Column(String, nullable=True)
    target_role = Column(String, nullable=True)
    session_title = Column(String, nullable=True)
    status = Column(String, nullable=False, default="prepared", index=True)
    next_action = Column(String, nullable=True)
    resume_profile_json = Column(Text, nullable=True)
    question_file_json = Column(Text, nullable=True)
    final_report_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    started_at = Column(DateTime, nullable=True)
    ended_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)
    chat_context_version = Column(Integer, nullable=False, default=1)
    report_generation_token = Column(String(64), nullable=True, index=True)
    report_generation_expires_at = Column(DateTime, nullable=True, index=True)


class InterviewEvent(Base):
    __tablename__ = "interview_events"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("interview_sessions.id"), nullable=False, index=True)
    event_type = Column(String, nullable=False, index=True)
    actor = Column(String, nullable=False, default="system")
    payload_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class InterviewRound(Base):
    __tablename__ = "interview_rounds"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("interview_sessions.id"), nullable=False, index=True)
    round_order = Column(Integer, nullable=False, default=1)
    round_key = Column(String, nullable=True)
    round_name = Column(String, nullable=True)
    round_mode = Column(String, nullable=False, default="normal")
    status = Column(String, nullable=False, default="planned")
    summary_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    ended_at = Column(DateTime, nullable=True)


class CandidateMemory(Base):
    __tablename__ = "candidate_memory"

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False, unique=True, index=True)
    strengths_json = Column(Text, nullable=True)
    weaknesses_json = Column(Text, nullable=True)
    improvement_areas_json = Column(Text, nullable=True)
    interview_count = Column(Integer, nullable=False, default=0)
    last_summary = Column(Text, nullable=True)
    behavior_summary = Column(Text, nullable=True)
    behavior_processing_token = Column(String(64), nullable=True)
    behavior_processing_expires_at = Column(DateTime, nullable=True)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class DsaAttempt(Base):
    __tablename__ = "dsa_attempts"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("interview_sessions.id"), nullable=False, index=True)
    question_id = Column(String, nullable=True, index=True)
    question_title = Column(String, nullable=True)
    language = Column(String, nullable=False, default="python")
    code_snapshot = Column(Text, nullable=True)
    explanation = Column(Text, nullable=True)
    run_count = Column(Integer, nullable=False, default=0)
    submit_count = Column(Integer, nullable=False, default=0)
    last_result_json = Column(Text, nullable=True)
    status = Column(String, nullable=False, default="active", index=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow, nullable=False)


class ResumeReview(Base):
    __tablename__ = "resume_reviews"

    id = Column(Integer, primary_key=True, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("interview_sessions.id"), nullable=True, index=True)
    target_role = Column(String, nullable=True)
    ats_score = Column(Float, nullable=False, default=0.0)
    extracted_json = Column(Text, nullable=True)
    suggestions_json = Column(Text, nullable=True)
    raw_review_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)


class UserBehaviorRaw(Base):
    __tablename__ = "user_behavior_raw"

    id = Column(Integer, primary_key=True, index=True)
    # Legacy Supabase column kept for compatibility with the current hosted table.
    # It mirrors candidate_id until the old user_id constraint is removed.
    user_id = Column(Integer, nullable=False, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False, index=True)
    session_id = Column(Integer, ForeignKey("interview_sessions.id"), nullable=True, index=True)
    interview_type = Column(String, nullable=True, index=True)
    observation_type = Column(String, nullable=False, default="turn_observation", index=True)
    raw_text = Column(Text, nullable=False)
    structured_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False, index=True)
    flushed_at = Column(DateTime, nullable=True, index=True)
    processing_token = Column(String(64), nullable=True)
    processing_started_at = Column(DateTime, nullable=True)


class PostInterviewChatChunk(Base):
    __tablename__ = "post_interview_chat_chunks"

    id = Column(Integer, primary_key=True, index=True)
    session_id = Column(Integer, ForeignKey("interview_sessions.id"), nullable=False, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id"), nullable=False, index=True)
    chunk_type = Column(String, nullable=False, index=True)
    chunk_text = Column(Text, nullable=False)
    metadata_json = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    last_accessed_at = Column(DateTime, default=datetime.utcnow, nullable=False)
    expires_at = Column(DateTime, nullable=False, index=True)
    context_version = Column(Integer, nullable=False, default=1, index=True)
