"""Create or refresh a clearly-labelled, evidence-rich pitch account.

This script is deliberately manual: it never runs during application startup
and it never embeds a password.  It uses the same ORM models and public-profile
connectors as the application, so the resulting account exercises real product
paths without bypassing password hashing or external profile parsing.

Run from the repository root, for example:

  $env:INTERVIEWER_PITCH_DEMO_PASSWORD = "..."
  venv\\Scripts\\python.exe -m backend.scripts.seed_pitch_demo \\
    --email "your-demo@example.com" --name "Pitch demo"
"""

from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import urllib.error
import urllib.request
from datetime import UTC, date, datetime, timedelta
from typing import Any

from backend.auth import get_password_hash, verify_password
from backend.career.mission_catalog import mission_template
from backend.career.mission_models import CareerMissionAssignment, CareerMissionSubmission, CareerProofProfile
from backend.career.planner_models import CareerEvidenceItem, CareerPlan, CareerPlanMilestone, CareerPlanProgressEvent
from backend.career.planner_schemas import CareerEvidenceInput, CareerPlanRequest
from backend.career.planner_service import build_plan_payload
from backend.database import SessionLocal
from backend.models import Candidate, CandidateMemory, DsaAttempt, InterviewSession, ResumeReview
from backend.readiness.routes import invalidate_readiness_cache
from backend.readiness.service import get_or_create_readiness
from backend.services.cache_service import cache_service
from backend.scripts.pitch_demo_journey import enrich_pitch_journey

try:
    from backend.career.github_review_service import connect_profile as connect_github_profile
except ImportError:  # The pitch account still works before this optional Career module lands.
    connect_github_profile = None

try:
    from backend.career.leetcode_review_service import connect_profile as connect_leetcode_profile
except ImportError:  # The pitch account still works before this optional Career module lands.
    connect_leetcode_profile = None


DEMO_MARKER = "pitch-demo-v1"
TRACK = "applied_ml_engineer"
GITHUB_URL = "https://github.com/JackivGarg"
LINKEDIN_URL = "https://www.linkedin.com/in/jackivv/"
LEETCODE_USERNAME = "jackivv"
COMMIT_PATTERN = re.compile(r"^[0-9a-f]{40}$")


def _now() -> datetime:
    return datetime.now(UTC)


def _json(value: Any) -> str:
    return json.dumps(value, ensure_ascii=False, separators=(",", ":"))


def _latest_public_commit(repository_url: str) -> str | None:
    """Retrieve one public commit hash for the selected GitHub repository.

    The Git transport fallback avoids treating a temporary REST rate limit as
    permission to invent a commit hash.  If neither public source is available,
    the mission remains visible in the seed data but is not marked complete.
    """
    path = repository_url.removeprefix("https://github.com/").strip("/")
    if len(path.split("/")) != 2:
        return None
    request = urllib.request.Request(
        f"https://api.github.com/repos/{path}/commits?per_page=1",
        headers={"Accept": "application/vnd.github+json", "User-Agent": "TheInterviewer-pitch-demo"},
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            rows = json.loads(response.read().decode("utf-8"))
        sha = str(rows[0].get("sha") or "").lower() if isinstance(rows, list) and rows else ""
        if COMMIT_PATTERN.fullmatch(sha):
            return sha
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, ValueError, OSError):
        pass
    try:
        result = subprocess.run(
            ["git", "ls-remote", repository_url, "HEAD"],
            check=False,
            capture_output=True,
            text=True,
            timeout=12,
        )
        sha = result.stdout.split(maxsplit=1)[0].lower() if result.returncode == 0 and result.stdout.strip() else ""
        return sha if COMMIT_PATTERN.fullmatch(sha) else None
    except (OSError, subprocess.SubprocessError):
        return None


