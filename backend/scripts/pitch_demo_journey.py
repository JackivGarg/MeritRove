"""Repeatable, explicitly illustrative student journey for the pitch account.

No migrations, paid model calls, verified external claims, or other users' data
are needed. Support actors have reserved .example.test addresses and random,
unpublished passwords. Existing unmarked account activity is left alone.
"""

from __future__ import annotations

import hashlib
import json
import secrets
from datetime import UTC, datetime, timedelta

from backend.auth import get_password_hash
from backend.career.mission_models import CareerMissionPeerReview, CareerMissionSubmission
from backend.career.planner_models import CareerPlanMilestone, CareerPlanProgressEvent
from backend.community.models import (
    Community, CommunityCircle, CommunityCircleInvitation, CommunityCircleMembership,
    CommunityCircleMessage, CommunityComment, CommunityMembership, CommunityPost, CommunityReaction,
)
from backend.community.routes import invalidate_candidate_community_cache
from backend.models import Candidate, CandidateMemory, InterviewEvent, InterviewSession, ResumeReview
from backend.readiness.models import PlacementReadinessDimension, PlacementReadinessSnapshot
from backend.readiness.service import READINESS_ALGORITHM_VERSION, build_readiness_payload


MARKER = "pitch-demo-v2"


def _json(value):
    return json.dumps(value, ensure_ascii=False)


def _upsert(db, model, identity: dict, **values):
    """Stable natural keys prevent duplicates on rehearsal refreshes."""
    row = db.query(model).filter_by(**identity).first()
    if row is None:
        row = model(**identity)
        db.add(row)
    for key, value in values.items():
        setattr(row, key, value)
    db.flush()
    return row


