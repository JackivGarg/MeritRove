import unittest
from unittest.mock import patch

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.career.leetcode_models import CandidateLeetCodeProfile
from backend.career.leetcode_review_service import _analytics, connect_profile, get_verified_readiness_evidence, verify_profile
from backend.database import Base
from backend.integrations.leetcode_provider import PublicLeetCodeProfile, normalize_leetcode_username
from backend.models import Candidate


def public_payload(*, bio: str = ""):
    return {
        "matchedUser": {
            "username": "ExampleUser",
            "profile": {"realName": "Example", "userAvatar": "", "ranking": 123, "aboutMe": bio, "websites": []},
            "submitStatsGlobal": {
                "acSubmissionNum": [
                    {"difficulty": "Easy", "count": 10, "submissions": 14},
                    {"difficulty": "Medium", "count": 7, "submissions": 12},
                    {"difficulty": "Hard", "count": 1, "submissions": 3},
                ],
                "totalSubmissionNum": [
                    {"difficulty": "Easy", "count": 0, "submissions": 18},
                    {"difficulty": "Medium", "count": 0, "submissions": 19},
                    {"difficulty": "Hard", "count": 0, "submissions": 5},
                ],
            },
            "userCalendar": {"submissionCalendar": "{}"},
            "tagProblemCounts": {"fundamental": [{"tagName": "Array", "problemsSolved": 8}], "intermediate": [{"tagName": "Binary Search", "problemsSolved": 3}], "advanced": []},
            "languageProblemCount": [{"languageName": "Python3", "problemsSolved": 15}],
        },
        "recentSubmissionList": [{"title": "Two Sum", "titleSlug": "two-sum", "timestamp": "1700000000", "statusDisplay": "Accepted", "lang": "Python3"}],
        "recentAcSubmissionList": [],
        "userContestRanking": None,
    }


class LeetCodeReviewTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.candidate = Candidate(name="Student", email="leetcode@example.test", password="hash", role="candidate")
        self.db.add(self.candidate)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_normalizes_username_and_public_profile_url(self):
        self.assertEqual(normalize_leetcode_username("Example_User"), "example_user")
        self.assertEqual(normalize_leetcode_username("https://leetcode.com/u/Example_User/"), "example_user")

    def test_analytics_are_evidence_led(self):
        analytics = _analytics(public_payload())
        self.assertEqual(analytics["stats"]["total_solved"], 18)
        self.assertEqual(analytics["profile"]["primary_language"], "Python3")
        self.assertEqual(next(item for item in analytics["patterns"] if item["key"] == "arrays_hashing")["status"], "developing")
        self.assertEqual(next(item for item in analytics["patterns"] if item["key"] == "graphs")["status"], "unexplored")

    @patch("backend.career.leetcode_review_service._invalidate_candidate_views")
    @patch("backend.career.leetcode_review_service.fetch_public_profile")
    def test_profile_only_counts_after_bio_verification(self, fetch_profile, _invalidate):
        first = PublicLeetCodeProfile(username="exampleuser", payload=public_payload())
        fetch_profile.return_value = first
        result = connect_profile(self.db, self.candidate.id, "ExampleUser")
        self.assertTrue(result["verification_code"])
        evidence = get_verified_readiness_evidence(self.db, self.candidate.id)
        self.assertTrue(evidence["connected"])
        self.assertFalse(evidence["verified"])

        code = result["verification_code"]
        fetch_profile.return_value = PublicLeetCodeProfile(username="exampleuser", payload=public_payload(bio=f"Working on {code}"))
        verified = verify_profile(self.db, self.candidate.id, code)
        self.assertTrue(verified["verified"])
        profile = self.db.query(CandidateLeetCodeProfile).filter_by(candidate_id=self.candidate.id).one()
        self.assertTrue(profile.is_verified)
        evidence = get_verified_readiness_evidence(self.db, self.candidate.id)
        self.assertTrue(evidence["verified"])
        self.assertEqual(evidence["total_solved"], 18)


if __name__ == "__main__":
    unittest.main()
