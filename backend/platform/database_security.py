"""Defense-in-depth for platform tables in Supabase's exposed public schema.

The browser talks to FastAPI rather than Supabase's Data API. These tables are
therefore intentionally unavailable to the ``anon`` and ``authenticated``
database roles; candidate ownership is enforced again in FastAPI queries.
"""

import logging

from sqlalchemy import text

from backend.database import engine

logger = logging.getLogger("interviewer.platform.security")

PLATFORM_TABLES = (
    "communities",
    "community_memberships",
    "community_posts",
    "community_comments",
    "community_reactions",
    "content_reports",
    "community_bans",
    "community_circles",
    "community_circle_memberships",
    "community_circle_invitations",
    "community_circle_messages",
    "events",
    "event_registrations",
    "placement_readiness_snapshots",
    "placement_readiness_dimensions",
    "career_plans",
    "career_evidence_items",
    "career_plan_milestones",
    "career_plan_progress_events",
    "career_diagnostics",
    "career_competency_states",
    "career_weekly_plans",
    "career_weekly_submissions",
    "career_weekly_assessments",
    "career_learning_events",
    "career_market_sources",
    "career_hiring_programmes",
    "career_market_collection_runs",
    "career_market_postings",
    "career_market_posting_changes",
    "career_market_skill_mentions",
    "career_market_pay_observations",
    "career_market_extraction_audits",
    "career_market_claims",
    "career_mission_assignments",
    "career_mission_submissions",
    "career_mission_peer_reviews",
    "career_proof_profiles",
    "candidate_leetcode_profiles",
    "leetcode_profile_snapshots",
    "leetcode_pattern_snapshots",
    "leetcode_recommendations",
    "candidate_github_profiles",
    "github_profile_snapshots",
    "github_recommendations",
)


def harden_platform_tables() -> None:
    """Enable RLS and revoke Data API roles after idempotent schema creation."""
    with engine.begin() as connection:
        available_roles = {
            row[0]
            for row in connection.execute(
                text("select rolname from pg_roles where rolname in ('anon', 'authenticated')")
            ).all()
        }
        for table_name in PLATFORM_TABLES:
            connection.execute(text(f'alter table public."{table_name}" enable row level security'))
            for role_name in available_roles:
                connection.execute(text(f'revoke all on table public."{table_name}" from "{role_name}"'))
    logger.info("[Startup] Hardened %s platform tables for backend-only access", len(PLATFORM_TABLES))
