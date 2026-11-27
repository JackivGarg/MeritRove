from sqlalchemy import Column, DateTime, JSON, String, Text, func

from backend.leetcode_database import LeetCodeBase


class LeetCodeQuestion(LeetCodeBase):
    __tablename__ = "leetcode_questions"

    question_id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=False)
    difficulty = Column(String, nullable=True, index=True)
    content = Column(Text, nullable=True)
    followup = Column(Text, nullable=True)
    python_code = Column(Text, nullable=True)
    analysis = Column(Text, nullable=True)
    annotated_code = Column(Text, nullable=True)
    test_cases = Column(Text, nullable=True)
    source_file = Column(String, nullable=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class CompanyLeetCodeQuestions(LeetCodeBase):
    __tablename__ = "company_leetcode_questions"

    company = Column(String, primary_key=True, index=True)
    easy = Column(JSON, nullable=False, default=list)
    medium = Column(JSON, nullable=False, default=list)
    hard = Column(JSON, nullable=False, default=list)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)


class CuratedLeetCodeQuestion(LeetCodeBase):
    __tablename__ = "curated_leetcode_questions"

    question_id = Column(String, primary_key=True, index=True)
    title = Column(String, nullable=False)
    difficulty = Column(String, nullable=False, index=True)
    topics = Column(JSON, nullable=False, default=list)
    content = Column(Text, nullable=False)
    signature = Column(Text, nullable=True)
    examples = Column(JSON, nullable=False, default=list)
    constraints = Column(JSON, nullable=False, default=list)
    starter_code = Column(JSON, nullable=False, default=dict)
    test_cases = Column(JSON, nullable=False, default=dict)
    followup = Column(Text, nullable=True)
    is_active = Column(String, nullable=False, default="yes", index=True)
    created_at = Column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False)
