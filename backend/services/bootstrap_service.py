"""Startup checks and seed data for the current Interviewer product.

This keeps schema and seed side effects out of module imports. Production can
disable automatic schema creation and manage the same tables with migrations.
"""

from __future__ import annotations

import json
import logging
import os
import time
from datetime import datetime, timedelta

from sqlalchemy import text
from sqlalchemy.exc import OperationalError

from backend.auth import get_password_hash
from backend.core.config import settings
from backend.database import Base, SessionLocal, engine
from backend.leetcode_database import LeetCodeBase, leetcode_engine
from backend import leetcode_models  # noqa: F401 - registers LeetCodeBase models
from backend.models import Candidate, InterviewTemplate
from backend.career import planner_models as career_planner_models  # noqa: F401 - register Career Planner ORM models
from backend.career import learning_models as career_learning_models  # noqa: F401 - register Career weekly learning ORM models
from backend.career import market_models as career_market_models  # noqa: F401 - register reviewed market ORM models
from backend.career import market_intelligence_models as career_market_intelligence_models  # noqa: F401 - register source-panel observations
from backend.career import mission_models as career_mission_models  # noqa: F401 - register Career Mission ORM models
from backend.career import leetcode_models as career_leetcode_models  # noqa: F401 - register Career LeetCode Review ORM models
from backend.career import github_models as career_github_models  # noqa: F401 - register Career GitHub Review ORM models
from backend.community.models import Community
from backend.events.models import PlatformEvent
from backend.platform.database_security import harden_platform_tables
from backend.readiness import models as readiness_models  # noqa: F401 - register readiness ORM models
from backend.services.cache_service import cache_service

logger = logging.getLogger("interviewer.bootstrap")


INTERVIEW_TEMPLATES = (
    {
        "template_key": "normal_general",
        "title": "General Interview",
        "interview_type": "normal",
        "description": "A standard verbal mock interview.",
        "topics": [
            {"topic": "Technical Background", "level": "intermediate", "difficulty": "medium"},
            {"topic": "Problem Solving", "level": "intermediate", "difficulty": "medium"},
            {"topic": "Communication", "level": "fresher", "difficulty": "easy"},
        ],
    },
    {
        "template_key": "hybrid_general",
        "title": "Hybrid Interview",
        "interview_type": "hybrid",
        "description": "Verbal interview with a required DSA segment.",
        "topics": [
            {"topic": "Role Fit", "level": "intermediate", "difficulty": "medium"},
            {"topic": "DSA Problem Solving", "level": "intermediate", "difficulty": "medium"},
            {"topic": "Behavioral Signals", "level": "intermediate", "difficulty": "medium"},
        ],
    },
    {
        "template_key": "leetcode_general",
        "title": "LeetCode DSA Interview",
        "interview_type": "leetcode",
        "description": "A DSA-only interview with the coding workspace.",
        "topics": [
            {"topic": "Approach", "level": "intermediate", "difficulty": "medium"},
            {"topic": "Correctness", "level": "intermediate", "difficulty": "medium"},
            {"topic": "Complexity and Edge Cases", "level": "advanced", "difficulty": "hard"},
        ],
    },
    {
        "template_key": "google_company",
        "title": "Google Company Mode",
        "interview_type": "company",
        "company": "google",
        "description": "Round-wise Google-style interview practice.",
        "topics": [
            {"topic": "Technical / DSA", "level": "advanced", "difficulty": "hard"},
            {"topic": "Role Technical / Design", "level": "advanced", "difficulty": "hard"},
            {"topic": "Googleyness & Leadership", "level": "intermediate", "difficulty": "medium"},
        ],
    },
    {
        "template_key": "amazon_company",
        "title": "Amazon Company Mode",
        "interview_type": "company",
        "company": "amazon",
        "description": "Round-wise Amazon-style interview practice.",
        "topics": [
            {"topic": "Technical / DSA", "level": "advanced", "difficulty": "hard"},
            {"topic": "Technical Depth", "level": "advanced", "difficulty": "hard"},
            {"topic": "Leadership Principles", "level": "advanced", "difficulty": "hard"},
        ],
    },
    {
        "template_key": "microsoft_company",
        "title": "Microsoft Company Mode",
        "interview_type": "company",
        "company": "microsoft",
        "description": "Round-wise Microsoft-style interview practice.",
        "topics": [
            {"topic": "Technical / DSA", "level": "intermediate", "difficulty": "medium"},
            {"topic": "Technical / Design Discussion", "level": "intermediate", "difficulty": "medium"},
            {"topic": "Collaboration / Growth Mindset", "level": "intermediate", "difficulty": "medium"},
        ],
    },
)


