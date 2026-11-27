from __future__ import annotations

import hashlib
import json
from datetime import datetime, timedelta, timezone
from typing import Any, Iterable

from sqlalchemy import or_
from sqlalchemy.orm import Session

from backend.career.github_review_service import get_verified_readiness_evidence as get_verified_github_readiness_evidence
from backend.career.leetcode_review_service import get_verified_readiness_evidence
from backend.models import CandidateMemory, DsaAttempt, InterviewSession, ResumeReview
from backend.platform.time import utc_now
from backend.readiness.models import PlacementReadinessDimension, PlacementReadinessSnapshot

READINESS_ALGORITHM_VERSION = "readiness-v5"

DIMENSION_LABELS = {
    "resume": "Resume readiness",
    "communication": "Communication",
    "technical": "Technical reasoning",
    "dsa": "DSA / problem solving",
    "behavioral": "Behavioural performance",
    "consistency": "Consistency and practice",
    "portfolio": "Public project portfolio",
}

DIMENSION_WEIGHTS = {
    # Existing v4 weights are scaled uniformly. With no GitHub evidence the
    # normalized result is therefore identical; a verified GitHub portfolio
    # can only contribute through its separate 10% signal.
    "resume": 0.135,
    "communication": 0.18,
    "technical": 0.225,
    "dsa": 0.18,
    "behavioral": 0.135,
    "consistency": 0.045,
    "portfolio": 0.10,
}

RECOMMENDATIONS = {
    "resume": ("Strengthen your resume evidence", "Run a fresh resume analysis and add measurable outcomes to your strongest projects."),
    "communication": ("Make your reasoning easier to follow", "Complete a verbal interview and practise concise, structured explanations."),
    "technical": ("Deepen technical reasoning", "Complete a technical interview and explain trade-offs, edge cases, and alternatives."),
    "dsa": ("Improve DSA explanation and execution", "Complete a medium DSA interview and narrate complexity and edge cases before coding."),
    "behavioral": ("Build stronger behavioural evidence", "Complete a behavioural interview using specific STAR examples and measurable impact."),
    "consistency": ("Build a steadier practice rhythm", "Complete one focused practice activity this week and review its report."),
    "portfolio": ("Strengthen your public project portfolio", "Connect a verified public GitHub profile, then make one original project easy to understand from its public metadata."),
}

RECOMMENDATION_ROUTES = {
    "resume": "resume",
    "communication": "predefined",
    "technical": "predefined",
    "dsa": "predefined",
    "behavioral": "custom",
    "consistency": "career",
    "portfolio": "career",
}


def _loads(value: str | None, fallback: Any) -> Any:
    if not value:
        return fallback
    try:
        return json.loads(value)
    except (TypeError, ValueError):
        return fallback


def _score_100(value: Any) -> float | None:
    if not isinstance(value, (int, float)):
        return None
    numeric = float(value)
    if 0 <= numeric <= 10:
        numeric *= 10
    return round(max(0.0, min(100.0, numeric)), 1)


def _mean(values: Iterable[float | None]) -> float | None:
    available = [float(value) for value in values if value is not None]
    return round(sum(available) / len(available), 1) if available else None


def _ready_report(value: str | None) -> dict[str, Any] | None:
    report = _loads(value, {})
    if not isinstance(report, dict):
        return None
    if report.get("report_status") == "ready":
        return report
    if report.get("verdict") in {"Strong Performance", "Interview Ready", "Needs Practice", "Significant Gaps"}:
        if any(isinstance(report.get(key), (int, float)) for key in ("technical_score", "behavioral_score", "confidence_score")):
            return report
    return None


def _dsa_attempt_score(attempt: dict[str, Any]) -> float | None:
    result = attempt.get("result") if isinstance(attempt.get("result"), dict) else {}
    if result.get("all_passed") is True:
        return 100.0
    results = result.get("results") if isinstance(result.get("results"), list) else []
    if results:
        passed = sum(1 for row in results if isinstance(row, dict) and (row.get("passed") is True or row.get("status") == "passed"))
        return round((passed / len(results)) * 100, 1)
    return None