def _plan_request() -> CareerPlanRequest:
    return CareerPlanRequest(
        goal_mode="role_first",
        target_role="Applied AI / ML Engineer",
        target_date=date(2027, 6, 30),
        location="India · open to remote",
        work_preference="any",
        weekly_hours=10,
        desired_salary_amount=1_200_000,
        salary_frequency="annual",
        salary_basis="ctc",
        interests=["Python", "Applied AI", "Product engineering", "Problem solving"],
        constraints="Pitch account: show an evidence-led path while keeping claims scoped to visible work.",
        evidence=[
            CareerEvidenceInput(
                evidence_type="project",
                title="The Interviewer",
                details="Built an evidence-led interview and career-preparation prototype with FastAPI, React, Postgres, Redis, and practical mission workflows.",
                link_url=GITHUB_URL,
            ),
            CareerEvidenceInput(
                evidence_type="project",
                title="Public ML and LangChain experiments",
                details="Published small applied-AI projects and learning experiments on a public GitHub profile.",
                link_url=GITHUB_URL,
            ),
        ],
    )


def _ensure_candidate(db, *, email: str, password: str, name: str) -> Candidate:
    candidate = db.query(Candidate).filter(Candidate.email == email).first()
    if candidate is None:
        candidate = Candidate(name=name, email=email, password=get_password_hash(password), role="candidate")
        db.add(candidate)
        db.flush()
    else:
        # This is an explicitly supplied, local pitch-account credential. Do
        # not log it or persist it in clear text; update only its hash.
        candidate.password = get_password_hash(password)
        candidate.name = name
        candidate.role = "candidate"
    candidate.university = "Independent builder portfolio"
    candidate.degree = "Applied AI / Software Engineering"
    candidate.graduation_year = 2027
    candidate.target_roles_json = _json(["Applied AI / ML Engineer", "Backend Engineer"])
    candidate.skills = "Python, FastAPI, React, TypeScript, PostgreSQL, Redis, LangGraph, LangChain, ML evaluation"
    candidate.experience = "Pitch account demonstrating practical projects, structured learning, and evidence-led career preparation."
    candidate.github_url = GITHUB_URL
    candidate.linkedin_url = LINKEDIN_URL
    candidate.bio = "Building practical AI and developer tools. This profile is a demo account for showcasing The Interviewer prototype."
    db.commit()
    db.refresh(candidate)
    return candidate


def _reuse_unverified_github_snapshot(db, *, candidate: Candidate) -> bool:
    """Copy an existing *unverified* public snapshot without consuming GitHub API quota.

    A GitHub identity is unique only after verification, so an explicitly
    requested pitch account may safely show a second unverified public-data
    snapshot.  The source account remains untouched; ownership still has to be
    proven through the normal in-product verification flow.
    """
    try:
        from backend.career.github_models import CandidateGitHubProfile, GitHubProfileSnapshot, GitHubRecommendation
    except ImportError:
        return False
    if db.query(CandidateGitHubProfile).filter(CandidateGitHubProfile.candidate_id == candidate.id).first():
        return False
    source = db.query(CandidateGitHubProfile).filter(
        CandidateGitHubProfile.username == "jackivgarg",
        CandidateGitHubProfile.candidate_id != candidate.id,
        CandidateGitHubProfile.is_verified.is_(False),
    ).order_by(CandidateGitHubProfile.id.desc()).first()
    if source is None:
        return False
    source_snapshot = db.query(GitHubProfileSnapshot).filter(
        GitHubProfileSnapshot.profile_id == source.id,
    ).order_by(GitHubProfileSnapshot.generated_at.desc(), GitHubProfileSnapshot.id.desc()).first()
    if source_snapshot is None:
        return False

    profile = CandidateGitHubProfile(
        candidate_id=candidate.id,
        github_user_id=source.github_user_id,
        username=source.username,
        is_verified=False,
        last_synced_at=source.last_synced_at,
        last_source_error=None,
    )
    db.add(profile)
    db.flush()
    snapshot = GitHubProfileSnapshot(
        profile_id=profile.id,
        candidate_id=candidate.id,
        source_fingerprint=source_snapshot.source_fingerprint,
        profile_score=source_snapshot.profile_score,
        score_confidence=source_snapshot.score_confidence,
        public_repo_count=source_snapshot.public_repo_count,
        original_repo_count=source_snapshot.original_repo_count,
        active_repo_count=source_snapshot.active_repo_count,
        total_stars=source_snapshot.total_stars,
        total_forks=source_snapshot.total_forks,
        profile_json=source_snapshot.profile_json,
        analytics_json=source_snapshot.analytics_json,
        generated_at=source_snapshot.generated_at,
    )
    db.add(snapshot)
    db.flush()
    for recommendation in db.query(GitHubRecommendation).filter(
        GitHubRecommendation.snapshot_id == source_snapshot.id,
    ).order_by(GitHubRecommendation.position.asc()).all():
        db.add(GitHubRecommendation(
            snapshot_id=snapshot.id,
            position=recommendation.position,
            component_key=recommendation.component_key,
            title=recommendation.title,
            reason=recommendation.reason,
            action=recommendation.action,
        ))
    return True


