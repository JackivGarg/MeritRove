import copy
import unittest
from datetime import datetime, timezone
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.career.github_models import CandidateGitHubProfile, GitHubProfileSnapshot
from backend.career.github_review_service import _analytics, connect_profile, get_verified_readiness_evidence, verify_profile
from backend.database import Base
from backend.integrations.github_provider import PublicGitHubProfile, _public_event_summary, normalize_github_username
from backend.models import Candidate


def public_payload(*, bio: str = ""):
    now = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    return {
        "profile": {
            "id": 1001,
            "login": "ExampleUser",
            "name": "Example Student",
            "bio": bio,
            "blog": "https://example.test",
            "company": "Example Co",
            "location": "Remote",
            "html_url": "https://github.com/ExampleUser",
            "avatar_url": "",
            "created_at": "2020-01-01T00:00:00Z",
            "public_repos": 4,
        },
        "repository_sample": {
            "public_repo_count": 4,
            "repositories_analyzed": 3,
            "is_truncated": False,
        },
        "public_event_summary": {
            "events_observed": 3,
            "active_days_observed": 2,
            "repositories_touched": 2,
            "window_start": "2026-09-18T10:00:00Z",
            "window_end": "2026-09-19T14:00:00Z",
            "by_type": [{"key": "push", "label": "Project update", "count": 2}, {"key": "issue", "label": "Issue activity", "count": 1}],
            "recent_events": [{"kind": "push", "label": "Project update", "repository": "ExampleUser/portfolio-app", "created_at": "2026-09-19T14:00:00Z", "action": ""}],
        },
        "repositories": [
            {
                "name": "portfolio-app",
                "full_name": "ExampleUser/portfolio-app",
                "html_url": "https://github.com/ExampleUser/portfolio-app",
                "description": "A documented public project",
                "homepage": "https://example.test/portfolio-app",
                "created_at": "2024-01-01T00:00:00Z",
                "updated_at": now,
                "pushed_at": now,
                "stargazers_count": 11,
                "forks_count": 3,
                "language": "Python",
                "topics": ["portfolio", "fastapi"],
                "license": {"spdx_id": "MIT"},
                "fork": False,
                "archived": False,
                "disabled": False,
                "size": 32,
            },
            {
                "name": "useful-fork",
                "full_name": "ExampleUser/useful-fork",
                "html_url": "https://github.com/ExampleUser/useful-fork",
                "pushed_at": now,
                "stargazers_count": 99,
                "forks_count": 50,
                "language": "TypeScript",
                "fork": True,
                "archived": False,
                "disabled": False,
                "size": 32,
            },
            {
                "name": "old-project",
                "full_name": "ExampleUser/old-project",
                "html_url": "https://github.com/ExampleUser/old-project",
                "pushed_at": "2021-01-01T00:00:00Z",
                "stargazers_count": 7,
                "forks_count": 2,
                "language": "Go",
                "fork": False,
                "archived": True,
                "disabled": False,
                "size": 32,
            },
            {
                "name": "private-never-counted",
                "html_url": "https://github.com/ExampleUser/private-never-counted",
                "private": True,
                "stargazers_count": 100000,
                "forks_count": 100000,
            },
        ],
    }


class GitHubReviewTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.candidate = Candidate(name="Student", email="github@example.test", password="hash", role="candidate")
        self.db.add(self.candidate)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_normalizes_username_and_public_profile_url(self):
        self.assertEqual(normalize_github_username("Example-User"), "example-user")
        self.assertEqual(normalize_github_username("https://github.com/Example-User/"), "example-user")

    def test_analytics_exclude_private_and_fork_quality_signals(self):
        analytics = _analytics(public_payload())
        stats = analytics["stats"]
        self.assertEqual(stats["public_repositories"], 4)
        self.assertEqual(stats["original_repositories"], 2)
        self.assertEqual(stats["forked_repositories"], 1)
        self.assertEqual(stats["maintained_repositories"], 1)
        self.assertEqual(stats["total_stars"], 18)
        self.assertEqual(stats["total_forks"], 5)
        self.assertEqual(stats["showcase_ready_projects"], 1)
        self.assertEqual(analytics["top_repositories"][0]["name"], "portfolio-app")
        self.assertEqual(analytics["portfolio_stage"], "Building")
        self.assertEqual(analytics["public_activity"]["active_days_observed"], 2)
        self.assertEqual(sum(component["weight"] for component in analytics["components"]), 100)
        self.assertNotIn("Java", {row["name"] for row in analytics["languages"]})

    def test_event_summary_excludes_raw_commit_details(self):
        summary = _public_event_summary([{
            "type": "PushEvent",
            "created_at": "2026-09-19T14:00:00Z",
            "repo": {"name": "ExampleUser/portfolio-app"},
            "payload": {"commits": [{"author": {"email": "secret@example.test"}}], "action": "created"},
        }])
        self.assertEqual(summary["events_observed"], 1)
        self.assertEqual(summary["recent_events"][0]["repository"], "ExampleUser/portfolio-app")
        self.assertNotIn("secret@example.test", str(summary))

    @patch("backend.career.github_review_service._invalidate_candidate_views")
    @patch("backend.career.github_review_service.fetch_public_profile")
    def test_profile_only_counts_after_bio_verification(self, fetch_profile, _invalidate):
        source = public_payload()
        fetch_profile.return_value = PublicGitHubProfile(
            username="exampleuser",
            github_user_id="1001",
            payload=source,
        )
        result = connect_profile(self.db, self.candidate.id, "ExampleUser")
        self.assertTrue(result["verification_code"])
        preview_score = result["review"]["review"]["profile_score"]
        evidence = get_verified_readiness_evidence(self.db, self.candidate.id)
        self.assertTrue(evidence["connected"])
        self.assertFalse(evidence["verified"])

        code = result["verification_code"]
        verified_source = copy.deepcopy(source)
        verified_source["profile"]["bio"] = f"Working on {code}"
        fetch_profile.return_value = PublicGitHubProfile(
            username="exampleuser",
            github_user_id="1001",
            payload=verified_source,
        )
        verified = verify_profile(self.db, self.candidate.id, code)
        self.assertTrue(verified["verified"])
        self.assertEqual(verified["review"]["review"]["profile_score"], preview_score)
        profile = self.db.query(CandidateGitHubProfile).filter_by(candidate_id=self.candidate.id).one()
        self.assertTrue(profile.is_verified)
        snapshot = self.db.query(GitHubProfileSnapshot).filter_by(profile_id=profile.id).order_by(GitHubProfileSnapshot.id.desc()).one()
        self.assertNotIn(code, snapshot.profile_json)
        self.assertEqual(self.db.query(GitHubProfileSnapshot).filter_by(profile_id=profile.id).count(), 1)
        evidence = get_verified_readiness_evidence(self.db, self.candidate.id)
        self.assertTrue(evidence["verified"])
        self.assertEqual(evidence["owned_public_repos"], 2)
        self.assertIsNotNone(evidence["profile_score"])


if __name__ == "__main__":
    unittest.main()