def _practice(db, candidate, now):
    # Lower baseline -> improvement -> harder-round setback -> recovery.
    stages = [
        (35, "Pitch demo: Applied AI systems interview", 5.2, 5.6, 5.0,
         "Explained the prototype clearly but confused validation and test datasets.",
         "Explain train/validation/test separation with one concrete example."),
        (26, "Pitch demo: system design reflection", 6.5, 6.8, 6.2,
         "Added request validation and explained a bounded API workflow; load estimates remain vague.",
         "Estimate requests per second before choosing a cache or database."),
        (18, "Pitch demo: ML evaluation setback", 4.2, 5.0, 4.4,
         "A harder follow-up exposed data leakage and uncertainty about imbalanced-class metrics.",
         "Rebuild the split, compare a dummy baseline, and justify precision versus recall."),
        (9, "Pitch demo: Backend recovery", 7.2, 7.4, 7.0,
         "Improved failure handling and test design after feedback; time-boxing still needs practice.",
         "Practise a two-minute trade-off explanation with one failure case."),
        (2, "Pitch demo: Applied AI progress review", 7.8, 7.2, 7.6,
         "Defended the evaluation split and API decisions with examples; model monitoring is still a gap.",
         "Add drift monitoring and a measurable rollback trigger to the next task."),
    ]
    evidence = []
    for days, title, technical, behavioral, reasoning, summary, next_step in stages:
        ended = now - timedelta(days=days)
        report = {
            "report_status": "ready", "is_demo": True, "seed_marker": MARKER,
            "technical_score": technical, "behavioral_score": behavioral,
            "confidence_score": reasoning,
            "verdict": "Interview Ready" if technical >= 7 else "Needs Practice",
            "summary": "Illustrative pitch demo. " + summary,
            "strengths": ["Explains practical implementation choices", "Uses feedback to revise the approach"],
            "weaknesses": [next_step],
            "roundwise_analysis": [{"round": "Technical discussion", "summary": summary}],
            "per_topic_breakdown": [{"topic": "Applied ML and API reliability", "summary": summary}],
            "top_improvements": [{"area": "Next practice", "action": next_step}],
        }
        session = _upsert(db, InterviewSession,
            {"candidate_id": candidate.id, "session_title": title},
            interview_type="normal", target_role="Applied AI / ML Engineer", status="completed",
            next_action=next_step, final_report_json=_json(report),
            created_at=ended - timedelta(minutes=40), started_at=ended - timedelta(minutes=35),
            ended_at=ended, updated_at=ended)
        # Reports have readable context, not just unexplained numerical scores.
        _upsert(db, InterviewEvent, {"session_id": session.id, "event_type": "pitch_demo_context"},
            actor="system", payload_json=_json({"is_demo": True, "summary": summary, "next_step": next_step}),
            created_at=ended)
        evidence.append({"id": session.id, "report": report, "completed_at": ended})

    resume_evidence = []
    for days, score, label, quantified in [(30, 58, "Baseline", False), (4, 79, "Revised", True)]:
        created = now - timedelta(days=days)
        title = f"Pitch demo — Applied AI / ML Engineer ({label})"
        review = {
            "is_demo": True, "seed_marker": MARKER, "analysis_mode": "review",
            "ats_score": score, "score_label": "Illustrative resume quality",
            "summary": ("Demo: projects are visible but outcomes and evidence links are weak."
                        if not quantified else "Demo: stronger project evidence; production experience remains a gap."),
            "strengths": ["Clear Python and API focus", "Inspectable practical project links"],
            "top_priorities": ["Add one reproducible evaluation result", "Explain personal contribution and limitations"],
            "keyword_gaps": ["Model monitoring", "CI/CD"],
            "deterministic_checks": {
                "profile_summary_concise": True, "skills_section_present": True,
                "experience_present": False, "projects_present": True,
                "quantified_evidence_present": quantified, "github_present": True,
                "linkedin_present": True, "fresher_project_path": True,
            },
            "section_model_reviews": {
                "projects": {"quality": "strong" if quantified else "needs_work",
                             "issues": ["Keep measured results reproducible; do not claim production scale."]},
                "experience": {"quality": "needs_work", "issues": ["No production employment evidence yet."]},
            },
        }
        row = _upsert(db, ResumeReview, {"candidate_id": candidate.id, "target_role": title},
            ats_score=score, extracted_json=_json({"name": candidate.name,
                "skills": ["Python", "FastAPI", "React", "PostgreSQL"]}),
            suggestions_json=_json(review["top_priorities"]), raw_review_json=_json(review), created_at=created)
        resume_evidence.append({"id": row.id, "ats_score": score, "created_at": created, "raw_review": review})
    memory = db.query(CandidateMemory).filter_by(candidate_id=candidate.id).one()
    memory.interview_count = len(stages)
    memory.strengths_json = _json(["API implementation", "Improves after specific feedback"])
    memory.weaknesses_json = _json(["Monitoring and deployment experience", "Metric selection under pressure"])
    memory.improvement_areas_json = _json(["Time-box explanations", "Add drift and rollback checks"])
    memory.last_summary = "Demo journey: initial improvement, an evaluation setback, then a stronger recovery."
    db.flush()
    return evidence, resume_evidence


def _roadmap(db, candidate, plan, now):
    # Only revise the explicitly seeded plan, never an unrelated plan the user made.
    if json.loads(plan.input_json or "{}").get("seed_marker") != "pitch-demo-v1":
        return 0
    milestones = db.query(CareerPlanMilestone).filter_by(plan_id=plan.id).order_by(CareerPlanMilestone.position).all()
    notes = [
        "Demo: defined the sentiment classification problem and a reproducible baseline.",
        "Demo: fixed leakage after feedback and recorded the revised evaluation split.",
        "Demo: API implementation in progress; invalid-input tests still need work.",
        "Demo: not started. Write the evidence story after the endpoint is stable.",
        "Demo: not started. Practise defending monitoring and rollback decisions.",
    ]
    for index, milestone in enumerate(milestones):
        milestone.status = "completed" if index < 2 else "in_progress" if index == 2 else "not_started"
        when = now - timedelta(days=max(1, 22 - index * 6))
        milestone.updated_at = when.replace(tzinfo=UTC)
        note = notes[index] if index < len(notes) else "Demo: planned future work, not completed."
        _upsert(db, CareerPlanProgressEvent,
            {"plan_id": plan.id, "milestone_id": milestone.id, "candidate_id": candidate.id, "note": note},
            status=milestone.status, created_at=when.replace(tzinfo=UTC))
    return len(milestones)