def _adopt_unverified_leetcode_profile(db, *, candidate: Candidate) -> bool:
    """Move a requested unverified LeetCode link to the pitch account.

    LeetCode usernames are database-unique.  This explicit pitch-bootstrap
    path only moves an unverified link (never a verified claim) and keeps its
    immutable public snapshots intact, now attributed to the requested demo
    candidate.  It deliberately clears any old verification challenge.
    """
    try:
        from backend.career.leetcode_models import CandidateLeetCodeProfile, LeetCodeProfileSnapshot
    except ImportError:
        return False
    existing = db.query(CandidateLeetCodeProfile).filter(
        CandidateLeetCodeProfile.username == LEETCODE_USERNAME,
    ).first()
    if existing is None or existing.candidate_id == candidate.id or existing.is_verified:
        return False
    if db.query(CandidateLeetCodeProfile).filter(CandidateLeetCodeProfile.candidate_id == candidate.id).first():
        return False
    existing.candidate_id = candidate.id
    existing.verification_code_hash = None
    existing.verification_expires_at = None
    existing.last_source_error = None
    db.query(LeetCodeProfileSnapshot).filter(
        LeetCodeProfileSnapshot.profile_id == existing.id,
    ).update({LeetCodeProfileSnapshot.candidate_id: candidate.id}, synchronize_session=False)
    return True


def _ensure_plan(db, candidate: Candidate) -> CareerPlan:
    active = db.query(CareerPlan).filter(
        CareerPlan.candidate_id == candidate.id,
        CareerPlan.is_active.is_(True),
    ).order_by(CareerPlan.updated_at.desc(), CareerPlan.id.desc()).first()
    if active:
        return active

    request = _plan_request()
    profile = {
        "skills": candidate.skills,
        "experience": candidate.experience,
        "target_roles": ["Applied AI / ML Engineer", "Backend Engineer"],
    }
    result = build_plan_payload(profile, request)
    goal = result["goal"]
    plan = CareerPlan(
        candidate_id=candidate.id,
        goal_mode=request.goal_mode,
        target_role_key=goal["selected_role_key"],
        target_role_label=goal["selected_role_label"],
        target_date=request.target_date,
        location=request.location,
        work_preference=request.work_preference,
        weekly_hours=request.weekly_hours,
        desired_salary_amount=request.desired_salary_amount,
        salary_frequency=request.salary_frequency,
        salary_basis=request.salary_basis,
        input_json=_json({**request.model_dump(mode="json"), "seed_marker": DEMO_MARKER}),
        result_json=_json(result),
        analysis_version=result["analysis_version"],
        is_active=True,
    )
    db.add(plan)
    db.flush()
    for evidence in request.evidence:
        db.add(CareerEvidenceItem(
            candidate_id=candidate.id,
            plan_id=plan.id,
            evidence_type=evidence.evidence_type,
            title=evidence.title,
            details=evidence.details,
            link_url=str(evidence.link_url) if evidence.link_url else None,
            evidence_origin="pitch_demo",
        ))
    milestones: list[CareerPlanMilestone] = []
    for position, milestone in enumerate(result["milestones"], start=1):
        row = CareerPlanMilestone(
            plan_id=plan.id,
            milestone_key=milestone["key"],
            position=position,
            phase=milestone["phase"],
            title=milestone["title"],
            description=milestone["description"],
            completion_condition=milestone["completion_condition"],
            action_route=milestone.get("action_route"),
            effort_hours=milestone["effort_hours"],
            planned_week=milestone["planned_week"],
        )
        db.add(row)
        milestones.append(row)
    db.flush()
    for milestone in milestones[:2]:
        milestone.status = "completed"
        db.add(CareerPlanProgressEvent(
            plan_id=plan.id,
            milestone_id=milestone.id,
            candidate_id=candidate.id,
            status="completed",
            note="Pitch demo: completed evidence milestone.",
        ))
    db.commit()
    db.refresh(plan)
    return plan