def initialize_database() -> None:
    """Connect to Postgres and optionally create the current schema in development."""
    max_attempts = 3
    for attempt in range(1, max_attempts + 1):
        try:
            if settings.database_auto_create_schema:
                Base.metadata.create_all(bind=engine)
                harden_platform_tables()
                if leetcode_engine is not None:
                    LeetCodeBase.metadata.create_all(bind=leetcode_engine)
                logger.info("[Startup] Current Supabase/Postgres schema created or verified")
            else:
                with engine.connect() as connection:
                    connection.execute(text("select 1"))
                logger.info("[Startup] Supabase/Postgres connection verified; schema auto-create is disabled")
            return
        except OperationalError as exc:
            sqlstate = getattr(getattr(exc, "orig", None), "sqlstate", None)
            if attempt < max_attempts and (not sqlstate or sqlstate.startswith(("08", "57"))):
                delay_seconds = 2 * attempt
                logger.warning(
                    "[Startup] Supabase/Postgres connection attempt %s/%s failed "
                    "(%s, SQLSTATE=%s); retrying in %ss",
                    attempt, max_attempts, type(exc.orig).__name__, sqlstate or "unavailable", delay_seconds,
                )
                time.sleep(delay_seconds)
                continue
            logger.error(
                "[Startup] Could not connect to Supabase/Postgres after %s attempt(s) "
                "(%s, SQLSTATE=%s). Verify the Shared Pooler session-mode URL with "
                "venv\\Scripts\\python scripts\\check_db_connection.py",
                attempt, type(exc.orig).__name__, sqlstate or "unavailable",
            )
            raise RuntimeError(
                "Database connection failed. Verify DATABASE_URL or SUPABASE_DATABASE_URL and the selected "
                "Supabase connection mode."
            ) from exc


def seed_current_product_data() -> None:
    """Seed controlled platform catalogs and current interview templates."""
    if not settings.database_seed_defaults:
        logger.info("[Startup] Default data seeding is disabled")
        return
    _seed_admin()
    _seed_templates()
    _seed_communities()
    _seed_community_activity()
    _seed_events()


def _seed_admin() -> None:
    password = os.getenv("JACKIV_ADMIN_PASSWORD", "").strip()
    if not password:
        logger.warning("[Startup] JACKIV_ADMIN_PASSWORD not set; Jackiv admin seed skipped")
        return
    db = SessionLocal()
    try:
        admin = db.query(Candidate).filter(Candidate.email == "Jackiv").first()
        if not admin:
            db.add(
                Candidate(
                    name="Jackiv",
                    email="Jackiv",
                    password=get_password_hash(password),
                    role="admin",
                )
            )
            db.commit()
            logger.info("[Startup] Jackiv admin candidate account created")
    finally:
        db.close()


def _seed_templates() -> None:
    db = SessionLocal()
    try:
        for item in INTERVIEW_TEMPLATES:
            existing = db.query(InterviewTemplate).filter(
                InterviewTemplate.template_key == item["template_key"]
            ).first()
            payload = json.dumps(item, ensure_ascii=False)
            if existing:
                existing.title = item["title"]
                existing.interview_type = item["interview_type"]
                existing.company = item.get("company")
                existing.description = item.get("description")
                existing.config_json = payload
            else:
                db.add(
                    InterviewTemplate(
                        template_key=item["template_key"],
                        title=item["title"],
                        interview_type=item["interview_type"],
                        company=item.get("company"),
                        description=item.get("description"),
                        config_json=payload,
                    )
                )
        db.commit()
        cache_service.delete(cache_service.key("templates"))
    finally:
        db.close()


