"""Enrich only the existing pitch account's illustrative reports.

Run manually: venv/Scripts/python.exe -m backend.scripts.seed_demo_reports
No passwords, model calls, schema changes, or other users' data are involved.
"""
from __future__ import annotations

import json

from backend.database import SessionLocal
from backend.models import Candidate, InterviewSession, ResumeReview

DEMO_EMAIL = "jackivbuilds@gmail.com"
MARKER = "pitch-demo-reports-v1"
PRACTICE = {
    "Pitch demo: Applied AI systems interview": (
        "Explain a train / validation / test split.",
        "I trained on the dataset and used the same records to check the accuracy.",
        "The baseline confuses training accuracy with performance on unseen data.",
        "Split before fitting transformations. Fit on training data, tune on validation data, and evaluate once on a held-out test set.",
    ),
    "Pitch demo: system design reflection": (
        "Where would you add caching to a student community feed?",
        "Cache public circle summaries briefly, but keep each user's membership and private-circle access separate.",
        "A useful privacy boundary is described, but no traffic estimate or invalidation rule is given.",
        "Estimate read volume, cache shared public summaries, key private results by user, and invalidate membership-dependent entries on join or leave.",
    ),
    "Pitch demo: ML evaluation setback": (
        "Is 96% accuracy enough for a dataset with 95% negative examples?",
        "The accuracy is high, so I would deploy the model.",
        "A majority-class baseline already achieves 95%; accuracy alone hides missed positive cases.",
        "Compare against a dummy baseline, inspect precision and recall on held-out data, and select a threshold based on the cost of false negatives.",
    ),
    "Pitch demo: Backend recovery": (
        "How should an inference endpoint handle bad inputs and a slow model?",
        "Validate the payload, reject unsupported shapes, set a timeout, and log a request ID without recording private input.",
        "Failure handling improves, but the answer needs an explicit retry and idempotency policy.",
        "Use typed validation, bounded timeouts, structured errors and request IDs. Retry only safe transient failures, with an idempotency key for side effects.",
    ),
    "Pitch demo: Applied AI progress review": (
        "How would you know a deployed model needs to be rolled back?",
        "I would monitor errors and rerun the offline evaluation regularly.",
        "The recovery is visible, but monitoring lacks a concrete alert threshold and rollback trigger.",
        "Track latency, error rate and data drift. Define thresholds from a baseline, verify delayed quality labels, and keep a tested previous version for rollback.",
    ),
    "Pitch demo: DSA practice": (
        "Explain the time and space trade-off in Two Sum.",
        "I store previous values in a hash map and look up the complement before inserting the current value.",
        "The approach is linear on average, but duplicate values and the no-solution case should be explained explicitly.",
        "Look up the complement before inserting to avoid reusing an index. Expected time is O(n), space is O(n); test duplicates, negatives and no valid pair.",
    ),
}