def _verification_stub(required_paths: list[str], declared_files: list[str], *, commit_sha: str | None) -> str:
    """Keep pitch records visibly scoped to structural prototype verification."""
    checks = [
        {"key": "repository", "label": "Public GitHub repository", "passed": True, "detail": "Public repository link supplied for this pitch record."},
        {"key": "commit", "label": "Pinned commit", "passed": bool(commit_sha), "detail": "Public commit hash captured when the pitch account was seeded." if commit_sha else "No public commit could be retrieved during seeding."},
        {"key": "file_count", "label": "Declared file count", "passed": True, "detail": f"{len(declared_files)} declared project files."},
        {"key": "required_paths", "label": "Required file names", "passed": True, "detail": f"Required paths declared: {', '.join(required_paths)}."},
        {"key": "reflection", "label": "Build reflection", "passed": True, "detail": "A builder reflection is included."},
    ]
    return _json({
        "is_demo": True,
        "seed_marker": DEMO_MARKER,
        "state": "evidence_ready" if commit_sha else "needs_attention",
        "checks": checks,
        "execution": {
            "state": "not_configured",
            "detail": "Pitch demo records are structurally represented only; the application server did not run repository code.",
        },
        "limitations": [
            "Illustrative demo completion, not a real learner assessment. Artifact checks below are seeded examples, not a sandbox verdict.",
            "This is a pitch account seeded from selected public project links.",
            "Repository contents, deployment health, and authorship still require a dedicated sandbox verifier.",
        ],
    })


def _ensure_completed_mission(
    db,
    *,
    candidate: Candidate,
    plan: CareerPlan,
    mission_key: str,
    repository_url: str,
    reflection: str,
    completed_days_ago: int,
) -> None:
    template = mission_template(mission_key)
    if template is None:
        raise RuntimeError(f"Mission template {mission_key!r} is unavailable")
    assignment = db.query(CareerMissionAssignment).filter(
        CareerMissionAssignment.candidate_id == candidate.id,
        CareerMissionAssignment.mission_key == mission_key,
    ).order_by(CareerMissionAssignment.id.desc()).first()
    completed_at = _now() - timedelta(days=completed_days_ago)
    started_at = completed_at - timedelta(days=int(template["duration_days"]))
    if assignment is None:
        assignment = CareerMissionAssignment(
            candidate_id=candidate.id,
            plan_id=plan.id,
            mission_key=mission_key,
            track=template["track"],
            title=template["title"],
            competency=template["competency"],
            duration_days=int(template["duration_days"]),
            instructions_json=_json({"summary": template["summary"], "steps": template["instructions"]}),
            contract_json=_json(template["contract"]),
            started_at=started_at,
            due_at=started_at + timedelta(days=int(template["duration_days"])),
        )
        db.add(assignment)
        db.flush()
    assignment.status = "completed"
    assignment.title = "Demo · " + template["title"]
    assignment.started_at = started_at
    assignment.due_at = completed_at
    assignment.submitted_at = completed_at
    assignment.plan_id = plan.id
    required_paths = list(template["contract"]["required_paths"])
    declared_files = [*required_paths, "src/main.py", "src/config.py", "tests/test_smoke.py", "docs/decisions.md"]
    submission = db.query(CareerMissionSubmission).filter(CareerMissionSubmission.assignment_id == assignment.id).first()
    if submission is None:
        submission = CareerMissionSubmission(assignment_id=assignment.id, candidate_id=candidate.id)
        db.add(submission)
    submission.repository_url = repository_url
    commit_sha = _latest_public_commit(repository_url)
    if not commit_sha and COMMIT_PATTERN.fullmatch(submission.commit_sha or ""):
        commit_sha = submission.commit_sha
    submission.commit_sha = commit_sha or ""
    submission.deployment_url = None
    submission.demo_url = None
    submission.reflection = reflection
    submission.declared_files_json = _json(declared_files)
    submission.verification_state = "evidence_ready" if commit_sha else "needs_attention"
    submission.verification_json = _verification_stub(required_paths, declared_files, commit_sha=commit_sha)
    # The pitch account should not pollute peer-review discovery with seeded
    # content. It remains visible only to its signed-in owner.
    submission.is_public = False
    submission.submitted_at = completed_at


