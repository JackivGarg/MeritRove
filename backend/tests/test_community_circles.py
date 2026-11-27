from pathlib import Path
import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from backend.api.paths import API_V1_PREFIX
from backend.api.router import api_router
from backend.community.circle_routes import (
    accept_private_invitation,
    add_circle_member,
    circle_detail,
    create_circle,
    create_circle_message,
    invite_to_private_circle,
    join_circle,
    list_circles,
    remove_circle_member,
)
from backend.community.circle_schemas import CircleCreate, CircleInvite, CircleMemberAdd, CircleMessageCreate
from backend.community.circle_service import evaluate_eligibility, requirement_labels
from backend.community.models import (
    CommunityCircle,
    CommunityCircleInvitation,
    CommunityCircleMembership,
    CommunityCircleMessage,
)
from backend.career.leetcode_models import CandidateLeetCodeProfile, LeetCodeProfileSnapshot
from backend.models import Candidate
from backend.readiness.models import PlacementReadinessSnapshot


class CommunityCircleTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Candidate.__table__.create(self.engine)
        PlacementReadinessSnapshot.__table__.create(self.engine)
        CandidateLeetCodeProfile.__table__.create(self.engine)
        LeetCodeProfileSnapshot.__table__.create(self.engine)
        CommunityCircle.__table__.create(self.engine)
        CommunityCircleMembership.__table__.create(self.engine)
        CommunityCircleInvitation.__table__.create(self.engine)
        CommunityCircleMessage.__table__.create(self.engine)
        self.session = sessionmaker(bind=self.engine)()
        self.owner = self._candidate("Owner", "owner@example.test", "Python, SQL", ["Data Analyst"], "B.Tech CSE", 2027)
        self.eligible = self._candidate("Eligible", "eligible@example.test", "Python, SQL, Tableau", ["Data Analyst"], "B.Tech CSE", 2027)
        self.ineligible = self._candidate("Ineligible", "ineligible@example.test", "Java", ["Backend Engineer"], "B.Tech CSE", 2027)
        self.invited = self._candidate("Invited", "invited@example.test", "Java", [], "B.Tech CSE", 2027)
        self.outsider = self._candidate("Outsider", "outsider@example.test", "Python", [], "B.Tech CSE", 2027)
        self.session.add_all([self.owner, self.eligible, self.ineligible, self.invited, self.outsider])
        self.session.commit()
        self.session.add_all([
            self._readiness(self.owner.id, 80),
            self._readiness(self.eligible.id, 75),
            self._readiness(self.ineligible.id, 42),
        ])
        self.session.commit()

    def tearDown(self):
        self.session.close()
        self.engine.dispose()

    def _candidate(self, name, email, skills, roles, degree, graduation_year):
        return Candidate(
            name=name,
            email=email,
            password="not-used-in-this-test",
            role="candidate",
            skills=skills,
            target_roles_json=str(roles).replace("'", '"'),
            degree=degree,
            graduation_year=graduation_year,
        )

    def _readiness(self, candidate_id, score):
        return PlacementReadinessSnapshot(
            candidate_id=candidate_id,
            overall_score=score,
            confidence="medium",
            evidence_count=2,
            source_fingerprint=f"candidate-{candidate_id}",
        )

    def _create(self, visibility="public"):
        requirements = {
            "target_roles": ["Data Analyst"],
            "skills": ["Python", "SQL"],
            "degrees": ["B.Tech"],
            "min_graduation_year": 2026,
            "max_graduation_year": 2028,
            "min_readiness_score": 60,
        } if visibility == "public" else {}
        response = create_circle(
            CircleCreate.model_validate({
                "name": f"{visibility.title()} circle",
                "motto": "Build consistently together",
                "description": "A focused group for students who want accountable progress.",
                "visibility": visibility,
                "requirements": requirements,
            }),
            self.session,
            (self.owner, "candidate"),
        )
        return response["circle"]

    def _connect_verified_leetcode(self, candidate: Candidate, *, score: float, solved: int):
        profile = CandidateLeetCodeProfile(
            candidate_id=candidate.id,
            username=f"{candidate.name.lower()}-leetcode",
            is_verified=True,
        )
        self.session.add(profile)
        self.session.flush()
        self.session.add(LeetCodeProfileSnapshot(
            profile_id=profile.id,
            candidate_id=candidate.id,
            source_fingerprint=f"{candidate.id}-{score}-{solved}",
            profile_score=score,
            total_solved=solved,
            profile_json="{}",
            analytics_json="{}",
        ))
        self.session.commit()

    def test_public_eligibility_is_visible_and_enforced_at_join(self):
        circle = self._create()
        catalog = list_circles("eligible", "public", "", self.session, (self.eligible, "candidate"))
        self.assertEqual([item["id"] for item in catalog["circles"]], [circle["id"]])
        self.assertTrue(catalog["circles"][0]["can_join"])

        with self.assertRaises(HTTPException) as denied:
            join_circle(circle["id"], self.session, (self.ineligible, "candidate"))
        self.assertEqual(denied.exception.status_code, 403)

        joined = join_circle(circle["id"], self.session, (self.eligible, "candidate"))
        self.assertTrue(joined["joined"])
        self.assertEqual(joined["circle"]["member_role"], "member")
        created = create_circle_message(circle["id"], CircleMessageCreate(body="I have shared this week's SQL practice plan."), self.session, (self.eligible, "candidate"))
        self.assertEqual(created["message"]["author_name"], "Eligible")

    def test_private_circle_is_hidden_until_invited_and_creator_can_manage_members(self):
        circle = self._create("private")
        with self.assertRaises(HTTPException) as hidden:
            circle_detail(circle["id"], self.session, (self.outsider, "candidate"))
        self.assertEqual(hidden.exception.status_code, 404)

        invited = invite_to_private_circle(circle["id"], CircleInvite(email=self.invited.email), self.session, (self.owner, "candidate"))
        self.assertTrue(invited["invited"])
        preview = circle_detail(circle["id"], self.session, (self.invited, "candidate"))["circle"]
        self.assertTrue(preview["invited"])
        self.assertFalse(preview["can_collaborate"])

        accepted = accept_private_invitation(circle["id"], self.session, (self.invited, "candidate"))
        self.assertEqual(accepted["circle"]["member_role"], "member")
        added = add_circle_member(circle["id"], CircleMemberAdd(email=self.outsider.email), self.session, (self.owner, "candidate"))
        self.assertTrue(added["added"])
        removed = remove_circle_member(circle["id"], self.outsider.id, self.session, (self.owner, "candidate"))
        self.assertTrue(removed["removed"])

    def test_verified_leetcode_can_be_a_public_circle_condition(self):
        self._connect_verified_leetcode(self.eligible, score=72, solved=140)
        created = create_circle(
            CircleCreate.model_validate({
                "name": "LeetCode sprint circle",
                "motto": "Build interview consistency together",
                "description": "A focused peer group for regular problem solving.",
                "visibility": "public",
                "requirements": {
                    "min_leetcode_score": 65,
                    "min_leetcode_solved": 100,
                },
            }),
            self.session,
            (self.owner, "candidate"),
        )["circle"]

        eligible_catalog = list_circles("eligible", "public", "", self.session, (self.eligible, "candidate"))
        self.assertEqual([item["id"] for item in eligible_catalog["circles"]], [created["id"]])
        self.assertIn("LeetCode score 65+", created["requirement_labels"])
        self.assertIn("LeetCode solved 100+", created["requirement_labels"])

        blocked_catalog = list_circles("ineligible", "public", "", self.session, (self.ineligible, "candidate"))
        self.assertEqual([item["id"] for item in blocked_catalog["circles"]], [created["id"]])
        self.assertIn("verified LeetCode profile", blocked_catalog["circles"][0]["eligibility"]["missing_profile_fields"])

    def test_github_score_and_repository_count_are_explicit_circle_conditions(self):
        circle = CommunityCircle(
            owner_id=self.owner.id,
            name="Portfolio proof circle",
            motto="Make public work easier to trust",
            visibility="public",
            requirements_json='{"min_github_score": 55, "min_github_repositories": 3}',
        )
        self.session.add(circle)
        self.session.commit()

        passing = evaluate_eligibility(
            self.session,
            circle,
            self.eligible,
            github_stats={"profile_score": 68, "public_repositories": 4},
        )
        blocked = evaluate_eligibility(
            self.session,
            circle,
            self.ineligible,
            github_stats={"profile_score": 42, "public_repositories": 1},
        )

        self.assertTrue(passing["eligible"])
        self.assertEqual(passing["match_percent"], 100)
        self.assertFalse(blocked["eligible"])
        self.assertEqual(blocked["match_percent"], 0)
        self.assertIn("GitHub score 55+", requirement_labels(passing["requirements"]))
        self.assertIn("GitHub repositories 3+", requirement_labels(passing["requirements"]))

    def test_circle_catalog_query_count_does_not_grow_per_card(self):
        for _ in range(12):
            self._create()
        statements: list[str] = []

        def record_statement(conn, cursor, statement, parameters, context, executemany):
            del conn, cursor, parameters, context, executemany
            statements.append(statement)

        event.listen(self.engine, "before_cursor_execute", record_statement)
        try:
            catalog = list_circles("all", "public", "", self.session, (self.eligible, "candidate"))
        finally:
            event.remove(self.engine, "before_cursor_execute", record_statement)

        self.assertEqual(len(catalog["circles"]), 12)
        # SQLite may issue one extra refresh for the committed test candidate;
        # the catalog work itself is one query plus readiness and LeetCode.
        self.assertLessEqual(len(statements), 4)

    def test_routes_and_migration_keep_circle_data_backend_only(self):
        paths = {route.path for route in api_router.routes}
        self.assertIn(f"{API_V1_PREFIX}/community/circles", paths)
        self.assertIn(f"{API_V1_PREFIX}/community/circles/{{circle_id}}/membership", paths)
        migration = Path(__file__).resolve().parents[2] / "supabase" / "migrations" / "20260919124121_add_community_circles.sql"
        sql = migration.read_text(encoding="utf-8").lower()
        self.assertIn("alter table public.community_circles enable row level security", sql)
        self.assertIn("revoke all on table public.community_circle_messages from anon, authenticated", sql)


if __name__ == "__main__":
    unittest.main()
