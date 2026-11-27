from sqlalchemy import Column, DateTime, Index, Integer, String, Text, func
from sqlalchemy.dialects.postgresql import ARRAY

from backend.leetcode_database import LeetCodeBase


class InterviewQuestion(LeetCodeBase):
    __tablename__ = "interview_questions"

    question_id = Column(String, primary_key=True)
    question_text = Column(Text, nullable=False)
    round_type = Column(String, nullable=False, index=True)
    difficulty = Column(Integer, nullable=False, index=True)
    tags = Column(ARRAY(String), nullable=False, default=list)
    job_profiles = Column(ARRAY(String), nullable=False, default=list)
    company = Column(String, nullable=True, index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class TaggedInterviewQuestion(LeetCodeBase):
    """Curated non-LeetCode question bank used during interview preparation."""

    __tablename__ = "interview_questions_tagged"

    question_id = Column(String, primary_key=True)
    question_text = Column(Text, nullable=False)
    round_type = Column(String, nullable=False, index=True)
    difficulty = Column(Integer, nullable=False, index=True)
    tags = Column(ARRAY(String), nullable=False, default=list)
    job_profiles = Column(ARRAY(String), nullable=False, default=list)
    company = Column(String, nullable=True, index=True)
    role_tags = Column(ARRAY(String), nullable=False, default=list)
    company_asked_tags = Column(ARRAY(String), nullable=False, default=list)
    company_suggest_tags = Column(ARRAY(String), nullable=False, default=list)
    topics_tags = Column(ARRAY(String), nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)

    __table_args__ = (
        Index("ix_interview_questions_tagged_role_tags_gin", "role_tags", postgresql_using="gin"),
        Index("ix_interview_questions_tagged_company_asked_tags_gin", "company_asked_tags", postgresql_using="gin"),
        Index("ix_interview_questions_tagged_company_suggest_tags_gin", "company_suggest_tags", postgresql_using="gin"),
        Index("ix_interview_questions_tagged_topics_tags_gin", "topics_tags", postgresql_using="gin"),
        Index("ix_interview_questions_tagged_round_difficulty", "round_type", "difficulty"),
    )