def enrich_demo_reports(db) -> dict[str, int]:
    candidate = db.query(Candidate).filter(Candidate.email == DEMO_EMAIL).one_or_none()
    if candidate is None:
        raise RuntimeError("The pitch account must exist before adding demo reports.")
    sessions = db.query(InterviewSession).filter(
        InterviewSession.candidate_id == candidate.id,
        InterviewSession.session_title.in_(PRACTICE),
    ).all()
    # Do not repurpose a real account that happens to have this email address.
    if not any(json.loads(row.final_report_json or "{}").get("is_demo") is True for row in sessions):
        raise RuntimeError("Refusing to modify an account without existing labelled demo reports.")
    changed = 0
    for row in sessions:
        report = json.loads(row.final_report_json or "{}")
        if report and report.get("is_demo") is not True:
            continue
        question, answer, gap, improved = PRACTICE[row.session_title]
        if not report:
            report = {
                "technical_score": 7.0, "behavioral_score": 6.5, "confidence_score": 7.0,
                "verdict": "Needs Practice",
                "summary": "Illustrative pitch demo: a working hash-map solution, with edge-case explanations still to improve.",
                "strengths": ["Explains the hash-map approach", "Identifies time and space trade-offs"],
                "weaknesses": [gap],
            }
        report.update({
            "report_status": "ready", "is_demo": True,
            "report_seed_marker": MARKER,
            "metric_evidence": {
                "technical": {"reason": "Illustrative feedback, not a live assessment. " + gap, "evidence": ["Sample answer: " + answer]},
                "behavioral": {"reason": "Sample coaching on explaining decisions and reflecting on gaps.", "evidence": ["Demo session only; no real interview was conducted."]},
                "confidence": {"reason": "Sample reasoning-clarity feedback, not a psychological assessment.", "evidence": ["Improvement to practise: " + improved]},
            },
            "answer_review": [{
                "evidence_ref": "Illustrative answer A1", "assessment": "needs_improvement" if float(report.get("technical_score", 0)) < 6 else "mixed",
                "question": question, "candidate_answer_excerpt": answer,
                "what_was_good": ["Starts with a direct answer and a concrete implementation choice."],
                "mistake_or_gap": gap,
                "why_it_matters": "A recruiter needs to see the reasoning, limitations, and a practical way to improve.",
                "improved_answer": improved,
            }],
            "roundwise_analysis": [{"round_name": "Illustrative technical discussion", "summary": report["summary"], "weaknesses": [gap]}],
            "per_topic_breakdown": [{"topic": "Coding trade-offs" if row.interview_type == "dsa" else "Applied ML and API reliability", "summary": gap, "improvement_plan": [improved]}],
            "top_improvements": [{"priority": "high", "area": "Next practical step", "action": improved,
                                  "evidence_ref": "Illustrative answer A1", "success_criteria": "Demonstrate the change with one reproducible example and one failure-case test."}],
        })
        if not str(report.get("summary", "")).startswith("Illustrative pitch demo"):
            report["summary"] = "Illustrative pitch demo. " + str(report.get("summary", ""))
        row.final_report_json = json.dumps(report)
        changed += 1

    resume_count = 0
    reviews = db.query(ResumeReview).filter(ResumeReview.candidate_id == candidate.id).all()
    for row in reviews:
        review = json.loads(row.raw_review_json or "{}")
        legacy_seed = row.target_role == "Pitch demo — Applied AI / ML Engineer"
        if review.get("is_demo") is not True and not legacy_seed:
            continue
        revised = row.ats_score >= 70
        review.update({
            "is_demo": True,
            "report_seed_marker": MARKER, "score_confidence": "illustrative demo only",
            "ats_dimensions": {"parseability": 90 if revised else 68, "role_alignment": 76 if revised else 55,
                               "impact_evidence": 72 if revised else 40, "presentation": 82 if revised else 65},
            "job_fit": "Sample fresher profile with Python and API projects; real production experience remains a gap.",
            "overall_resume_quality": "Clearer evidence links and project descriptions." if revised else "Readable but too dependent on tool names and unmeasured claims.",
            "matched_keywords": ["Python", "FastAPI", "React", "PostgreSQL"],
            "interview_resume_risks": ["Do not present prototype usage as production-scale experience."],
            "what_to_add": ["A reproducible model evaluation and a link to the exact project commit."],
            "what_to_remove": ["Unsupported claims of production scale or guaranteed hiring outcomes."],
            "what_to_shorten": ["Long tool lists that do not explain personal contribution."],
            "ats_notes": "Illustrative sample feedback; not an employer ATS prediction or a real model-generated review.",
            "parseability_checks": [{"check": "Text-readable layout", "status": "sample_pass", "evidence": "Demo fixture: standard headings and plain-text project descriptions."}],
            "requirements_match": [{"requirement": "Production model monitoring", "status": "gap", "importance": "preferred", "resume_evidence": "Sample profile has no production monitoring evidence yet."}],
            "rewrite_examples": [{"before": "Used Python and FastAPI for an ML project.", "after": "Built a small inference API; link the pinned commit, held-out evaluation and failure-case tests before claiming results."}],
        })
        review.setdefault("score_label", "Illustrative resume quality")
        review.setdefault("summary", "Illustrative pitch demo: project evidence is visible; production experience and reproducible impact still need work.")
        review.setdefault("strengths", ["Python and API project focus", "Public project links"])
        row.raw_review_json = json.dumps(review)
        resume_count += 1
    db.flush()
    return {"interview_reports": changed, "resume_reports": resume_count}


def main() -> None:
    with SessionLocal() as db:
        result = enrich_demo_reports(db)
        db.commit()
        print(json.dumps({"demo_email": DEMO_EMAIL, **result}))


if __name__ == "__main__":
    main()