def _ensure_active_mission(db, *, candidate: Candidate, plan: CareerPlan) -> str:
    active = db.query(CareerMissionAssignment).filter(
        CareerMissionAssignment.candidate_id == candidate.id,
        CareerMissionAssignment.status.in_(("assigned", "in_progress")),
    ).order_by(CareerMissionAssignment.due_at.asc(), CareerMissionAssignment.id.desc()).first()
    if active:
        # Refresh only the known pitch fixture, not work created while rehearsing.
        if active.mission_key == "ml-inference-api" and active.plan_id == plan.id:
            active.started_at = _now() - timedelta(days=3)
            active.due_at = active.started_at + timedelta(days=active.duration_days)
        return active.title
    template = mission_template("ml-inference-api")
    if template is None:
        raise RuntimeError("The applied ML inference mission is unavailable")
    started_at = _now() - timedelta(days=2)
    row = CareerMissionAssignment(
        candidate_id=candidate.id,
        plan_id=plan.id,
        mission_key=template["key"],
        track=template["track"],
        title=template["title"],
        competency=template["competency"],
        duration_days=int(template["duration_days"]),
        status="in_progress",
        instructions_json=_json({"summary": template["summary"], "steps": template["instructions"]}),
        contract_json=_json(template["contract"]),
        started_at=started_at,
        due_at=started_at + timedelta(days=int(template["duration_days"])),
    )
    db.add(row)
    return row.title