def _support_actor(db, candidate, name, suffix):
    email = f"pitch-{candidate.id}-{suffix}@example.test"
    row = db.query(Candidate).filter_by(email=email).first()
    if row is None:
        row = Candidate(name=f"{name} · Demo peer", email=email, role="candidate",
                        password=get_password_hash(secrets.token_urlsafe(32)),
                        bio="Fictional supporting actor for the investor demo, not a real platform user.",
                        skills="Python, React", target_roles_json='["Backend Engineer"]')
        db.add(row)
        db.flush()
    elif "Fictional supporting actor" not in (row.bio or ""):
        raise ValueError("Reserved demo address is already used by an unrelated account")
    return row


def _community(db, candidate, now):
    peers = [_support_actor(db, candidate, "Aarav", "aarav"), _support_actor(db, candidate, "Meera", "meera")]
    communities = db.query(Community).filter(Community.slug.in_(["ai-ml", "dsa", "placements"])).all()
    topics = {
        "ai-ml": ("Demo · My model scored well, until I checked the split",
                  "Pitch example: a random split leaked near-duplicate samples. I rebuilt the split and the score fell. The next step is an honest baseline comparison, not hiding the lower score.", ["ml", "evaluation", "learning"]),
        "dsa": ("Demo · Back to consistent DSA after a missed week",
                "Pitch example: I missed two practice sessions. This week the goal is three focused sessions and explaining the space/time trade-off, not chasing a perfect streak.", ["dsa", "consistency"]),
        "placements": ("Demo · Turn a project into inspectable evidence",
                       "Pitch example: I am replacing a certificate-only description with a pinned repository, a reflection on what failed, and a specific next build. Feedback on the evidence story is welcome.", ["portfolio", "proof-of-work"]),
    }
    for index, community in enumerate(communities):
        for actor in [candidate, *peers]:
            _upsert(db, CommunityMembership, {"community_id": community.id, "candidate_id": actor.id}, member_role="member")
        title, body, tags = topics[community.slug]
        post = _upsert(db, CommunityPost, {"author_id": candidate.id, "community_id": community.id, "title": title},
            body=body, tags_json=_json([*tags, "pitch-demo"]), status="active",
            created_at=now - timedelta(days=index + 1), updated_at=now - timedelta(days=index + 1))
        for peer, comment in zip(peers, [
            "Demo feedback: show both evaluation results and explain why the lower one is more trustworthy.",
            "Demo feedback: include one reproducible command and a failure case; that makes review much easier.",
        ]):
            _upsert(db, CommunityComment, {"post_id": post.id, "author_id": peer.id, "body": comment}, status="active")
            _upsert(db, CommunityReaction, {"post_id": post.id, "candidate_id": peer.id, "reaction_type": "like"})
        _upsert(db, CommunityReaction, {"post_id": post.id, "candidate_id": candidate.id, "reaction_type": "bookmark"})
        # Following-feed contains peers' posts too, not just the demo owner's.
        _upsert(db, CommunityPost,
            {"author_id": peers[0].id, "community_id": community.id, "title": "Demo · One small review request for this week"},
            body="Fictional pitch example: can someone review the invalid-input tests before I submit my task? I will review another build in return.",
            tags_json=_json(["pitch-demo", "feedback"]), status="active", created_at=now - timedelta(hours=5 + index))
        invalidate_candidate_community_cache(candidate.id, community.slug)

    circles = [
        (candidate, "Demo · Applied AI Build Lab", "public", {"skills": ["Python"]},
         "Ship small ML APIs together; share baselines, failure cases, and useful reviews."),
        (candidate, "Demo · Pitch Rehearsal Room", "private", {},
         "A private space to improve project storytelling and rehearse the practical-work pitch."),
        (peers[1], "Demo · Advanced ML Review", "private", {},
         "Invite-only reviews of evaluation design and deployment trade-offs."),
    ]
    for owner, name, visibility, requirements, motto in circles:
        circle = _upsert(db, CommunityCircle, {"owner_id": owner.id, "name": name},
            motto=motto, visibility=visibility, requirements_json=_json(requirements), is_active=True,
            description="Illustrative pitch circle with fictional supporting peers. " + motto)
        _upsert(db, CommunityCircleMembership, {"circle_id": circle.id, "candidate_id": owner.id},
            member_role="owner", join_source="created")
        if owner.id == candidate.id:
            for peer in peers:
                _upsert(db, CommunityCircleMembership, {"circle_id": circle.id, "candidate_id": peer.id},
                    member_role="member", join_source="invited" if visibility == "private" else "joined")
            for actor, body in [
                (candidate, "Demo update: the baseline is done. Next I am implementing request validation; the first invalid-input test currently fails."),
                (peers[0], "Demo feedback: add empty-input and oversized-payload cases before recording the walkthrough."),
                (peers[1], "Demo plan: let us review each other's tests before the weekly deadline."),
            ]:
                _upsert(db, CommunityCircleMessage, {"circle_id": circle.id, "author_id": actor.id, "body": body}, status="active")
        else:
            _upsert(db, CommunityCircleInvitation, {"circle_id": circle.id, "invited_candidate_id": candidate.id},
                invited_by_id=owner.id, status="pending")

    # Illustrative received feedback stays private and never grants real review credits.
    submissions = db.query(CareerMissionSubmission).filter_by(candidate_id=candidate.id, is_public=False).all()
    for submission in submissions:
        if not json.loads(submission.verification_json or "{}").get("is_demo"):
            continue
        for peer, signal, comment in [
            (peers[0], "working", "Demo feedback: the bounded workflow is clear; add an invalid-input example so the limitations are reproducible."),
            (peers[1], "needs_attention", "Demo feedback: the project story improved, but the evaluation split and monitoring plan still need a clearer explanation."),
        ]:
            _upsert(db, CareerMissionPeerReview, {"submission_id": submission.id, "reviewer_id": peer.id},
                signal=signal, comment=comment, is_qualified=False)
    return {"followed_communities": len(communities), "sample_posts": len(communities) * 2,
            "owned_circles": 2, "pending_private_invitation": 1, "fictional_peers": len(peers)}


