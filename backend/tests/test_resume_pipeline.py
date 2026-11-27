import unittest
from unittest.mock import patch

from backend.services.resume_parser import structure_resume_text
from backend.services.resume_review_service import _alignment_requirements, _ats_baseline, _normalize_resume_review, _regex_extract


class ResumePipelineTests(unittest.TestCase):
    def test_section_boundaries_stop_at_the_next_known_header(self):
        resume = """SUMMARY
Early-career backend developer.
WORK EXPERIENCE
Intern, Example Co
Built an API.
PROJECTS
Candidate matching service that reduced latency by 35%.
EDUCATION
B.Tech Computer Science
"""
        structured = structure_resume_text(resume)
        self.assertIn("Intern, Example Co", structured["sections"]["experience"])
        self.assertNotIn("Candidate matching", structured["sections"]["experience"])
        self.assertIn("Candidate matching", structured["sections"]["projects"])

    def test_leadership_does_not_leak_into_skills(self):
        resume = """TECHNICAL SKILLS
Python, FastAPI, PostgreSQL
LEADERSHIP & ACHIEVEMENTS
NLP Department Lead -- AI Society
"""
        sections = structure_resume_text(resume)["sections"]
        self.assertEqual(sections["skills"], "Python, FastAPI, PostgreSQL")
        self.assertIn("NLP Department Lead", sections["leadership"])

    def test_general_review_has_no_fake_product_keyword_gaps(self):
        resume = """SUMMARY
Backend engineer building reliable APIs.
EXPERIENCE
Built APIs and reduced latency by 30%.
PROJECTS
Created a test automation service.
SKILLS
Python, FastAPI
EDUCATION
B.Tech Computer Science
"""
        baseline = _ats_baseline(_regex_extract(resume), {"title": "General placement readiness", "skills_required": "", "description": "", "has_job_description": False})
        self.assertEqual(baseline["target_keywords_considered"], [])
        self.assertEqual(baseline["alignment_basis"], "general_resume_review")

    def test_normalizer_rejects_verification_and_missing_section_hallucinations(self):
        extracted = _regex_extract("""SUMMARY
Backend engineer.
EXPERIENCE
Improved latency by 30%.
PROJECTS
Built an API.
SKILLS
Python
EDUCATION
B.Tech
""")
        baseline = _ats_baseline(extracted, {"title": "General placement readiness", "has_job_description": False})
        fallback = {
            "analysis_mode": "review", "ats_score": baseline["ats_score"], "ats_dimensions": baseline["ats_dimensions"],
            "deterministic_checks": baseline["deterministic_checks"], "section_model_reviews": {}, "matched_keywords": [],
            "keyword_gaps": [], "target_keywords_considered": [], "extracted": extracted, "suggestions": [],
            "what_to_add": [], "what_to_remove": [], "what_to_shorten": [], "job_fit": "General review.",
            "overall_resume_quality": "Good.", "summary": "Good structure.", "ats_notes": "", "strengths": [],
            "interview_resume_risks": [], "rewrite_examples": [], "action_items": [], "parseability_checks": [],
            "requirements_match": [], "section_feedback": [], "top_priorities": ["Preserve the clear structure."],
        }
        normalized = _normalize_resume_review({"top_priorities": ["Add an experience section.", "Verify the 30% metric.", "Include a brief summary at the top.", "Complete the truncated project.", "Add a target role for alignment scoring.", "Shorten the summary.", "Improve concision."]}, fallback, baseline)
        self.assertNotIn("Add an experience section.", normalized["top_priorities"])
        self.assertNotIn("Verify the 30% metric.", normalized["top_priorities"])
        self.assertNotIn("Include a brief summary at the top.", normalized["top_priorities"])
        self.assertNotIn("Complete the truncated project.", normalized["top_priorities"])
        self.assertNotIn("Add a target role for alignment scoring.", normalized["top_priorities"])
        self.assertNotIn("Shorten the summary.", normalized["top_priorities"])
        self.assertIn("Improve concision.", normalized["top_priorities"])

    def test_fresher_projects_and_links_are_deterministic_resume_evidence(self):
        resume = """candidate@example.test | github.com/candidate | linkedin.com/in/candidate
SUMMARY
Backend developer focused on reliable services.
SKILLS
Python, FastAPI, PostgreSQL
PROJECT EXPERIENCE
Built an API for 1,200 users and reduced latency by 35%.
EDUCATION
B.Tech Computer Science
"""
        baseline = _ats_baseline(
            _regex_extract(resume),
            {"title": "Backend Engineer", "skills_required": "Python FastAPI PostgreSQL", "has_job_description": True},
        )
        checks = baseline["deterministic_checks"]
        self.assertTrue(checks["fresher_project_path"])
        self.assertTrue(checks["quantified_evidence_present"])
        self.assertTrue(checks["github_present"])
        self.assertTrue(checks["linkedin_present"])

    @patch("backend.services.resume_review_service.call_resume_alignment_llm")
    def test_alignment_requirement_contract_keeps_explicit_requirement_categories(self, call_model):
        call_model.return_value = '{"title":"Backend Engineer","must_have":["Python","SQL"],"preferred":["AWS"],"responsibilities":["Build APIs"],"keywords":["FastAPI"],"experience_expectations":["2 years"]}'
        requirements = _alignment_requirements("Must have Python and SQL. Preferred AWS.", "Backend Engineer")
        self.assertEqual(requirements["source"], "qwen-27b")
        self.assertEqual(requirements["must_have"], ["Python", "SQL"])
        self.assertEqual(requirements["preferred"], ["AWS"])


if __name__ == "__main__":
    unittest.main()