def _consistency_score(activity_dates: list[datetime]) -> float | None:
    if len(activity_dates) < 3:
        return None
    now = utc_now()
    normalized_dates = [
        date.astimezone(timezone.utc).replace(tzinfo=None) if date.tzinfo is not None else date
        for date in activity_dates
    ]
    recent = [date for date in normalized_dates if date >= now - timedelta(days=28)]
    if not recent:
        return 0.0
    active_weeks = {int((now - date).days // 7) for date in recent}
    weekly_coverage = min(len(active_weeks), 4) / 4
    activity_coverage = min(len(recent), 8) / 8
    return round((weekly_coverage * 60) + (activity_coverage * 40), 1)


def _resume_readiness_insights(latest_resume: dict[str, Any] | None) -> dict[str, Any] | None:
    """Bring observable resume checks into readiness without another LLM call."""
    if not latest_resume:
        return None
    raw = latest_resume.get("raw_review") if isinstance(latest_resume.get("raw_review"), dict) else {}
    checks = raw.get("deterministic_checks") if isinstance(raw.get("deterministic_checks"), dict) else {}
    if not checks:
        return None
    labels = {
        "profile_summary_concise": "Concise profile summary",
        "skills_section_present": "Dedicated skills section",
        "experience_present": "Experience section",
        "projects_present": "Projects section",
        "quantified_evidence_present": "Quantified outcomes",
        "github_present": "GitHub link",
        "linkedin_present": "LinkedIn link",
    }
    passed = [label for key, label in labels.items() if checks.get(key) is True]
    missing = [label for key, label in labels.items() if checks.get(key) is not True]
    return {
        "review_id": latest_resume.get("id"),
        "score": _score_100(latest_resume.get("ats_score")),
        "passed": passed,
        "missing": missing,
        "fresher_project_path": checks.get("fresher_project_path") is True,
    }


def build_readiness_payload(
    *,
    interviews: list[dict[str, Any]],
    resume_reviews: list[dict[str, Any]],
    dsa_attempts: list[dict[str, Any]],
    candidate_memory: dict[str, Any] | None = None,
    leetcode_evidence: dict[str, Any] | None = None,
    github_evidence: dict[str, Any] | None = None,
    previous_score: float | None = None,
    generated_at: datetime | None = None,
) -> dict[str, Any]:
    report_rows = [row for row in interviews if isinstance(row.get("report"), dict)]
    latest_resume = resume_reviews[0] if resume_reviews else None
    resume_insights = _resume_readiness_insights(latest_resume)
    activity_dates = [
        row["completed_at"] for row in interviews if isinstance(row.get("completed_at"), datetime)
    ] + [
        row["created_at"] for row in resume_reviews if isinstance(row.get("created_at"), datetime)
    ] + [
        row["created_at"] for row in dsa_attempts if isinstance(row.get("created_at"), datetime)
    ]

    verified_leetcode = bool(isinstance(leetcode_evidence, dict) and leetcode_evidence.get("verified") is True)
    verified_github = bool(isinstance(github_evidence, dict) and github_evidence.get("verified") is True)
    internal_dsa_score = _mean(_dsa_attempt_score(row) for row in dsa_attempts)
    external_dsa_score = _score_100(leetcode_evidence.get("profile_score")) if verified_leetcode and isinstance(leetcode_evidence, dict) else None
    internal_consistency_score = _consistency_score(activity_dates)
    external_consistency_score = _score_100(leetcode_evidence.get("consistency_score")) if verified_leetcode and isinstance(leetcode_evidence, dict) else None
    portfolio_score = _score_100(github_evidence.get("profile_score")) if verified_github and isinstance(github_evidence, dict) else None
    if internal_dsa_score is not None and external_dsa_score is not None:
        dsa_score = round((internal_dsa_score * 0.70) + (external_dsa_score * 0.30), 1)
    else:
        dsa_score = internal_dsa_score if internal_dsa_score is not None else external_dsa_score
    if internal_consistency_score is not None and external_consistency_score is not None:
        consistency_score = round((internal_consistency_score * 0.60) + (external_consistency_score * 0.40), 1)
    else:
        consistency_score = internal_consistency_score if internal_consistency_score is not None else external_consistency_score

    scores = {
        "resume": _score_100(latest_resume.get("ats_score")) if latest_resume else None,
        "communication": _mean(_score_100(row["report"].get("confidence_score")) for row in report_rows),
        "technical": _mean(_score_100(row["report"].get("technical_score")) for row in report_rows),
        "dsa": dsa_score,
        "behavioral": _mean(_score_100(row["report"].get("behavioral_score")) for row in report_rows),
        "consistency": consistency_score,
        "portfolio": portfolio_score,
    }
    counts = {
        "resume": len(resume_reviews),
        "communication": len(report_rows),
        "technical": len(report_rows),
        "dsa": len(dsa_attempts) + (1 if verified_leetcode else 0),
        "behavioral": len(report_rows),
        "consistency": len(activity_dates) + (1 if verified_leetcode else 0),
        "portfolio": 1 if verified_github else 0,
    }
    explanations = {
        "resume": "Latest completed or standalone resume review." if scores["resume"] is not None else "Complete a resume analysis to unlock this dimension.",
        "communication": "Average confidence/communication score from ready interview reports." if scores["communication"] is not None else "Complete a substantial interview to unlock this dimension.",
        "technical": "Average technical score from ready interview reports." if scores["technical"] is not None else "Complete a technical interview to unlock this dimension.",
        "dsa": (
            "Blends verified test-case results from completed DSA attempts with a verified public LeetCode profile score."
            if internal_dsa_score is not None and external_dsa_score is not None
            else "Verified test-case results from submitted DSA attempts in completed sessions."
            if internal_dsa_score is not None
            else "Verified public LeetCode profile activity."
            if external_dsa_score is not None
            else "Submit a DSA attempt with execution results or verify a public LeetCode profile to unlock this dimension."
        ),
        "behavioral": "Average behavioural score from ready interview reports." if scores["behavioral"] is not None else "Complete an interview with behavioural evidence to unlock this dimension.",
        "consistency": (
            "Blends completed platform activity with verified public LeetCode activity from the last four weeks."
            if internal_consistency_score is not None and external_consistency_score is not None
            else "Completed evidence across the last four weeks."
            if internal_consistency_score is not None
            else "Verified public LeetCode activity across the last four weeks."
            if external_consistency_score is not None
            else "Complete at least three practice activities or verify a public LeetCode profile to unlock consistency."
        ),
        "portfolio": (
            "Verified public GitHub portfolio metadata. This is separate from technical interview and DSA performance."
            if portfolio_score is not None
            else "Verify a public GitHub profile in Career to add an optional public project-portfolio signal."
        ),
    }
    dimensions = [
        {
            "key": key,
            "label": DIMENSION_LABELS[key],
            "score": scores[key],
            "evidence_count": counts[key],
            "explanation": explanations[key],
        }
        for key in DIMENSION_LABELS
    ]

    scored_keys = [key for key, score in scores.items() if score is not None]
    evidence = {
        "completed_interviews": len(interviews),
        "ready_interview_reports": len(report_rows),
        "resume_reviews": len(resume_reviews),
        "submitted_dsa_attempts": len(dsa_attempts),
        "verified_leetcode_profiles": 1 if verified_leetcode else 0,
        "verified_github_profiles": 1 if verified_github else 0,
        "leetcode": {
            "connected": bool(isinstance(leetcode_evidence, dict) and leetcode_evidence.get("connected")),
            "verified": verified_leetcode,
            "username": leetcode_evidence.get("username") if isinstance(leetcode_evidence, dict) else None,
            "snapshot_id": leetcode_evidence.get("snapshot_id") if isinstance(leetcode_evidence, dict) else None,
            "profile_score": external_dsa_score,
            "total_solved": leetcode_evidence.get("total_solved") if isinstance(leetcode_evidence, dict) else None,
            "last_synced_at": leetcode_evidence.get("last_synced_at") if isinstance(leetcode_evidence, dict) else None,
        },
        "github": {
            "connected": bool(isinstance(github_evidence, dict) and github_evidence.get("connected")),
            "verified": verified_github,
            "username": github_evidence.get("username") if isinstance(github_evidence, dict) else None,
            "snapshot_id": github_evidence.get("snapshot_id") if isinstance(github_evidence, dict) else None,
            "profile_score": portfolio_score,
            "owned_public_repos": github_evidence.get("owned_public_repos") if isinstance(github_evidence, dict) else None,
            "active_repos": github_evidence.get("active_repos") if isinstance(github_evidence, dict) else None,
            "last_synced_at": github_evidence.get("last_synced_at") if isinstance(github_evidence, dict) else None,
        },
        "memory_patterns_available": bool(candidate_memory),
    }
    evidence["total"] = evidence["ready_interview_reports"] + evidence["resume_reviews"] + evidence["submitted_dsa_attempts"] + evidence["verified_leetcode_profiles"] + evidence["verified_github_profiles"]
    source_types = sum(1 for key in ("ready_interview_reports", "resume_reviews", "submitted_dsa_attempts", "verified_leetcode_profiles", "verified_github_profiles") if evidence[key] > 0)
    enough_for_overall = len(scored_keys) >= 2 and evidence["total"] >= 2
    if enough_for_overall:
        active_weight = sum(DIMENSION_WEIGHTS[key] for key in scored_keys)
        overall = round(sum(float(scores[key]) * DIMENSION_WEIGHTS[key] for key in scored_keys) / active_weight, 1)
    else:
        overall = None

    if overall is None:
        confidence = "not_enough_evidence"
    elif source_types >= 3 and evidence["total"] >= 6:
        confidence = "high"
    elif source_types >= 2 and evidence["total"] >= 3:
        confidence = "medium"
    else:
        confidence = "low"

    missing = [DIMENSION_LABELS[key] for key in DIMENSION_LABELS if scores[key] is None]
    if overall is None:
        missing_key = next((key for key in ("technical", "resume", "dsa", "behavioral") if scores[key] is None), "consistency")
        title, action = RECOMMENDATIONS[missing_key]
        recommendation = {"dimension": missing_key, "title": title, "action": action, "route": RECOMMENDATION_ROUTES[missing_key], "reason": "More independent evidence is needed before an overall score is shown."}
    else:
        weakest = min(scored_keys, key=lambda key: float(scores[key]))
        title, action = RECOMMENDATIONS[weakest]
        recommendation = {"dimension": weakest, "title": title, "action": action, "route": RECOMMENDATION_ROUTES[weakest], "reason": f"{DIMENSION_LABELS[weakest]} is currently your lowest measured dimension at {scores[weakest]:.0f}."}

    memory_areas = candidate_memory.get("improvement_areas") if isinstance(candidate_memory, dict) else None
    if isinstance(memory_areas, list) and memory_areas:
        recommendation["memory_context"] = str(memory_areas[0])[:300]

    delta = round(overall - previous_score, 1) if overall is not None and previous_score is not None else None
    trend = {
        "delta": delta,
        "direction": "up" if delta is not None and delta > 0 else "down" if delta is not None and delta < 0 else "steady" if delta == 0 else "new",
        "previous_score": previous_score,
    }
    cutoff = generated_at or utc_now()
    evidence["sources"] = {
        "interviews": [{"id": row["id"], "completed_at": row["completed_at"].isoformat()} for row in interviews if isinstance(row.get("completed_at"), datetime)],
        "resume_reviews": [{"id": row["id"], "created_at": row["created_at"].isoformat()} for row in resume_reviews if isinstance(row.get("created_at"), datetime)],
        "dsa_attempts": [{"id": row["id"], "created_at": row["created_at"].isoformat()} for row in dsa_attempts if isinstance(row.get("created_at"), datetime)],
        "leetcode": [{
            "username": evidence["leetcode"]["username"],
            "snapshot_id": evidence["leetcode"]["snapshot_id"],
            "last_synced_at": evidence["leetcode"]["last_synced_at"],
        }] if verified_leetcode else [],
        "github": [{
            "username": evidence["github"]["username"],
            "snapshot_id": evidence["github"]["snapshot_id"],
            "owned_public_repos": evidence["github"]["owned_public_repos"],
            "active_repos": evidence["github"]["active_repos"],
        }] if verified_github else [],
    }
    confidence_progress = min(100, round((min(evidence["total"], 6) / 6 * 70) + (min(source_types, 4) / 4 * 30)))
    return {
        "overall_score": overall,
        "confidence": confidence,
        "confidence_progress": confidence_progress,
        "algorithm_version": READINESS_ALGORITHM_VERSION,
        "evidence_cutoff_at": cutoff.isoformat(),
        "generated_at": cutoff.isoformat(),
        "evidence": evidence,
        "dimensions": dimensions,
        "missing_evidence": missing,
        "trend": trend,
        "recommendation": recommendation,
        "resume_insights": resume_insights,
        "methodology": "Only completed sessions with ready reports, standalone/completed-session resume reviews, submitted DSA results, verified public LeetCode profile evidence, and an optional verified public GitHub portfolio are included. Connected but unverified public profiles never affect this score. GitHub contributes only to the separate public project-portfolio dimension.",
    }


def get_or_create_readiness(db: Session, candidate_id: int) -> dict[str, Any]:
    sessions = db.query(
        InterviewSession.id,
        InterviewSession.final_report_json,
        InterviewSession.ended_at,
        InterviewSession.updated_at,
    ).filter(
        InterviewSession.candidate_id == candidate_id,
        InterviewSession.status == "completed",
    ).order_by(InterviewSession.ended_at.desc(), InterviewSession.id.desc()).all()
    interviews = []
    for row in sessions:
        report = _ready_report(row.final_report_json)
        if report:
            interviews.append({"id": row.id, "report": report, "completed_at": row.ended_at or row.updated_at})

    reviews = (
        db.query(ResumeReview.id, ResumeReview.ats_score, ResumeReview.created_at, ResumeReview.raw_review_json)
        .outerjoin(InterviewSession, ResumeReview.session_id == InterviewSession.id)
        .filter(
            ResumeReview.candidate_id == candidate_id,
            or_(ResumeReview.session_id.is_(None), InterviewSession.status == "completed"),
        )
        .order_by(ResumeReview.created_at.desc(), ResumeReview.id.desc())
        .all()
    )
    resume_reviews = [
        {"id": row.id, "ats_score": row.ats_score, "created_at": row.created_at, "raw_review": _loads(row.raw_review_json, {})}
        for row in reviews
    ]
    attempts = (
        db.query(DsaAttempt.id, DsaAttempt.last_result_json, DsaAttempt.created_at)
        .join(InterviewSession, DsaAttempt.session_id == InterviewSession.id)
        .filter(
            InterviewSession.candidate_id == candidate_id,
            InterviewSession.status == "completed",
            or_(DsaAttempt.status == "submitted", DsaAttempt.submit_count > 0),
        )
        .order_by(DsaAttempt.created_at.desc(), DsaAttempt.id.desc())
        .all()
    )
    dsa_attempts = [
        {"id": row.id, "result": _loads(row.last_result_json, {}), "created_at": row.created_at}
        for row in attempts
    ]
    memory_row = db.query(
        CandidateMemory.interview_count,
        CandidateMemory.strengths_json,
        CandidateMemory.weaknesses_json,
        CandidateMemory.improvement_areas_json,
        CandidateMemory.updated_at,
    ).filter(CandidateMemory.candidate_id == candidate_id).first()
    candidate_memory = None
    if memory_row:
        candidate_memory = {
            "interview_count": memory_row.interview_count,
            "strengths": _loads(memory_row.strengths_json, []),
            "weaknesses": _loads(memory_row.weaknesses_json, []),
            "improvement_areas": _loads(memory_row.improvement_areas_json, []),
            "updated_at": str(memory_row.updated_at),
        }
    leetcode_evidence = get_verified_readiness_evidence(db, candidate_id)
    github_evidence = get_verified_github_readiness_evidence(db, candidate_id)
    fingerprint_source = {
        "algorithm_version": READINESS_ALGORITHM_VERSION,
        "interviews": [
            {"id": row["id"], "report": row["report"], "completed_at": str(row.get("completed_at"))}
            for row in interviews
        ],
        "resume_reviews": [
            {"id": row["id"], "ats_score": row["ats_score"], "created_at": str(row.get("created_at")), "raw_review": row.get("raw_review", {})}
            for row in resume_reviews
        ],
        "dsa_attempts": [
            {"id": row["id"], "result": row["result"], "created_at": str(row.get("created_at"))}
            for row in dsa_attempts
        ],
        "candidate_memory": candidate_memory,
        "leetcode": leetcode_evidence,
        # Sync timestamps deliberately stay out of this fingerprint. A refresh
        # with unchanged public portfolio data must not create a fake readiness
        # history point.
        "github": {
            key: github_evidence.get(key)
            for key in ("connected", "verified", "username", "snapshot_id", "profile_score", "owned_public_repos", "active_repos")
        },
    }
    fingerprint = hashlib.sha256(json.dumps(fingerprint_source, sort_keys=True).encode("utf-8")).hexdigest()
    existing = db.query(PlacementReadinessSnapshot).filter(
        PlacementReadinessSnapshot.candidate_id == candidate_id,
        PlacementReadinessSnapshot.source_fingerprint == fingerprint,
    ).order_by(PlacementReadinessSnapshot.generated_at.desc()).first()
    if existing:
        dimensions = db.query(PlacementReadinessDimension).filter(
            PlacementReadinessDimension.snapshot_id == existing.id
        ).order_by(PlacementReadinessDimension.id.asc()).all()
        stored = _loads(existing.evidence_json, {})
        stored["dimensions"] = [
            {
                "key": row.dimension_key,
                "label": DIMENSION_LABELS.get(row.dimension_key, row.dimension_key),
                "score": row.score,
                "evidence_count": row.evidence_count,
                "explanation": row.explanation,
            }
            for row in dimensions
        ]
        stored["recommendation"] = _loads(existing.recommendation_json, {})
        stored["snapshot_id"] = existing.id
        stored.setdefault("algorithm_version", existing.algorithm_version)
        stored.setdefault("evidence_cutoff_at", existing.evidence_cutoff_at.isoformat())
        return stored

    previous = db.query(PlacementReadinessSnapshot).filter(
        PlacementReadinessSnapshot.candidate_id == candidate_id,
        PlacementReadinessSnapshot.algorithm_version == READINESS_ALGORITHM_VERSION,
        PlacementReadinessSnapshot.overall_score.is_not(None),
    ).order_by(PlacementReadinessSnapshot.generated_at.desc()).first()
    payload = build_readiness_payload(
        interviews=interviews,
        resume_reviews=resume_reviews,
        dsa_attempts=dsa_attempts,
        candidate_memory=candidate_memory,
        leetcode_evidence=leetcode_evidence,
        github_evidence=github_evidence,
        previous_score=previous.overall_score if previous else None,
    )
    snapshot = PlacementReadinessSnapshot(
        candidate_id=candidate_id,
        overall_score=payload["overall_score"],
        confidence=payload["confidence"],
        evidence_count=payload["evidence"]["total"],
        source_fingerprint=fingerprint,
        evidence_json=json.dumps({key: value for key, value in payload.items() if key not in {"dimensions", "recommendation"}}, ensure_ascii=False),
        recommendation_json=json.dumps(payload["recommendation"], ensure_ascii=False),
        algorithm_version=READINESS_ALGORITHM_VERSION,
        evidence_cutoff_at=datetime.fromisoformat(payload["evidence_cutoff_at"]),
    )
    db.add(snapshot)
    db.flush()
    for row in payload["dimensions"]:
        db.add(PlacementReadinessDimension(
            snapshot_id=snapshot.id,
            dimension_key=row["key"],
            score=row["score"],
            evidence_count=row["evidence_count"],
            explanation=row["explanation"],
        ))
    db.commit()
    db.refresh(snapshot)
    payload["snapshot_id"] = snapshot.id
    return payload


def get_readiness_history(db: Session, candidate_id: int, limit: int = 12) -> dict[str, Any]:
    rows = db.query(PlacementReadinessSnapshot).filter(
        PlacementReadinessSnapshot.candidate_id == candidate_id,
    ).order_by(
        PlacementReadinessSnapshot.generated_at.desc(),
        PlacementReadinessSnapshot.id.desc(),
    ).limit(max(2, min(limit, 24))).all()
    history = [
        {
            "snapshot_id": row.id,
            "overall_score": row.overall_score,
            "confidence": row.confidence,
            "evidence_count": row.evidence_count,
            "algorithm_version": row.algorithm_version,
            "generated_at": row.generated_at.isoformat(),
        }
        for row in reversed(rows)
    ]
    return {"history": history, "count": len(history)}
