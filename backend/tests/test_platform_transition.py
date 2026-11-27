import unittest
import json
from datetime import datetime, timezone
from pathlib import Path

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api.paths import API_V1_PREFIX
from backend.community.models import Community, CommunityMembership, CommunityPost
from backend.community.routes import (
    create_comment,
    create_post,
    join_community,
    moderation_queue,
    report_content,
    resolve_report,
    update_reaction,
)
from backend.community.schemas import CommentCreate, ContentReportCreate, PostCreate, ReactionUpdate, ReportStatusUpdate
from backend.community.service import list_communities, list_posts, require_membership
from backend.database import Base
from backend.main import app
from backend.models import Candidate
from backend.readiness.service import build_readiness_payload
from backend.profile.schemas import ProfileUpdate


class PlatformTransitionTests(unittest.TestCase):
    def test_platform_routes_are_registered_under_canonical_api(self):
        documented_paths = set(app.openapi()["paths"])
        expected = {
            f"{API_V1_PREFIX}/readiness",
            f"{API_V1_PREFIX}/community",
            f"{API_V1_PREFIX}/community/{{slug}}",
            f"{API_V1_PREFIX}/events",
            f"{API_V1_PREFIX}/career/resume-review",
            f"{API_V1_PREFIX}/career/leetcode/review",
            f"{API_V1_PREFIX}/career/leetcode/connect",
            f"{API_V1_PREFIX}/career/github/review",
            f"{API_V1_PREFIX}/career/github/connect",
        }
        self.assertTrue(expected.issubset(documented_paths))

    def test_single_resume_review_does_not_invent_overall_score(self):
        payload = build_readiness_payload(
            interviews=[],
            resume_reviews=[{"id": 1, "ats_score": 72, "created_at": datetime.now(timezone.utc)}],
            dsa_attempts=[],
        )
        self.assertIsNone(payload["overall_score"])
        self.assertEqual(payload["confidence"], "not_enough_evidence")
        self.assertEqual(payload["dimensions"][0]["score"], 72)

    def test_ready_reports_and_verified_dsa_produce_bounded_dimensions(self):
        payload = build_readiness_payload(
            interviews=[{
                "id": 9,
                "completed_at": datetime.now(timezone.utc),
                "report": {"technical_score": 7.5, "behavioral_score": 8, "confidence_score": 6.5},
            }],
            resume_reviews=[{"id": 4, "ats_score": 82, "created_at": datetime.now(timezone.utc)}],
            dsa_attempts=[{"id": 2, "result": {"all_passed": True}, "created_at": datetime.now(timezone.utc)}],
        )
        self.assertIsNotNone(payload["overall_score"])
        self.assertGreaterEqual(payload["overall_score"], 0)
        self.assertLessEqual(payload["overall_score"], 100)
        scores = {row["key"]: row["score"] for row in payload["dimensions"]}
        self.assertEqual(scores["technical"], 75)
        self.assertEqual(scores["behavioral"], 80)
        self.assertEqual(scores["communication"], 65)
        self.assertEqual(scores["dsa"], 100)

    def test_timezone_aware_activity_dates_are_supported(self):
        now = datetime.now(timezone.utc)
        payload = build_readiness_payload(
            interviews=[
                {"id": index, "completed_at": now, "report": {"technical_score": 7}}
                for index in range(1, 4)
            ],
            resume_reviews=[],
            dsa_attempts=[],
        )
        consistency = next(row for row in payload["dimensions"] if row["key"] == "consistency")
        self.assertIsNotNone(consistency["score"])

    def test_unverified_leetcode_does_not_change_readiness(self):
        payload = build_readiness_payload(
            interviews=[],
            resume_reviews=[],
            dsa_attempts=[],
            leetcode_evidence={"connected": True, "verified": False, "username": "example"},
        )
        dsa = next(row for row in payload["dimensions"] if row["key"] == "dsa")
        self.assertIsNone(dsa["score"])
        self.assertEqual(payload["evidence"]["total"], 0)
        self.assertFalse(payload["evidence"]["leetcode"]["verified"])

    def test_verified_leetcode_contributes_one_auditable_source(self):
        payload = build_readiness_payload(
            interviews=[],
            resume_reviews=[],
            dsa_attempts=[],
            leetcode_evidence={
                "connected": True,
                "verified": True,
                "username": "example",
                "snapshot_id": 42,
                "profile_score": 68,
                "consistency_score": 55,
                "total_solved": 80,
                "last_synced_at": "2026-09-19T12:00:00",
            },
        )
        dsa = next(row for row in payload["dimensions"] if row["key"] == "dsa")
        self.assertEqual(dsa["score"], 68)
        self.assertEqual(payload["evidence"]["verified_leetcode_profiles"], 1)
        self.assertEqual(payload["evidence"]["sources"]["leetcode"][0]["snapshot_id"], 42)

    def test_unverified_github_does_not_change_readiness(self):
        payload = build_readiness_payload(
            interviews=[],
            resume_reviews=[],
            dsa_attempts=[],
            github_evidence={"connected": True, "verified": False, "username": "example"},
        )
        portfolio = next(row for row in payload["dimensions"] if row["key"] == "portfolio")
        self.assertIsNone(portfolio["score"])
        self.assertEqual(payload["evidence"]["total"], 0)
        self.assertFalse(payload["evidence"]["github"]["verified"])

    def test_verified_github_contributes_only_to_public_portfolio(self):
        payload = build_readiness_payload(
            interviews=[],
            resume_reviews=[],
            dsa_attempts=[],
            github_evidence={
                "connected": True,
                "verified": True,
                "username": "example",
                "snapshot_id": 77,
                "profile_score": 68,
                "owned_public_repos": 4,
                "active_repos": 2,
            },
        )
        scores = {row["key"]: row["score"] for row in payload["dimensions"]}
        self.assertEqual(scores["portfolio"], 68)
        self.assertIsNone(scores["dsa"])
        self.assertIsNone(scores["consistency"])
        self.assertEqual(payload["evidence"]["verified_github_profiles"], 1)
        self.assertEqual(payload["evidence"]["sources"]["github"][0]["snapshot_id"], 77)

    def test_readiness_payload_records_auditable_evidence_metadata(self):
        now = datetime.now(timezone.utc)
        payload = build_readiness_payload(
            interviews=[{"id": 1, "completed_at": now, "report": {"technical_score": 7, "behavioral_score": 6, "confidence_score": 7}}],
            resume_reviews=[{"id": 2, "ats_score": 76, "created_at": now}],
            dsa_attempts=[],
        )
        self.assertEqual(payload["algorithm_version"], "readiness-v5")
        self.assertIn("evidence_cutoff_at", payload)
        self.assertEqual(payload["evidence"]["sources"]["interviews"][0]["id"], 1)
        self.assertEqual(payload["recommendation"]["route"], "custom")

    def test_profile_update_rejects_blank_names_and_normalizes_targets(self):
        profile = ProfileUpdate(name=" Student ", target_roles=[" Backend Engineer ", "backend engineer", "Data Analyst"])
        self.assertEqual(profile.name, "Student")
        self.assertEqual(profile.target_roles, ["Backend Engineer", "Data Analyst"])
        with self.assertRaises(ValueError):
            ProfileUpdate(name="   ")

    def test_community_membership_is_candidate_scoped(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        db = sessionmaker(bind=engine)()
        try:
            student = Candidate(name="Student", email="student@example.test", password="hash", role="candidate")
            community = Community(slug="testing", name="Testing", description="Test space", category="Practice")
            db.add_all([student, community])
            db.commit()
            self.assertFalse(list_communities(db, student.id)[0]["joined"])
            with self.assertRaises(HTTPException):
                require_membership(db, community.id, student.id)
            db.add(CommunityMembership(community_id=community.id, candidate_id=student.id))
            db.commit()
            self.assertTrue(list_communities(db, student.id)[0]["joined"])
        finally:
            db.close()
            engine.dispose()

    def test_community_mvp_flow_and_admin_report_queue(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        db = sessionmaker(bind=engine)()
        try:
            student = Candidate(name="Student", email="flow@example.test", password="hash", role="candidate")
            admin = Candidate(name="Admin", email="admin@example.test", password="hash", role="admin")
            community = Community(slug="flow", name="Flow", description="Flow test", category="Practice")
            db.add_all([student, admin, community])
            db.commit()
            join_community("flow", db, (student, "candidate"))
            post = create_post("flow", PostCreate(title="Useful question", body="How should I explain this approach?"), db, (student, "candidate"))
            comment = create_comment(post["id"], CommentCreate(body="Start with the invariant."), db, (student, "candidate"))
            reaction = update_reaction(post["id"], ReactionUpdate(reaction_type="like", active=True), db, (student, "candidate"))
            report = report_content(ContentReportCreate(post_id=post["id"], reason="Please review this post."), db, (student, "candidate"))
            queue = moderation_queue(db, (admin, "admin"))
            self.assertEqual(comment["post_id"], post["id"])
            self.assertTrue(reaction["active"])
            self.assertEqual(queue["reports"][0]["id"], report["id"])
            resolved = resolve_report(report["id"], ReportStatusUpdate(status="reviewed"), db, (admin, "admin"))
            self.assertEqual(resolved["status"], "reviewed")
        finally:
            db.close()
            engine.dispose()

    def test_community_feed_uses_keyset_cursor_and_marks_owned_posts(self):
        engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(engine)
        db = sessionmaker(bind=engine)()
        try:
            student = Candidate(name="Student", email="cursor@example.test", password="hash", role="candidate")
            community = Community(slug="cursor", name="Cursor", description="Test feed", category="Practice")
            db.add_all([student, community])
            db.commit()
            db.add(CommunityMembership(community_id=community.id, candidate_id=student.id))
            db.add_all([
                CommunityPost(community_id=community.id, author_id=student.id, title="First post", body="First post body", tags_json=json.dumps(["dsa"])),
                CommunityPost(community_id=community.id, author_id=student.id, title="Second post", body="Second post body", tags_json=json.dumps(["resume"])),
            ])
            db.commit()
            first_page = list_posts(db, community, student.id, limit=1)
            self.assertEqual(first_page["posts"][0]["title"], "Second post")
            self.assertEqual(first_page["posts"][0]["tags"], ["resume"])
            self.assertTrue(first_page["posts"][0]["is_owner"])
            self.assertIsNotNone(first_page["next_cursor"])
            second_page = list_posts(db, community, student.id, limit=1, before_id=first_page["next_cursor"])
            self.assertEqual(second_page["posts"][0]["title"], "First post")
        finally:
            db.close()
            engine.dispose()

    def test_supabase_migration_enables_rls_and_revokes_data_api_roles(self):
        project_root = Path(__file__).resolve().parents[2]
        migrations = list((project_root / "supabase" / "migrations").glob("*_platform_transition.sql"))
        self.assertEqual(len(migrations), 1)
        sql = migrations[0].read_text(encoding="utf-8").lower()
        self.assertIn("alter table public.community_posts enable row level security", sql)
        self.assertIn("revoke all on table public.placement_readiness_snapshots from anon, authenticated", sql)


if __name__ == "__main__":
    unittest.main()