COMMUNITY_SEEDS = (
    ("ai-ml", "AI / ML", "Discuss machine learning projects, research, and interview preparation.", "Technology", "#6d5ce7"),
    ("dsa", "DSA", "Practise problem solving, share approaches, and learn from edge cases.", "Practice", "#1d6fcb"),
    ("placements", "Placements", "Placement preparation, timelines, resources, and peer accountability.", "Career", "#0f8c68"),
    ("bennett-careers", "Bennett Careers", "Campus-specific career updates, discussions, and opportunities.", "Campus", "#b26a21"),
)

# These are clearly named guide accounts, created only while development seed
# data is enabled. They make a fresh local prototype feel inhabited without
# using a real student's identity or a reusable login password.
COMMUNITY_GUIDES = (
    {
        "email": "maya.guide@community.example.invalid",
        "name": "Maya · Community Guide",
        "skills": "Python, SQL, TensorFlow, ML evaluation",
        "roles": ["ML Engineer", "Data Scientist"],
        "degree": "B.Tech CSE",
        "graduation_year": 2027,
    },
    {
        "email": "arjun.guide@community.example.invalid",
        "name": "Arjun · Community Guide",
        "skills": "DSA, C++, Python, problem solving",
        "roles": ["Software Engineer"],
        "degree": "B.Tech CSE",
        "graduation_year": 2026,
    },
    {
        "email": "sana.guide@community.example.invalid",
        "name": "Sana · Community Guide",
        "skills": "React, TypeScript, product design, Git",
        "roles": ["Frontend Developer"],
        "degree": "B.Tech IT",
        "graduation_year": 2027,
    },
    {
        "email": "kabir.guide@community.example.invalid",
        "name": "Kabir · Community Guide",
        "skills": "Resume writing, SQL, placement preparation, communication",
        "roles": ["Data Analyst"],
        "degree": "B.Tech CSE",
        "graduation_year": 2026,
    },
)

COMMUNITY_POST_SEEDS = (
    (
        "ai-ml",
        "maya.guide@community.example.invalid",
        "How I turned a notebook into an interview-ready ML story",
        "The strongest shift for me was treating the model as one part of a product. I now explain the user decision, a simple baseline, one metric, a failure case, and what I would improve next. What is the one part of your project you still cannot explain clearly?",
        ("machine-learning", "portfolio", "project"),
        "arjun.guide@community.example.invalid",
        "The failure-case note is what makes a small project feel credible. I add it before polishing the demo.",
    ),
    (
        "ai-ml",
        "maya.guide@community.example.invalid",
        "A small evaluation checklist before calling an ML project done",
        "Before shipping, I write down the baseline, evaluation split, metric, a confusing example, and the limit of the current data. It takes twenty minutes and gives you a much better interview explanation.",
        ("ml-evaluation", "learning", "projects"),
        "sana.guide@community.example.invalid",
        "This is useful even for a frontend demo: define what success means before building more features.",
    ),
    (
        "dsa",
        "arjun.guide@community.example.invalid",
        "A simple rule for catching edge cases before you submit",
        "After the main approach works, I force myself to name the empty input, one-element input, duplicate values, and the largest constraint. If I cannot say what happens in each case, I am not ready to submit.",
        ("dsa", "edge-cases", "leetcode"),
        "maya.guide@community.example.invalid",
        "I keep a tiny template for this beside the editor. It made reviews far more useful too.",
    ),
    (
        "dsa",
        "arjun.guide@community.example.invalid",
        "Looking for a realistic three-day DSA rhythm",
        "My current experiment is one new problem, one old revision problem, then a five-minute explanation out loud. It is less glamorous than a huge sheet, but it is easier to sustain. What rhythm has worked for you?",
        ("dsa", "consistency", "accountability"),
        "kabir.guide@community.example.invalid",
        "The explanation part is underrated. It exposes gaps that a green submission can hide.",
    ),
    (
        "placements",
        "kabir.guide@community.example.invalid",
        "A placement plan should have proof, not only topics",
        "Instead of writing 'learn SQL' on my weekly plan, I now add a visible output: one query set, a project note, a mock interview recording, or a reviewed resume bullet. It makes progress easier to discuss and improve.",
        ("placements", "roadmap", "proof-of-work"),
        "sana.guide@community.example.invalid",
        "This also makes it much easier to ask a mentor for focused feedback.",
    ),
    (
        "placements",
        "kabir.guide@community.example.invalid",
        "What would make a peer review genuinely useful?",
        "I am collecting a lightweight format: one strength, one unclear point, one next action. It keeps feedback specific without turning the review into a vague rating.",
        ("feedback", "placements", "community"),
        "maya.guide@community.example.invalid",
        "A time limit helps too. Ten focused minutes is better than a vague promise to review later.",
    ),
    (
        "bennett-careers",
        "sana.guide@community.example.invalid",
        "Share an opportunity with enough context to act on it",
        "A useful campus post should include the source, deadline, who it is relevant for, and one sentence on why it matters. That makes the feed more actionable than a forwarded screenshot.",
        ("campus", "opportunity", "placements"),
        "kabir.guide@community.example.invalid",
        "Yes—please add the source link or office name so people can verify it before sharing.",
    ),
    (
        "bennett-careers",
        "sana.guide@community.example.invalid",
        "Want a small accountability circle for this week?",
        "I am trying a simple loop: Monday goals, Wednesday blocker check, Sunday proof of what shipped. Small groups make it easier to keep commitments realistic.",
        ("accountability", "campus", "circles"),
        "arjun.guide@community.example.invalid",
        "A shared proof board would make this even better than a generic study group.",
    ),
)