def _ensure_practice_evidence(db, candidate: Candidate) -> None:
    now = _now().replace(tzinfo=None)
    rows = [
        ("Pitch demo: Applied AI systems interview", "Applied AI / ML Engineer", now - timedelta(days=22), {"report_status": "ready", "technical_score": 8.4, "confidence_score": 7.8, "behavioral_score": 7.2, "verdict": "Needs Practice"}),
        ("Pitch demo: system design reflection", "Backend Engineer", now - timedelta(days=14), {"report_status": "ready", "technical_score": 7.8, "confidence_score": 8.1, "behavioral_score": 8.4, "verdict": "Interview Ready"}),
        ("Pitch demo: DSA practice", "Applied AI / ML Engineer", now - timedelta(days=7), None),
    ]
    sessions: dict[str, InterviewSession] = {}
    for title, role, ended_at, report in rows:
        session = db.query(InterviewSession).filter(
            InterviewSession.candidate_id == candidate.id,
            InterviewSession.session_title == title,
        ).first()
        if session is None:
            session = InterviewSession(
                candidate_id=candidate.id,
                interview_type="technical" if report else "dsa",
                target_role=role,
                session_title=title,
                status="completed",
                next_action="Review demo evidence",
                final_report_json=_json(report) if report else None,
                created_at=ended_at - timedelta(hours=1),
                started_at=ended_at - timedelta(minutes=45),
                ended_at=ended_at,
                updated_at=ended_at,
            )
            db.add(session)
            db.flush()
        sessions[title] = session

    if not db.query(DsaAttempt).filter(DsaAttempt.session_id == sessions["Pitch demo: DSA practice"].id).first():
        db.add(DsaAttempt(
            session_id=sessions["Pitch demo: DSA practice"].id,
            question_id="pitch-two-sum",
            question_title="Two Sum — pitch practice",
            language="python",
            code_snapshot="def two_sum(nums, target):\n    seen = {}\n    for index, value in enumerate(nums):\n        if target - value in seen: return [seen[target - value], index]\n        seen[value] = index",
            explanation="Used a hash map for one-pass lookup and documented the O(n) time / O(n) space trade-off.",
            run_count=2,
            submit_count=1,
            last_result_json=_json({"all_passed": True, "results": [{"passed": True}, {"passed": True}]}),
            status="submitted",
            created_at=now - timedelta(days=7),
            updated_at=now - timedelta(days=7),
        ))

    if not db.query(ResumeReview).filter(
        ResumeReview.candidate_id == candidate.id,
        ResumeReview.target_role == "Pitch demo — Applied AI / ML Engineer",
    ).first():
        db.add(ResumeReview(
            candidate_id=candidate.id,
            target_role="Pitch demo — Applied AI / ML Engineer",
            ats_score=84.0,
            extracted_json=_json({"name": candidate.name, "skills": ["Python", "FastAPI", "React", "PostgreSQL", "LangGraph"]}),
            suggestions_json=_json(["Keep project outcomes quantified.", "Continue linking public repository evidence."]),
            raw_review_json=_json({
                "deterministic_checks": {
                    "profile_summary_concise": True,
                    "skills_section_present": True,
                    "experience_present": False,
                    "projects_present": True,
                    "quantified_evidence_present": True,
                    "github_present": True,
                    "linkedin_present": False,
                    "fresher_project_path": True,
                },
                "top_priorities": ["Keep shipped projects current.", "Add one scoped impact metric per project."],
            }),
            created_at=now - timedelta(days=10),
        ))

    memory = db.query(CandidateMemory).filter(CandidateMemory.candidate_id == candidate.id).first()
    if memory is None:
        memory = CandidateMemory(candidate_id=candidate.id)
        db.add(memory)
    memory.interview_count = 2
    memory.strengths_json = _json(["Structured technical explanations", "Evidence-led project storytelling"])
    memory.weaknesses_json = _json(["Make trade-offs more concise under time pressure"])
    memory.improvement_areas_json = _json(["Explain ML evaluation limits before presenting a score"])
    memory.last_summary = "Pitch demo evidence summary."
    db.commit()


