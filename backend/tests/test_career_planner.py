from datetime import date
from datetime import UTC, datetime, timedelta
import json
from pathlib import Path
import unittest
from unittest.mock import patch

from fastapi import HTTPException
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from backend.api.paths import API_V1_PREFIX
from backend.career.planner_graph import run_career_planner
from backend.career.planner_evidence import collect_planner_evidence
from backend.career.mission_models import CareerMissionAssignment, CareerMissionSubmission
from backend.career.planner_models import CareerEvidenceItem, CareerPlan, CareerPlanMilestone, CareerPlanProgressEvent
from backend.career.planner_routes import _plan_payload, analyse_plan, planner_quality_dashboard, update_milestone_progress
from backend.career.planner_schemas import CareerPlanRequest, MilestoneProgressUpdate
from backend.career.planner_service import build_plan_payload
from backend.models import Candidate, DsaAttempt, InterviewSession
from backend.api.router import api_router


class CareerPlannerTests(unittest.TestCase):
    def _request(self, **changes):
        payload = {
            "goal_mode": "role_first",
            "target_role": "Backend Engineer",
            "target_date": "2027-02-01",
            "location": "Bengaluru",
            "work_preference": "hybrid",
            "weekly_hours": 8,
            "interests": ["Python", "building APIs"],
            "constraints": "Semester exams in December",
            "evidence": [
                {
                    "evidence_type": "project",
                    "title": "Placement API",
                    "details": "Built Python FastAPI endpoints with PostgreSQL and validation.",
                    "link_url": "https://example.test/placement-api",
                }
            ],
        }
        payload.update(changes)
        return CareerPlanRequest.model_validate(payload)

    def test_backend_plan_is_capacity_aware_and_source_limited(self):
        plan = build_plan_payload(
            {"skills": "Python, FastAPI, PostgreSQL", "experience": "Built REST APIs", "target_roles": ["Backend Engineer"]},
            self._request(),
            today=date(2026, 9, 19),
        )

        self.assertEqual(plan["goal"]["selected_role_key"], "backend_developer")
        self.assertEqual(plan["market"]["state"], "not_connected")
        self.assertGreater(plan["preparation"]["effective_capacity_hours"], 0)
        self.assertGreater(len(plan["milestones"]), 3)
        self.assertEqual(plan["milestones"][0]["planned_week"], 1)
        self.assertTrue(any(item["state"] == "self_reported" for item in plan["criteria"]))
        self.assertFalse(any(item["state"] == "demonstrated" for item in plan["criteria"]))

    def test_unknown_role_is_not_silently_changed_to_backend(self):
        with self.assertRaisesRegex(ValueError, "not a supported role"):
            build_plan_payload({}, self._request(target_role="Cybersecurity Analyst"), today=date(2026, 9, 19))

    def test_platform_signal_is_indicated_not_demonstrated(self):
        plan = build_plan_payload(
            {},
            self._request(evidence=[]),
            today=date(2026, 9, 19),
            observed_signals=[{
                "id": "mission:4", "kind": "submitted_work", "label": "API sprint",
                "detail": "Delivery contract checked, technical quality not reviewed.",
                "role_key": "backend_developer", "criterion_keys": ["apis"],
            }],
        )
        criterion = next(item for item in plan["criteria"] if item["key"] == "apis")
        self.assertEqual(criterion["state"], "indicated")
        self.assertEqual(criterion["source_ids"], ["mission:4"])

    def test_existing_mission_and_dsa_produce_scoped_indications(self):
        engine = create_engine("sqlite://")
        for model in (Candidate, CareerPlan, InterviewSession, DsaAttempt, CareerMissionAssignment, CareerMissionSubmission):
            model.__table__.create(engine)
        session = sessionmaker(bind=engine)()
        student = Candidate(name="Evidence Student", email="evidence@example.test", password="unused", role="candidate")
        session.add(student)
        session.flush()
        interview = InterviewSession(candidate_id=student.id, status="completed")
        session.add(interview)
        session.flush()
        session.add(DsaAttempt(session_id=interview.id, status="submitted", last_result_json='{"all_passed": true}'))
        assignment = CareerMissionAssignment(
            candidate_id=student.id, mission_key="backend-api-sprint", track="backend_developer",
            title="Ship an API", competency="API design", duration_days=7,
            due_at=datetime.now(UTC) + timedelta(days=7),
        )
        session.add(assignment)
        session.flush()
        session.add(CareerMissionSubmission(
            assignment_id=assignment.id, candidate_id=student.id,
            repository_url="https://example.test/repo", commit_sha="a" * 40,
            verification_state="evidence_ready",
        ))
        session.commit()
        signals = collect_planner_evidence(session, student.id)
        self.assertEqual({signal["kind"] for signal in signals}, {"submitted_work", "assessed_practice"})
        plan = build_plan_payload({}, self._request(evidence=[]), today=date(2026, 9, 19), observed_signals=signals)
        self.assertEqual(next(item for item in plan["criteria"] if item["key"] == "apis")["state"], "indicated")
        session.close()
        engine.dispose()

    def test_take_home_salary_is_not_compared_to_ctc(self):
        plan = build_plan_payload(
            {"skills": "Python", "experience": "", "target_roles": []},
            self._request(
                goal_mode="income_first",
                target_role="Backend Engineer",
                desired_salary_amount=40_000,
                salary_frequency="monthly",
                salary_basis="take_home",
            ),
            today=date(2026, 9, 19),
        )

        self.assertEqual(plan["salary"]["comparison_status"], "not_comparable")
        self.assertNotIn("annualized_amount", plan["salary"])

    def test_stipend_is_not_annualized_as_ctc(self):
        plan = build_plan_payload({}, self._request(
            desired_salary_amount=30_000, salary_frequency="monthly", salary_basis="stipend",
            employment_type="internship",
        ), today=date(2026, 9, 19))
        self.assertEqual(plan["salary"]["comparison_status"], "waiting_for_comparable_stipends")
        self.assertNotIn("annualized_amount", plan["salary"])

    def test_past_target_date_is_rejected(self):
        with self.assertRaises(ValueError):
            build_plan_payload(
                {"skills": "Python", "experience": "", "target_roles": []},
                self._request(target_date="2026-09-19"),
                today=date(2026, 9, 19),
            )

    def test_langgraph_output_is_validated_plan(self):
        plan = run_career_planner(
            {"skills": "SQL, Excel", "experience": "portfolio project", "target_roles": ["Data Analyst"]},
            self._request(target_role="Data Analyst", target_date="2027-06-01"),
        )
        self.assertEqual(plan["goal"]["selected_role_key"], "data_analyst")
        self.assertTrue(plan["milestones"])

    def test_planner_routes_are_registered(self):
        paths = {route.path for route in api_router.routes}
        self.assertIn(f"{API_V1_PREFIX}/career/planner/current", paths)
        self.assertIn(f"{API_V1_PREFIX}/career/planner/analyse", paths)
        self.assertIn(f"{API_V1_PREFIX}/career/planner/plans/{{plan_id}}/milestones/{{milestone_id}}/progress", paths)

    def test_saved_claim_is_hidden_when_source_panel_is_no_longer_valid(self):
        engine = create_engine("sqlite://")
        Candidate.__table__.create(engine)
        CareerPlan.__table__.create(engine)
        CareerPlanMilestone.__table__.create(engine)
        session = sessionmaker(bind=engine)()
        student = Candidate(name="Market Student", email="market-plan@example.test", password="unused", role="candidate")
        session.add(student)
        session.flush()
        row = CareerPlan(candidate_id=student.id, goal_mode="role_first", target_role_key="backend_developer",
                         target_role_label="Junior Backend", target_date=date(2027, 2, 1), location="Bengaluru",
                         weekly_hours=8, input_json=json.dumps({"employment_type": "full_time"}),
                         result_json=json.dumps({"market": {"state": "published", "claims": [{"id": 42}]},
                                                 "salary": {"comparison_status": "scoped_panel_context", "message": "Old claim"}}))
        session.add(row)
        session.commit()
        result = _plan_payload(session, row)
        self.assertEqual(result["market"]["state"], "unavailable")
        self.assertEqual(result["salary"]["comparison_status"], "unavailable")
        self.assertEqual(json.loads(row.result_json)["market"]["state"], "published")
        session.close()
        engine.dispose()

    def test_migration_keeps_planner_tables_backend_only(self):
        root = Path(__file__).resolve().parents[2]
        migration = root / "supabase" / "migrations" / "20260918182544_career_direction_planner.sql"
        sql = migration.read_text(encoding="utf-8").lower()
        self.assertIn("alter table public.career_plans enable row level security", sql)
        self.assertIn("revoke all on table public.career_plans from anon, authenticated", sql)
        self.assertIn("timestamp with time zone", sql)
        self.assertNotIn("timestamp without time zone", sql)

    def test_plan_and_progress_event_are_persisted_for_the_owner(self):
        engine = create_engine("sqlite://")
        Candidate.__table__.create(engine)
        CareerPlan.__table__.create(engine)
        CareerEvidenceItem.__table__.create(engine)
        CareerPlanMilestone.__table__.create(engine)
        CareerPlanProgressEvent.__table__.create(engine)
        session = sessionmaker(bind=engine)()
        student = Candidate(
            name="Planner Student",
            email="planner.student@example.test",
            password="not-used-in-this-test",
            role="candidate",
            skills="Python, FastAPI",
            experience="Built a REST API",
            target_roles_json='["Backend Engineer"]',
        )
        session.add(student)
        session.commit()

        with patch("backend.career.planner_routes.cache_service.delete", return_value=False):
            created = analyse_plan(self._request(), session, (student, "candidate"))["plan"]
            self.assertEqual(created["input"]["target_role"], "Backend Engineer")
            self.assertEqual(created["input"]["constraints"], "Semester exams in December")
            self.assertEqual(session.query(CareerPlan).filter_by(candidate_id=student.id, is_active=True).count(), 1)
            first_milestone = session.query(CareerPlanMilestone).filter_by(plan_id=created["id"]).first()
            updated = update_milestone_progress(
                created["id"],
                first_milestone.id,
                MilestoneProgressUpdate(status="completed", note="Finished the proof"),
                session,
                (student, "candidate"),
            )["plan"]

        self.assertEqual(updated["milestones"][0]["status"], "completed")
        self.assertEqual(session.query(CareerPlanProgressEvent).filter_by(candidate_id=student.id).count(), 1)
        quality = planner_quality_dashboard(session, (student, "admin"))
        self.assertEqual(quality["active_plans_sampled"], 1)
        self.assertEqual(len(quality["rubrics"]), 3)
        self.assertTrue(all(rubric["criteria_count"] > 0 for rubric in quality["rubrics"]))
        self.assertEqual(quality["criterion_state_counts"]["demonstrated"], 0)
        with self.assertRaises(HTTPException):
            planner_quality_dashboard(session, (student, "candidate"))
        session.close()
        engine.dispose()


if __name__ == "__main__":
    unittest.main()