CIRCLE_SEEDS = (
    {
        "name": "Applied ML Builders",
        "motto": "Turn one real ML project into evidence you can explain under pressure.",
        "description": "A small peer studio for building, evaluating, and presenting applied ML work. Bring a baseline, show a limitation, and leave with a stronger project story.",
        "owner_email": "maya.guide@community.example.invalid",
        "member_emails": ("kabir.guide@community.example.invalid",),
        "requirements": {"target_roles": ["ML Engineer"], "skills": ["Python"], "min_readiness_score": 45},
        "message": "This week: share one evaluation metric and one failure case from a project you own.",
    },
    {
        "name": "Daily DSA Sprints",
        "motto": "Build calm problem-solving consistency, one visible explanation at a time.",
        "description": "For students who want short, repeatable DSA practice with peer accountability. We value clean reasoning, revisions, and edge cases more than a daily streak screenshot.",
        "owner_email": "arjun.guide@community.example.invalid",
        "member_emails": ("maya.guide@community.example.invalid", "sana.guide@community.example.invalid"),
        "requirements": {"min_leetcode_solved": 40},
        "message": "Today’s prompt: explain how you would test your last accepted solution before looking at the editorial.",
    },
    {
        "name": "Frontend Proof Lab",
        "motto": "Ship thoughtful interfaces and learn to explain the product decisions behind them.",
        "description": "A focused build group for React and product-minded frontend work. Members exchange project feedback, UX tradeoffs, and practical portfolio polish.",
        "owner_email": "sana.guide@community.example.invalid",
        "member_emails": ("arjun.guide@community.example.invalid",),
        "requirements": {"target_roles": ["Frontend Developer"], "skills": ["React"]},
        "message": "Bring one screen that works and one decision you are still uncertain about—we will review the decision, not only the pixels.",
    },
    {
        "name": "Portfolio Proof Circle",
        "motto": "Make your public work easy for a recruiter or mentor to trust.",
        "description": "A peer group for turning repositories and project work into clear portfolio evidence: readable READMEs, demos, commits, tradeoffs, and honest limitations.",
        "owner_email": "kabir.guide@community.example.invalid",
        "member_emails": ("maya.guide@community.example.invalid", "sana.guide@community.example.invalid"),
        "requirements": {"min_github_score": 35, "min_github_repositories": 2},
        "message": "First check-in: paste the sentence that explains who your project is for and what changed because of it.",
    },
    {
        "name": "Placement Systems Club",
        "motto": "Replace isolated preparation with a system you can actually maintain.",
        "description": "Open to students who want a healthier preparation rhythm. Share a weekly plan, a useful resource, or a blocker—and leave with one concrete next action.",
        "owner_email": "kabir.guide@community.example.invalid",
        "member_emails": ("arjun.guide@community.example.invalid",),
        "requirements": {},
        "message": "Start simple: share one outcome you want visible by Sunday, not a long list of topics to consume.",
    },
)