def seed_pitch_account(*, email: str, password: str, name: str, adopt_unverified_public_profiles: bool = False) -> dict[str, Any]:
    db = SessionLocal()
    try:
        candidate = _ensure_candidate(db, email=email, password=password, name=name)
        plan = _ensure_plan(db, candidate)
        _ensure_completed_mission(
            db,
            candidate=candidate,
            plan=plan,
            mission_key="ml-evaluation-demo",
            repository_url="https://github.com/JackivGarg/Luggage-Sentiments",
            reflection="Pitch demo record: framed a bounded classification workflow, documented evaluation limitations, and presented a small practical model experience.",
            completed_days_ago=19,
        )
        _ensure_completed_mission(
            db,
            candidate=candidate,
            plan=plan,
            mission_key="ml-product-clone",
            repository_url="https://github.com/JackivGarg/LangGraph-LangChain",
            reflection="Pitch demo record: built an inspectable AI product flow, made model boundaries visible, and documented responsible-use trade-offs.",
            completed_days_ago=5,
        )
        active_title = _ensure_active_mission(db, candidate=candidate, plan=plan)
        _ensure_practice_evidence(db, candidate)
        journey = enrich_pitch_journey(db, candidate=candidate, plan=plan)
        settings = db.query(CareerProofProfile).filter(CareerProofProfile.candidate_id == candidate.id).first()
        if settings is None:
            settings = CareerProofProfile(candidate_id=candidate.id)
            db.add(settings)
        settings.headline = "Pitch demo portfolio: practical AI work, public learning signals, and the next build in progress."
        settings.is_public = False
        db.commit()

        connection_notes: dict[str, str] = {}
        if adopt_unverified_public_profiles:
            if _reuse_unverified_github_snapshot(db, candidate=candidate):
                connection_notes["github"] = "reused_unverified_public_snapshot"
            if _adopt_unverified_leetcode_profile(db, candidate=candidate):
                connection_notes["leetcode"] = "adopted_unverified_public_profile"
            db.commit()
        for label, connector, value in (
            ("github", connect_github_profile, GITHUB_URL),
            ("leetcode", connect_leetcode_profile, LEETCODE_USERNAME),
        ):
            if label in connection_notes:
                continue
            if connector is None:
                connection_notes[label] = "optional_public_profile_module_not_installed"
                continue
            try:
                connector(db, candidate.id, value)
                connection_notes[label] = "connected_public_profile_unverified"
            except Exception as exc:  # Public sources are enrichment; keep the local pitch account usable without them.
                db.rollback()
                connection_notes[label] = f"unavailable:{type(exc).__name__}"

        invalidate_readiness_cache(candidate.id)
        cache_service.delete(cache_service.key("candidate", candidate.id, "career-activity", 12))
        cache_service.delete(cache_service.key("candidate", candidate.id, "career-planner", "current"))
        readiness = get_or_create_readiness(db, candidate.id)
        completed_missions = db.query(CareerMissionAssignment).filter(
            CareerMissionAssignment.candidate_id == candidate.id,
            CareerMissionAssignment.status == "completed",
        ).count()
        return {
            "candidate_id": candidate.id,
            "email": candidate.email,
            "plan_id": plan.id,
            "completed_missions": completed_missions,
            "active_mission": active_title,
            "github": connection_notes.get("github"),
            "leetcode": connection_notes.get("leetcode"),
            "readiness_confidence": readiness.get("confidence"),
            "readiness_score": readiness.get("overall_score"),
            "demo_journey": journey,
        }
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed a local pitch/demo candidate account without embedding its password.")
    parser.add_argument("--email", required=True, help="Candidate email address for the pitch account.")
    parser.add_argument("--name", default="Jackiv Builds", help="Candidate display name.")
    parser.add_argument("--password-env", default="INTERVIEWER_PITCH_DEMO_PASSWORD", help="Environment variable that contains the password.")
    parser.add_argument("--smoke-test", action="store_true", help="Check login and existing dashboard APIs in-process without starting servers or running startup migrations.")
    parser.add_argument(
        "--adopt-unverified-public-profiles",
        action="store_true",
        help="Reuse only requested, unverified public-profile records already stored locally. Verified accounts are never moved.",
    )
    args = parser.parse_args()
    password = os.getenv(args.password_env, "")
    if not password:
        raise SystemExit(f"Set {args.password_env} before running this script. The password is never printed or committed.")
    result = seed_pitch_account(
        email=args.email.strip().lower(),
        password=password,
        name=args.name.strip() or "Pitch demo",
        adopt_unverified_public_profiles=args.adopt_unverified_public_profiles,
    )
    print("pitch_demo_seeded=true")
    for key in ("candidate_id", "email", "plan_id", "completed_missions", "active_mission", "github", "leetcode", "readiness_confidence", "readiness_score"):
        print(f"{key}={result[key]}")
    print("demo_journey=" + _json(result["demo_journey"]))
    # A successful command means both the write and the actual read paths work.
    with SessionLocal() as db:
        from backend.career.mission_service import career_proof_card, mission_dashboard
        from backend.community.service import list_bookmarked_posts, list_joined_feed
        candidate = db.query(Candidate).filter(Candidate.email == args.email.strip().lower()).one()
        assert candidate.role == "candidate" and verify_password(password, candidate.password)
        tasks = mission_dashboard(db, candidate)
        proof = career_proof_card(db, candidate)
        assert tasks["active_mission"] and tasks["proof_summary"]["completed_missions"] >= 2
        assert len(proof["proofs"]) >= 2 and len(proof["roadmap_milestones"]) >= 2
        assert list_bookmarked_posts(db, candidate.id)
        assert list_joined_feed(db, candidate.id, limit=20)["posts"]
        print("pitch_demo_verified=true")
    if args.smoke_test:
        from backend.scripts.check_pitch_demo import check_pitch_demo
        check_pitch_demo(email=args.email.strip().lower(), password=password)


if __name__ == "__main__":
    main()
