import json
import unittest

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.database import Base
from backend.models import Candidate, InterviewSession, ResumeReview
from backend.scripts.seed_demo_reports import DEMO_EMAIL, enrich_demo_reports


class DemoReportsTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://")
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.demo = Candidate(name="Demo", email=DEMO_EMAIL, password="not-a-login")
        self.other = Candidate(name="Other", email="other@example.test", password="not-a-login")
        self.db.add_all([self.demo, self.other])
        self.db.flush()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_repeatable_and_scoped_without_overwriting_real_reports(self):
        title = "Pitch demo: Applied AI progress review"
        sample = {"is_demo": True, "technical_score": 7.8, "summary": "Illustrative pitch demo. Recovery."}
        seeded = InterviewSession(candidate_id=self.demo.id, session_title=title, final_report_json=json.dumps(sample))
        dsa = InterviewSession(candidate_id=self.demo.id, session_title="Pitch demo: DSA practice", interview_type="dsa")
        real = InterviewSession(candidate_id=self.demo.id, session_title="Pitch demo: Backend recovery", final_report_json='{"summary":"Real report"}')
        other = InterviewSession(candidate_id=self.other.id, session_title=title, final_report_json=json.dumps(sample))
        resume = ResumeReview(candidate_id=self.demo.id, ats_score=79, raw_review_json='{"is_demo":true}')
        self.db.add_all([seeded, dsa, real, other, resume])
        self.db.flush()
        result = enrich_demo_reports(self.db)
        first = seeded.final_report_json
        counts = [self.db.query(model).count() for model in (InterviewSession, ResumeReview)]
        self.assertEqual(result, {"interview_reports": 2, "resume_reports": 1})
        self.assertEqual(7.8, json.loads(first)["technical_score"])
        self.assertEqual("ready", json.loads(dsa.final_report_json)["report_status"])
        self.assertEqual('{"summary":"Real report"}', real.final_report_json)
        self.assertEqual(sample, json.loads(other.final_report_json))
        enrich_demo_reports(self.db)
        self.assertEqual(first, seeded.final_report_json)
        self.assertEqual(counts, [self.db.query(model).count() for model in (InterviewSession, ResumeReview)])

    def test_refuses_account_without_demo_markers(self):
        with self.assertRaisesRegex(RuntimeError, "labelled demo reports"):
            enrich_demo_reports(self.db)


if __name__ == "__main__":
    unittest.main()