def _seed_communities() -> None:
    db = SessionLocal()
    try:
        for slug, name, description, category, accent_color in COMMUNITY_SEEDS:
            row = db.query(Community).filter(Community.slug == slug).first()
            if not row:
                db.add(Community(
                    slug=slug,
                    name=name,
                    description=description,
                    category=category,
                    accent_color=accent_color,
                ))
        db.commit()
    finally:
        db.close()


def _seed_community_activity() -> None:
    """Populate a fresh local prototype with helpful, idempotent starter activity."""
    # Keep development-only dependencies close to the development-only seed so
    # the regular bootstrap path is not coupled to optional product features.
    import secrets

    from backend.community.circle_vector_service import queue_public_circles_index
    from backend.community.models import (
        CommunityCircle,
        CommunityCircleMembership,
        CommunityCircleMessage,
        CommunityComment,
        CommunityMembership,
        CommunityPost,
        CommunityReaction,
    )

    db = SessionLocal()
    try:
        guides: dict[str, Candidate] = {}
        for seed in COMMUNITY_GUIDES:
            candidate = db.query(Candidate).filter(Candidate.email == seed["email"]).first()
            if not candidate:
                candidate = Candidate(
                    name=seed["name"],
                    email=seed["email"],
                    password=get_password_hash(secrets.token_urlsafe(32)),
                    role="candidate",
                    skills=seed["skills"],
                    target_roles_json=json.dumps(seed["roles"]),
                    degree=seed["degree"],
                    graduation_year=seed["graduation_year"],
                    bio="Community starter content account for the local prototype.",
                )
                db.add(candidate)
                db.flush()
            guides[seed["email"]] = candidate

        communities = {row.slug: row for row in db.query(Community).filter(Community.slug.in_([item[0] for item in COMMUNITY_SEEDS])).all()}
        for community in communities.values():
            for guide in guides.values():
                existing_membership = db.query(CommunityMembership).filter(
                    CommunityMembership.community_id == community.id,
                    CommunityMembership.candidate_id == guide.id,
                ).first()
                if not existing_membership:
                    db.add(CommunityMembership(community_id=community.id, candidate_id=guide.id))

        seeded_posts: list[tuple[CommunityPost, Candidate, Candidate, str]] = []
        for slug, author_email, title, body, tags, commenter_email, comment in COMMUNITY_POST_SEEDS:
            community = communities.get(slug)
            author = guides[author_email]
            commenter = guides[commenter_email]
            if not community:
                continue
            post = db.query(CommunityPost).filter(
                CommunityPost.community_id == community.id,
                CommunityPost.author_id == author.id,
                CommunityPost.title == title,
            ).first()
            if not post:
                post = CommunityPost(
                    community_id=community.id,
                    author_id=author.id,
                    title=title,
                    body=body,
                    tags_json=json.dumps(tags),
                )
                db.add(post)
                db.flush()
            seeded_posts.append((post, author, commenter, comment))

        for post, author, commenter, comment in seeded_posts:
            existing_comment = db.query(CommunityComment).filter(
                CommunityComment.post_id == post.id,
                CommunityComment.author_id == commenter.id,
                CommunityComment.body == comment,
            ).first()
            if not existing_comment:
                db.add(CommunityComment(post_id=post.id, author_id=commenter.id, body=comment))
            existing_reaction = db.query(CommunityReaction).filter(
                CommunityReaction.post_id == post.id,
                CommunityReaction.candidate_id == commenter.id,
                CommunityReaction.reaction_type == "like",
            ).first()
            if not existing_reaction:
                db.add(CommunityReaction(post_id=post.id, candidate_id=commenter.id, reaction_type="like"))
            # A second guide likes each seed thread when possible, so cards do
            # not resemble an empty, just-created forum.
            second_reactor = next((guide for guide in guides.values() if guide.id not in {author.id, commenter.id}), None)
            if second_reactor and not db.query(CommunityReaction).filter(
                CommunityReaction.post_id == post.id,
                CommunityReaction.candidate_id == second_reactor.id,
                CommunityReaction.reaction_type == "like",
            ).first():
                db.add(CommunityReaction(post_id=post.id, candidate_id=second_reactor.id, reaction_type="like"))

        public_circles: list[CommunityCircle] = []
        for seed in CIRCLE_SEEDS:
            owner = guides[seed["owner_email"]]
            circle = db.query(CommunityCircle).filter(
                CommunityCircle.owner_id == owner.id,
                CommunityCircle.name == seed["name"],
            ).first()
            if not circle:
                circle = CommunityCircle(
                    owner_id=owner.id,
                    name=seed["name"],
                    motto=seed["motto"],
                    description=seed["description"],
                    visibility="public",
                    requirements_json=json.dumps(seed["requirements"]),
                )
                db.add(circle)
                db.flush()
            public_circles.append(circle)
            owner_membership = db.query(CommunityCircleMembership).filter(
                CommunityCircleMembership.circle_id == circle.id,
                CommunityCircleMembership.candidate_id == owner.id,
            ).first()
            if not owner_membership:
                db.add(CommunityCircleMembership(
                    circle_id=circle.id,
                    candidate_id=owner.id,
                    member_role="owner",
                    join_source="created",
                ))
            for member_email in seed["member_emails"]:
                member = guides[member_email]
                membership = db.query(CommunityCircleMembership).filter(
                    CommunityCircleMembership.circle_id == circle.id,
                    CommunityCircleMembership.candidate_id == member.id,
                ).first()
                if not membership:
                    db.add(CommunityCircleMembership(circle_id=circle.id, candidate_id=member.id, join_source="added"))
            existing_message = db.query(CommunityCircleMessage).filter(
                CommunityCircleMessage.circle_id == circle.id,
                CommunityCircleMessage.author_id == owner.id,
                CommunityCircleMessage.body == seed["message"],
            ).first()
            if not existing_message:
                db.add(CommunityCircleMessage(circle_id=circle.id, author_id=owner.id, body=seed["message"]))

        db.commit()
        # This does nothing until UPSTASH_VECTOR_REST_URL/TOKEN are supplied.
        queue_public_circles_index(public_circles)
    finally:
        db.close()


