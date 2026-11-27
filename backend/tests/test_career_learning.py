"""Deterministic, isolated checks for the first weekly learning cycle."""

from datetime import UTC, date, datetime, timedelta
from uuid import uuid4
import unittest
from unittest.mock import patch

from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from backend.api.dependencies import get_current_user, get_db
from backend.api.paths import API_V1_PREFIX
from backend.api.router import api_router
from backend.career.learning_catalog import COMPETENCIES, DIAGNOSTIC_QUESTIONS, RESOURCES, TASKS, validate_catalog
from backend.career.learning_graph import build_weekly_task
from backend.career.learning_models import (
    CareerCompetencyState, CareerDiagnostic, CareerLearningEvent, CareerWeeklyAssessment,
    CareerWeeklyPlan, CareerWeeklySubmission,
)
from backend.career.learning_schemas import DiagnosticSubmission, WeeklyAssessmentInput, WeeklyFeedbackInput, WeeklySubmissionInput
from backend.career.learning_service import (
    LearningError, admin_quality_payload, current_payload, ensure_weekly_plan,
    save_diagnostic, save_feedback, save_submission, assess_submission, mentor_queue, week_start,
)
from backend.career.learning_routes import _pilot_allowed, router as learning_router
from backend.career.planner_models import CareerPlan
from backend.models import Candidate


class CareerLearningTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
        for model in (
            Candidate, CareerPlan, CareerDiagnostic, CareerCompetencyState,
            CareerWeeklyPlan, CareerWeeklySubmission, CareerWeeklyAssessment, CareerLearningEvent,
        ):
            model.__table__.create(self.engine)
        self.db = sessionmaker(bind=self.engine)()
        self.student = Candidate(name="Pilot Student", email="pilot@example.test", password="unused", role="candidate")
        self.reviewer = Candidate(name="Reviewer", email="reviewer@example.test", password="unused", role="admin")
        self.db.add_all([self.student, self.reviewer])
        self.db.flush()
        self.plan = CareerPlan(
            candidate_id=self.student.id, goal_mode="role_first", target_role_key="backend_developer",
            target_role_label="Junior Backend Developer", target_date=date(2027, 5, 1),
            weekly_hours=6, is_active=True,
        )
        self.db.add(self.plan)
        self.db.commit()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def diagnostic(self, *, correct: bool = True):
        answers = {question["id"]: (question["answer"] if correct else "c" if question["answer"] != "c" else "a")
                   for question in DIAGNOSTIC_QUESTIONS}
        return save_diagnostic(self.db, self.student.id, DiagnosticSubmission(
            answers=answers,
            microtask_response="A missing email should receive a validation response. I would send an empty body, check the status and response, then confirm the valid case still works.",
            project_context="A task tracker with a simple API",
        ))

    def test_closed_catalog_and_short_graph(self):
        validate_catalog()
        task = build_weekly_task(levels={}, weekly_hours=2, project_context="")
        self.assertIn(task["competency_key"], COMPETENCIES)
        self.assertLessEqual(task["task"]["estimated_hours"], 2)
        self.assertTrue(task["task"]["is_fallback"])
        self.assertTrue(all(item["id"] in RESOURCES for item in task["task"]["resources"]))

    def test_published_market_signal_only_breaks_prerequisite_eligible_ties(self):
        market_claims = [{"type": "skill_share", "skill_key": "sql",
                          "payload": {"share": 0.6, "numerator": 60, "denominator": 100}}]
        locked = build_weekly_task(levels={}, weekly_hours=6, project_context="", market_claims=market_claims)
        self.assertEqual(locked["competency_key"], "python_functions")
        unlocked = build_weekly_task(levels={"python_functions": "demonstrated"}, weekly_hours=6,
                                     project_context="", market_claims=market_claims)
        self.assertEqual(unlocked["competency_key"], "sql_modelling")
        self.assertIn("tracked panel", unlocked["reason"])

    def test_expired_demonstration_requires_reinforcement(self):
        self.diagnostic()
        row = self.db.query(CareerCompetencyState).filter(
            CareerCompetencyState.competency_key == "python_functions",
        ).one()
        row.level = "demonstrated"
        row.review_due_at = datetime.now(UTC) - timedelta(days=1)
        self.db.commit()
        current = current_payload(self.db, self.student.id)
        self.assertEqual(next(item for item in current["competencies"] if item["key"] == "python_functions")["level"], "stale")
        weekly = ensure_weekly_plan(self.db, self.student.id)
        self.assertEqual(weekly.competency_key, "python_functions")
        self.assertIn("reinforced", weekly.reason)

    def test_repeated_difficulty_recommends_mentor(self):
        self.diagnostic()
        first = ensure_weekly_plan(self.db, self.student.id)
        save_feedback(self.db, self.student.id, first.id, WeeklyFeedbackInput(
            expected_plan_version=first.version, flag="too_hard", note="I could not finish the work",
        ))
        self.assertFalse(current_payload(self.db, self.student.id)["mentor_signal"]["recommended"])
        second = ensure_weekly_plan(self.db, self.student.id, today=date.today() + timedelta(days=7))
        save_feedback(self.db, self.student.id, second.id, WeeklyFeedbackInput(
            expected_plan_version=second.version, flag="blocked", note="I need help with the prerequisite",
        ))
        self.assertTrue(current_payload(self.db, self.student.id)["mentor_signal"]["recommended"])
        self.assertEqual(mentor_queue(self.db)[0]["candidate_id"], self.student.id)

    def test_diagnostic_does_not_claim_demonstrated_mastery(self):
        row = self.diagnostic()
        self.assertEqual(sum(row.score_json.values()), len(DIAGNOSTIC_QUESTIONS))
        levels = {state.level for state in self.db.query(CareerCompetencyState).all()}
        self.assertEqual(levels, {"introduced"})
        self.assertTrue(row.needs_review)
        self.assertEqual(self.diagnostic().id, row.id)
        path = current_payload(self.db, self.student.id, today=date(2026, 9, 29))["learning_path"]
        self.assertEqual(len(path["steps"]), len(COMPETENCIES))
        self.assertFalse(next(step for step in path["steps"] if step["key"] == "api_routes")["unlocked"])
        self.assertGreater(path["remaining_pilot_hours"], 0)

    def test_complete_weekly_loop_needs_independent_review(self):
        self.diagnostic()
        current_day = date(2026, 9, 29)
        weekly = ensure_weekly_plan(self.db, self.student.id, today=current_day)
        self.assertEqual(weekly.week_start, week_start(current_day))
        self.assertEqual(ensure_weekly_plan(self.db, self.student.id, today=current_day).id, weekly.id)
        self.assertEqual(self.db.query(CareerWeeklyPlan).count(), 1)
        task = weekly.task_snapshot_json
        submission = save_submission(self.db, self.student.id, weekly.id, WeeklySubmissionInput(
            idempotency_key=uuid4(), expected_plan_version=weekly.version,
            artifact_url="https://github.com/example/task-tracker/commit/abcdef1234567890abcdef1234567890abcdef12",
            commit_sha="abcdef1234567890abcdef1234567890abcdef12",
            explanation="I added the expected behavior, checked a normal request, and recorded a failure case so another developer can reproduce the result.",
            verification_answer="The old version accepted an empty input; the new validation rejects it before storing anything.",
        ))
        self.assertEqual(submission.status, "submitted")
        self.assertNotIn("demonstrated", {state.level for state in self.db.query(CareerCompetencyState).all()})
        with self.assertRaisesRegex(LearningError, "Verification requires"):
            assess_submission(self.db, self.reviewer.id, submission.id, WeeklyAssessmentInput(
                decision="verified", check_results={key: True for key in task["checks"]},
                artifact_inspected=False, followup_understood=True,
                feedback="The task appears complete but I did not inspect the artifact.",
            ))
        assessment = assess_submission(self.db, self.reviewer.id, submission.id, WeeklyAssessmentInput(
            decision="verified", check_results={key: True for key in task["checks"]},
            artifact_inspected=True, followup_understood=True,
            feedback="I inspected the pinned work and checked every criterion and the student's explanation.",
        ))
        self.assertEqual(assessment.decision, "verified")
        self.assertEqual(self.db.query(CareerCompetencyState).filter(
            CareerCompetencyState.competency_key == weekly.competency_key,
        ).one().level, "demonstrated")
        self.assertEqual(current_payload(self.db, self.student.id, today=current_day)["weekly_plan"]["status"], "verified")
        next_week = ensure_weekly_plan(self.db, self.student.id, today=current_day + timedelta(days=7))
        self.assertNotEqual(next_week.id, weekly.id)
        self.assertNotEqual(next_week.competency_key, weekly.competency_key)

    def test_feedback_uses_fallback_and_version_check(self):
        self.diagnostic(correct=False)
        weekly = ensure_weekly_plan(self.db, self.student.id, today=date(2026, 9, 29))
        changed = save_feedback(self.db, self.student.id, weekly.id, WeeklyFeedbackInput(
            expected_plan_version=weekly.version, flag="too_hard", note="The full task is too large this week",
        ))
        self.assertTrue(changed.task_snapshot_json["is_fallback"])
        self.assertEqual(changed.task_snapshot_json["checks"], list(TASKS[changed.task_key]["fallback_checks"]))
        self.assertEqual(changed.feedback_flag, "too_hard")
        with self.assertRaisesRegex(LearningError, "changed"):
            save_feedback(self.db, self.student.id, weekly.id, WeeklyFeedbackInput(
                expected_plan_version=1, flag="blocked",
            ))

    def test_reduced_task_is_practice_and_does_not_unlock_prerequisite(self):
        self.diagnostic(correct=False)
        self.plan.weekly_hours = 2
        self.db.commit()
        weekly = ensure_weekly_plan(self.db, self.student.id, today=date(2026, 9, 29))
        self.assertTrue(weekly.task_snapshot_json["is_fallback"])
        self.assertEqual(weekly.competency_key, "python_functions")
        input_data = WeeklySubmissionInput(
            idempotency_key=uuid4(), expected_plan_version=weekly.version,
            artifact_url="https://github.com/example/task-tracker/commit/abcdef1234567890abcdef1234567890abcdef12",
            explanation="I implemented a small function and checked invalid input. The linked version also shows how to reproduce the behavior.",
            verification_answer="An empty string previously reached the result path; the check now rejects it before processing.",
        )
        submission = save_submission(self.db, self.student.id, weekly.id, input_data)
        self.assertEqual(save_submission(self.db, self.student.id, weekly.id, input_data).id, submission.id)
        with self.assertRaisesRegex(LearningError, "reused with different"):
            save_submission(self.db, self.student.id, weekly.id, input_data.model_copy(update={"explanation": "A different submission."}))
        assess_submission(self.db, self.reviewer.id, submission.id, WeeklyAssessmentInput(
            decision="verified", check_results={check: True for check in weekly.task_snapshot_json["checks"]},
            artifact_inspected=True, followup_understood=True,
            feedback="I reviewed the reduced artifact and explanation; it meets this smaller contract, not the full competency contract.",
        ))
        state = self.db.query(CareerCompetencyState).filter(CareerCompetencyState.competency_key == "python_functions").one()
        self.assertEqual(state.level, "practiced")
        next_week = ensure_weekly_plan(self.db, self.student.id, today=date(2026, 10, 6))
        self.assertEqual(next_week.competency_key, "python_functions")

    def test_new_plan_updates_unsubmitted_week(self):
        self.diagnostic()
        current_day = date(2026, 9, 29)
        weekly = ensure_weekly_plan(self.db, self.student.id, today=current_day)
        previous_version = weekly.version
        self.plan.is_active = False
        updated_plan = CareerPlan(
            candidate_id=self.student.id, goal_mode="role_first", target_role_key="backend_developer",
            target_role_label="Junior Backend Developer", target_date=date(2027, 5, 1),
            weekly_hours=2, is_active=True,
        )
        self.db.add(updated_plan)
        self.db.commit()
        self.assertTrue(current_payload(self.db, self.student.id, today=current_day)["weekly_needs_refresh"])
        refreshed = ensure_weekly_plan(self.db, self.student.id, today=current_day)
        self.assertEqual(refreshed.id, weekly.id)
        self.assertGreater(refreshed.version, previous_version)
        self.assertTrue(refreshed.task_snapshot_json["is_fallback"])

    def test_pilot_is_closed_without_allowlist(self):
        with patch.dict("os.environ", {"CAREER_LEARNING_PILOT_CANDIDATE_IDS": ""}):
            self.assertFalse(_pilot_allowed(self.student.id))
        with patch.dict("os.environ", {"CAREER_LEARNING_PILOT_CANDIDATE_IDS": f"7,{self.student.id}"}):
            self.assertTrue(_pilot_allowed(self.student.id))

    def test_other_role_reports_missing_weekly_pack_before_pilot_gate(self):
        self.plan.target_role_key = "applied_ml_engineer"
        self.plan.target_role_label = "Entry Applied AI / ML Engineer"
        self.db.commit()
        app = FastAPI()
        app.include_router(learning_router, prefix=API_V1_PREFIX)
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: (self.student, "candidate")
        with TestClient(app) as client, patch.dict("os.environ", {"CAREER_LEARNING_PILOT_CANDIDATE_IDS": ""}):
            response = client.get(f"{API_V1_PREFIX}/career/learning/current")
        self.assertEqual(response.status_code, 200)
        self.assertTrue(response.json()["ready"])
        self.assertFalse(response.json()["supported"])
        self.assertIn("Applied AI / ML Engineer", response.json()["message"])

    def test_http_pilot_and_role_boundaries(self):
        app = FastAPI()
        app.include_router(learning_router, prefix=API_V1_PREFIX)
        app.dependency_overrides[get_db] = lambda: self.db
        app.dependency_overrides[get_current_user] = lambda: (self.student, "candidate")
        with TestClient(app) as client:
            with patch.dict("os.environ", {"CAREER_LEARNING_PILOT_CANDIDATE_IDS": ""}):
                response = client.get(f"{API_V1_PREFIX}/career/learning/current")
                self.assertEqual(response.status_code, 200)
                self.assertFalse(response.json()["ready"])
                self.assertEqual(client.post(f"{API_V1_PREFIX}/career/learning/weekly").status_code, 403)
            with patch.dict("os.environ", {"CAREER_LEARNING_PILOT_CANDIDATE_IDS": str(self.student.id)}):
                response = client.get(f"{API_V1_PREFIX}/career/learning/current")
                self.assertEqual(response.status_code, 200)
                self.assertTrue(response.json()["ready"])
                self.assertEqual(client.get(f"{API_V1_PREFIX}/career/learning/admin/quality").status_code, 403)
                response = client.post(f"{API_V1_PREFIX}/career/learning/diagnostic", json={
                    "answers": {question["id"]: question["answer"] for question in DIAGNOSTIC_QUESTIONS},
                    "microtask_response": "An empty title should be rejected with a clear validation response. I would send a bad request and verify both the status and response body.",
                    "project_context": "",
                })
                self.assertEqual(response.status_code, 201)
                self.assertIsNotNone(response.json()["diagnostic"])

    def test_admin_metrics_are_operational_counts(self):
        self.diagnostic()
        ensure_weekly_plan(self.db, self.student.id, today=date(2026, 9, 29))
        metrics = admin_quality_payload(self.db)
        self.assertEqual(metrics["diagnostics"], 1)
        self.assertEqual(metrics["weekly_plans"], 1)
        self.assertEqual(metrics["verified_submissions"], 0)

    def test_routes_are_registered(self):
        paths = {route.path for route in api_router.routes}
        self.assertIn(f"{API_V1_PREFIX}/career/learning/current", paths)
        self.assertIn(f"{API_V1_PREFIX}/career/learning/diagnostic", paths)
        self.assertIn(f"{API_V1_PREFIX}/career/learning/admin/review-queue", paths)


if __name__ == "__main__":
    unittest.main()