def _readiness_history(db, candidate, interviews, resumes, now):
    previous = None
    scores = []
    for index, evidence in enumerate(interviews):
        cutoff = evidence["completed_at"] + timedelta(minutes=5)
        past_reviews = sorted([r for r in resumes if r["created_at"] <= cutoff], key=lambda r: r["created_at"], reverse=True)
        payload = build_readiness_payload(interviews=interviews[:index + 1], resume_reviews=past_reviews,
                                         dsa_attempts=[], previous_score=previous,
                                         generated_at=cutoff.replace(tzinfo=UTC))
        fingerprint = hashlib.sha256(f"{MARKER}:{candidate.id}:history:{index}".encode()).hexdigest()
        snapshot = _upsert(db, PlacementReadinessSnapshot, {"candidate_id": candidate.id, "source_fingerprint": fingerprint},
            overall_score=payload["overall_score"], confidence=payload["confidence"], evidence_count=payload["evidence"]["total"],
            evidence_json=_json({**{k:v for k,v in payload.items() if k not in {"dimensions", "recommendation"}}, "is_demo": True}),
            recommendation_json=_json(payload["recommendation"]), algorithm_version=READINESS_ALGORITHM_VERSION,
            evidence_cutoff_at=cutoff, generated_at=cutoff)
        for dimension in payload["dimensions"]:
            _upsert(db, PlacementReadinessDimension, {"snapshot_id": snapshot.id, "dimension_key": dimension["key"]},
                score=dimension["score"], evidence_count=dimension["evidence_count"], explanation=dimension["explanation"])
        previous = payload["overall_score"]
        scores.append(previous)
    return scores


def enrich_pitch_journey(db, *, candidate, plan):
    now = datetime.now(UTC).replace(tzinfo=None)
    interviews, resumes = _practice(db, candidate, now)
    milestones = _roadmap(db, candidate, plan, now)
    community = _community(db, candidate, now)
    scores = _readiness_history(db, candidate, interviews, resumes, now)
    db.commit()
    return {**community, "scored_interviews": len(interviews), "additional_resume_reviews": len(resumes),
            "roadmap_milestones": milestones, "illustrative_readiness_history": scores}