EVENT_SEEDS = (
    ("resume-review-clinic", "Resume Review Clinic", "Bring a current resume and leave with clearer, evidence-led bullet points.", "Resume clinic", 10, 90, "Career Studio", False),
    ("ai-interview-practice-day", "AI Interview Practice Day", "A focused practice block for technical and behavioural interview rounds.", "Interview practice", 18, 120, "Online", True),
    ("alumni-career-ama", "Alumni Career AMA", "Ask alumni about placement preparation, early-career choices, and interview lessons.", "Alumni session", 28, 75, "Campus Auditorium", False),
)


def _seed_events() -> None:
    db = SessionLocal()
    try:
        now = datetime.utcnow()
        for slug, title, description, event_type, days_out, duration_minutes, location, is_virtual in EVENT_SEEDS:
            row = db.query(PlatformEvent).filter(PlatformEvent.slug == slug).first()
            if not row:
                starts_at = now + timedelta(days=days_out)
                db.add(PlatformEvent(
                    slug=slug,
                    title=title,
                    description=description,
                    event_type=event_type,
                    starts_at=starts_at,
                    ends_at=starts_at + timedelta(minutes=duration_minutes),
                    location=location,
                    is_virtual=is_virtual,
                    status="upcoming",
                ))
        db.commit()
    finally:
        db.close()
