"""Deterministic Career analytics for a candidate-owned public GitHub profile.

This module intentionally evaluates only observable portfolio metadata. It does
not inspect source code, infer private activity, or use an LLM to create a
score or recommendations.
"""

from __future__ import annotations

import hashlib
import json
import logging
import math
import re
import secrets
from collections import Counter
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.career.github_models import CandidateGitHubProfile, GitHubProfileSnapshot, GitHubRecommendation
from backend.integrations.github_provider import GitHubProviderError, PublicGitHubProfile, fetch_public_profile, normalize_github_username
from backend.platform.time import utc_now
from backend.services.cache_service import cache_service


logger = logging.getLogger("interviewer.github_review")

REVIEW_CACHE_SECONDS = 60
# A manual refresh performs one profile request, at most three repository
# pages, and one bounded public-event sample. Keep it low-call enough for
# GitHub's public unauthenticated budget.
MINIMUM_SOURCE_REFRESH_SECONDS = 15 * 60
VERIFICATION_WINDOW = timedelta(hours=24)
VERIFICATION_CODE_PATTERN = re.compile(r"\bGITHUB-VERIFY-[A-F0-9]{8}\b", re.IGNORECASE)


def _loads(value: str | None, fallback: Any) -> Any:
    try:
        return json.loads(value) if value else fallback
    except (TypeError, ValueError):
        return fallback


def _as_int(value: Any, default: int = 0) -> int:
    try:
        return max(0, int(value))
    except (TypeError, ValueError):
        return default


def _safe_iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _dashboard_cache_key(candidate_id: int) -> str:
    return cache_service.key("candidate", candidate_id, "github-review")


def invalidate_github_review_cache(candidate_id: int) -> None:
    cache_service.delete(_dashboard_cache_key(candidate_id))


def _parse_api_timestamp(value: Any) -> datetime | None:
    if not isinstance(value, str) or not value.strip():
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    if parsed.tzinfo is None:
        return parsed.replace(tzinfo=timezone.utc)
    return parsed.astimezone(timezone.utc)


def _repo_payload(row: dict[str, Any]) -> dict[str, Any] | None:
    """Keep an explicit public-metadata allowlist before anything is persisted."""
    if row.get("private") is True or str(row.get("visibility") or "").lower() == "private":
        return None
    name = str(row.get("name") or "").strip()
    html_url = str(row.get("html_url") or "").strip()
    if not name or not html_url:
        return None
    topics = row.get("topics") if isinstance(row.get("topics"), list) else []
    license_data = row.get("license") if isinstance(row.get("license"), dict) else {}
    return {
        "name": name,
        "full_name": str(row.get("full_name") or name),
        "url": html_url,
        "description": str(row.get("description") or "").strip(),
        "homepage": str(row.get("homepage") or "").strip(),
        "created_at": str(row.get("created_at") or ""),
        "updated_at": str(row.get("updated_at") or ""),
        "pushed_at": str(row.get("pushed_at") or ""),
        "stars": _as_int(row.get("stargazers_count")),
        "forks": _as_int(row.get("forks_count")),
        "primary_language": str(row.get("language") or "").strip() or None,
        "topics": [str(topic).strip() for topic in topics if isinstance(topic, str) and topic.strip()][:12],
        "license": str(license_data.get("spdx_id") or license_data.get("name") or "").strip() or None,
        "is_fork": bool(row.get("fork")),
        "is_archived": bool(row.get("archived")),
        "is_disabled": bool(row.get("disabled")),
        "is_template": bool(row.get("is_template")),
        "is_empty": _as_int(row.get("size")) == 0,
    }


def _bounded_log_score(value: int, target: int) -> float:
    if value <= 0 or target <= 0:
        return 0.0
    return min(100.0, (math.log1p(value) / math.log1p(target)) * 100)


def _project_signal_keys(row: dict[str, Any]) -> list[str]:
    signals = []
    if row["description"]:
        signals.append("description")
    if row["topics"]:
        signals.append("topics")
    if row["homepage"]:
        signals.append("demo")
    if row["license"]:
        signals.append("license")
    return signals


def _public_activity(value: Any) -> dict[str, Any] | None:
    """Apply a second allowlist to the already-public event sample."""
    if not isinstance(value, dict) or not _as_int(value.get("events_observed")):
        return None
    types = []
    for row in value.get("by_type", []):
        if not isinstance(row, dict) or not _as_int(row.get("count")):
            continue
        types.append({
            "key": str(row.get("key") or "other")[:40],
            "label": str(row.get("label") or "Other public activity")[:80],
            "count": _as_int(row.get("count")),
        })
    recent = []
    for row in value.get("recent_events", []):
        if not isinstance(row, dict):
            continue
        recent.append({
            "kind": str(row.get("kind") or "other")[:40],
            "label": str(row.get("label") or "Other public activity")[:80],
            "repository": str(row.get("repository") or "").strip()[:180],
            "created_at": str(row.get("created_at") or "")[:40],
            "action": str(row.get("action") or "").strip()[:48],
        })
    return {
        "events_observed": _as_int(value.get("events_observed")),
        "active_days_observed": _as_int(value.get("active_days_observed")),
        "repositories_touched": _as_int(value.get("repositories_touched")),
        "window_start": str(value.get("window_start") or "")[:40] or None,
        "window_end": str(value.get("window_end") or "")[:40] or None,
        "by_type": types[:6],
        "recent_events": recent[:6],
    }


def _analytics(source_payload: dict[str, Any]) -> dict[str, Any]:
    raw_profile = source_payload.get("profile") if isinstance(source_payload.get("profile"), dict) else {}
    raw_repositories = source_payload.get("repositories")
    if not isinstance(raw_repositories, list):
        raw_repositories = []
    repositories = [
        clean
        for row in raw_repositories
        if isinstance(row, dict)
        for clean in [_repo_payload(row)]
        if clean is not None
    ]
    sample = source_payload.get("repository_sample") if isinstance(source_payload.get("repository_sample"), dict) else {}
    public_repo_count = _as_int(sample.get("public_repo_count"), _as_int(raw_profile.get("public_repos")))
    repositories_analyzed = _as_int(sample.get("repositories_analyzed"), len(repositories))
    is_truncated = bool(sample.get("is_truncated"))

    original = [row for row in repositories if not row["is_fork"]]
    maintained = [row for row in original if not row["is_archived"] and not row["is_disabled"] and not row["is_empty"]]
    now = datetime.now(timezone.utc)
    active_90 = [row for row in maintained if (pushed := _parse_api_timestamp(row["pushed_at"])) and pushed >= now - timedelta(days=90)]
    active_365 = [row for row in maintained if (pushed := _parse_api_timestamp(row["pushed_at"])) and pushed >= now - timedelta(days=365)]

    # These are portfolio currency signals, not proof that a profile owner
    # authored every push. Forks, archived, and empty repos are excluded.
    activity_score = min(100.0, (min(len(active_90), 3) / 3 * 70) + (min(len(active_365), 8) / 8 * 30))
    documentation_pool = maintained or original
    project_count_score = min(100.0, (min(len(maintained), 5) / 5) * 100)
    if documentation_pool:
        total = len(documentation_pool)
        description_rate = sum(1 for row in documentation_pool if row["description"]) / total
        topic_rate = sum(1 for row in documentation_pool if row["topics"]) / total
        license_rate = sum(1 for row in documentation_pool if row["license"]) / total
        homepage_rate = sum(1 for row in documentation_pool if row["homepage"]) / total
    else:
        description_rate = topic_rate = license_rate = homepage_rate = 0.0

    # This is a portfolio-health measure, not a coding-skill or hiring score.
    # It rewards original, maintained project evidence before social metrics.
    foundation_score = (project_count_score * 0.40) + (description_rate * 40) + (topic_rate * 20)
    delivery_score = (homepage_rate * 70) + (license_rate * 30)

    total_stars = sum(row["stars"] for row in original)
    total_forks = sum(row["forks"] for row in original)
    impact_score = (_bounded_log_score(total_stars, 100) * 0.70) + (_bounded_log_score(total_forks, 30) * 0.30)
    account_created = _parse_api_timestamp(raw_profile.get("created_at"))
    account_age_years = ((now - account_created).days / 365.25) if account_created else 0.0
    raw_bio = str(raw_profile.get("bio") or "").strip()
    # A temporary ownership code must not boost portfolio maturity. If it is
    # present, wait for a normal refresh after the candidate removes it.
    has_bio = bool(raw_bio) and VERIFICATION_CODE_PATTERN.search(raw_bio) is None
    profile_complete = int(has_bio) + sum(
        bool(str(raw_profile.get(field) or "").strip())
        for field in ("blog", "company", "location")
    )

    project_signals = [
        {
            "key": "descriptions",
            "label": "Clear descriptions",
            "completed": sum(1 for row in documentation_pool if row["description"]),
            "total": len(documentation_pool),
            "detail": "Explain what each maintained project does and for whom.",
        },
        {
            "key": "topics",
            "label": "Relevant topics",
            "completed": sum(1 for row in documentation_pool if row["topics"]),
            "total": len(documentation_pool),
            "detail": "Topics make relevant work easier to find and understand.",
        },
        {
            "key": "demos",
            "label": "Live links",
            "completed": sum(1 for row in documentation_pool if row["homepage"]),
            "total": len(documentation_pool),
            "detail": "A live demo, documentation site, or project homepage proves delivery.",
        },
        {
            "key": "licenses",
            "label": "Licenses",
            "completed": sum(1 for row in documentation_pool if row["license"]),
            "total": len(documentation_pool),
            "detail": "A license clarifies how public work can be reused.",
        },
    ]
    for row in maintained:
        row["portfolio_signals"] = _project_signal_keys(row)
    showcase_ready = [
        row for row in maintained
        if row["description"] and row["topics"] and (row["homepage"] or row["license"])
    ]
    focus_projects = []
    for row in sorted(maintained, key=lambda item: (len(_project_signal_keys(item)), item["pushed_at"])):
        missing = [
            label for key, label in (("description", "description"), ("topics", "topics"), ("demo", "live link"), ("license", "license"))
            if key not in _project_signal_keys(row)
        ]
        if missing:
            focus_projects.append({"name": row["name"], "missing": missing[:3], "url": row["url"]})
        if len(focus_projects) == 3:
            break

    components = [
        {
            "key": "project_foundation",
            "label": "Project foundation",
            "score": round(foundation_score, 1),
            "weight": 45,
            "evidence": f"{len(maintained)} maintained original public project{'s' if len(maintained) != 1 else ''}; descriptions and topics count more than raw repository volume.",
        },
        {
            "key": "maintenance_signal",
            "label": "Maintenance signal",
            "score": round(activity_score, 1),
            "weight": 30,
            "evidence": f"{len(active_90)} maintained public project{'s' if len(active_90) != 1 else ''} pushed in the last 90 days; {len(active_365)} in the last year.",
        },
        {
            "key": "delivery_evidence",
            "label": "Delivery evidence",
            "score": round(delivery_score, 1),
            "weight": 15,
            "evidence": f"{sum(1 for row in documentation_pool if row['homepage'])} visible project link{'s' if sum(1 for row in documentation_pool if row['homepage']) != 1 else ''} and {sum(1 for row in documentation_pool if row['license'])} license{'s' if sum(1 for row in documentation_pool if row['license']) != 1 else ''} across the analyzed portfolio.",
        },
        {
            "key": "public_impact",
            "label": "Public project impact",
            "score": round(impact_score, 1),
            "weight": 10,
            "evidence": f"{total_stars} public star{'s' if total_stars != 1 else ''} and {total_forks} fork{'s' if total_forks != 1 else ''} across original public repositories, using capped logarithmic scoring.",
        },
    ]
    profile_score = round(sum(float(row["score"]) * float(row["weight"]) / 100 for row in components), 1)
    if len(maintained) >= 5 and not is_truncated:
        confidence = "high"
    elif maintained:
        confidence = "medium"
    else:
        confidence = "low"

    language_source = maintained or original
    language_counts = Counter(str(row["primary_language"]) for row in language_source if row["primary_language"])
    language_total = sum(language_counts.values())
    languages = [
        {"name": name, "repositories": count, "percent": round((count / language_total) * 100, 1) if language_total else 0}
        for name, count in language_counts.most_common(8)
    ]
    top_repositories = sorted(
        maintained or original,
        key=lambda row: (
            bool((pushed := _parse_api_timestamp(row["pushed_at"])) and pushed >= now - timedelta(days=90)),
            len(_project_signal_keys(row)),
            bool(pushed and pushed >= now - timedelta(days=365)),
            row["stars"],
            row["forks"],
            row["pushed_at"],
        ),
        reverse=True,
    )[:6]
    for row in top_repositories:
        row["portfolio_signals"] = _project_signal_keys(row)
    public_activity = _public_activity(source_payload.get("public_event_summary"))
    if not maintained:
        stage = "No maintained originals"
        summary = "No original, non-archived public project with visible repository content was found in this sample."
    elif len(showcase_ready) >= 2 and active_90:
        stage = "Showcase-ready"
        summary = f"{len(showcase_ready)} maintained projects have clear public context, and at least one has a recent visible update."
    elif active_365:
        stage = "Building"
        summary = f"{len(maintained)} maintained original projects are visible; strengthen the project context that a reviewer can evaluate quickly."
    else:
        stage = "Needs a current signal"
        summary = "Public projects are visible, but none show a repository update in the last year."
    profile = {
        "username": str(raw_profile.get("login") or "").lower(),
        "github_user_id": str(raw_profile.get("id") or ""),
        "name": str(raw_profile.get("name") or "").strip(),
        "avatar_url": str(raw_profile.get("avatar_url") or ""),
        # A public bio can temporarily contain the ownership code. Persist
        # only whether it exists, never its text or that code.
        "has_bio": has_bio,
        "company": str(raw_profile.get("company") or "").strip(),
        "location": str(raw_profile.get("location") or "").strip(),
        "website_url": str(raw_profile.get("blog") or "").strip(),
        "profile_url": str(raw_profile.get("html_url") or ""),
        "created_at": str(raw_profile.get("created_at") or ""),
    }
    stats = {
        "public_repositories": public_repo_count,
        "repositories_analyzed": repositories_analyzed,
        "repository_sample_truncated": is_truncated,
        "original_repositories": len(original),
        "forked_repositories": len(repositories) - len(original),
        "maintained_repositories": len(maintained),
        "active_repositories_90_days": len(active_90),
        "active_repositories_365_days": len(active_365),
        "total_stars": total_stars,
        "total_forks": total_forks,
        "account_age_years": round(max(0, account_age_years), 1),
        "profile_context_fields": profile_complete,
        "showcase_ready_projects": len(showcase_ready),
    }
    return {
        "profile": profile,
        "stats": stats,
        "components": components,
        "profile_score": profile_score,
        "score_confidence": confidence,
        "portfolio_stage": stage,
        "portfolio_summary": summary,
        "project_signals": project_signals,
        "focus_projects": focus_projects,
        "public_activity": public_activity,
        "languages": languages,
        "top_repositories": top_repositories,
    }


def _recommendations(components: list[dict[str, Any]]) -> list[dict[str, Any]]:
    guidance = {
        "project_foundation": (
            "Make the work legible at a glance",
            "Original maintained projects, clear descriptions, and relevant topics are the strongest portfolio foundation signals.",
            "Choose one original project and add a concise description, relevant topics, and a one-line explanation of its outcome.",
        ),
        "maintenance_signal": (
            "Show a recent project update",
            "This score uses recently pushed, maintained public repositories—not an estimate of coding skill.",
            "Make one meaningful update to a public project and document what changed.",
        ),
        "delivery_evidence": (
            "Show how a project can be used",
            "A live link or project homepage and a license turn a repository into clearer public delivery evidence.",
            "Add a safe, public demo, documentation site, or project homepage to one project, then add a license if it is appropriate for the work.",
        ),
        "public_impact": (
            "Create a shareable project outcome",
            "Public impact is measured only from capped stars and forks, so it cannot dominate the portfolio score.",
            "Publish a useful, well-documented project and share it with the people who would genuinely benefit from it.",
        ),
    }
    rows = []
    for position, component in enumerate(sorted(components, key=lambda item: float(item.get("score") or 0))[:3], start=1):
        title, reason, action = guidance[component["key"]]
        rows.append({
            "position": position,
            "component_key": component["key"],
            "title": title,
            "reason": reason,
            "action": action,
        })
    return rows


def _fingerprint(payload: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def _assert_identity(profile: CandidateGitHubProfile, public_profile: PublicGitHubProfile) -> None:
    if not secrets.compare_digest(str(profile.github_user_id), str(public_profile.github_user_id)):
        raise ValueError("GitHub returned a different account for this username. Reconnect the correct public profile instead.")


def _write_snapshot(db: Session, profile: CandidateGitHubProfile, source_payload: dict[str, Any]) -> GitHubProfileSnapshot:
    analytics = _analytics(source_payload)
    # Fingerprint only the already-sanitized, scored public evidence. This
    # avoids creating fake history from a temporary bio verification code.
    fingerprint = _fingerprint(analytics)
    existing = db.query(GitHubProfileSnapshot).filter(
        GitHubProfileSnapshot.profile_id == profile.id,
        GitHubProfileSnapshot.source_fingerprint == fingerprint,
    ).order_by(GitHubProfileSnapshot.id.desc()).first()
    if existing:
        profile.last_synced_at = utc_now()
        profile.last_source_error = None
        db.flush()
        return existing

    stats = analytics["stats"]
    row = GitHubProfileSnapshot(
        profile_id=profile.id,
        candidate_id=profile.candidate_id,
        source_fingerprint=fingerprint,
        profile_score=analytics["profile_score"],
        score_confidence=analytics["score_confidence"],
        public_repo_count=stats["public_repositories"],
        original_repo_count=stats["original_repositories"],
        active_repo_count=stats["active_repositories_90_days"],
        total_stars=stats["total_stars"],
        total_forks=stats["total_forks"],
        profile_json=json.dumps(analytics["profile"], ensure_ascii=False),
        analytics_json=json.dumps({key: value for key, value in analytics.items() if key != "profile"}, ensure_ascii=False),
    )
    db.add(row)
    db.flush()
    for recommendation in _recommendations(analytics["components"]):
        db.add(GitHubRecommendation(snapshot_id=row.id, **recommendation))
    profile.last_synced_at = utc_now()
    profile.last_source_error = None
    db.flush()
    return row


def _connection_payload(profile: CandidateGitHubProfile) -> dict[str, Any]:
    return {
        "username": profile.username,
        "verified": bool(profile.is_verified),
        "verification_required": not profile.is_verified,
        "verification_expires_at": _safe_iso(profile.verification_expires_at),
        "last_synced_at": _safe_iso(profile.last_synced_at),
        "last_source_error": profile.last_source_error,
    }


def _snapshot_payload(db: Session, snapshot: GitHubProfileSnapshot | None) -> dict[str, Any] | None:
    if snapshot is None:
        return None
    analytics = _loads(snapshot.analytics_json, {})
    recommendations = db.query(GitHubRecommendation).filter(
        GitHubRecommendation.snapshot_id == snapshot.id
    ).order_by(GitHubRecommendation.position.asc()).all()
    return {
        "snapshot_id": snapshot.id,
        "generated_at": snapshot.generated_at.isoformat(),
        "profile_score": snapshot.profile_score,
        "score_confidence": snapshot.score_confidence,
        "profile": _loads(snapshot.profile_json, {}),
        "stats": analytics.get("stats", {}),
        "components": analytics.get("components", []),
        "portfolio_stage": analytics.get("portfolio_stage", "Building"),
        "portfolio_summary": analytics.get("portfolio_summary", "Public portfolio evidence is being prepared."),
        "project_signals": analytics.get("project_signals", []),
        "focus_projects": analytics.get("focus_projects", []),
        "public_activity": analytics.get("public_activity"),
        "languages": analytics.get("languages", []),
        "top_repositories": analytics.get("top_repositories", []),
        "recommendations": [
            {
                "position": row.position,
                "component_key": row.component_key,
                "title": row.title,
                "reason": row.reason,
                "action": row.action,
            }
            for row in recommendations
        ],
    }


def _latest_snapshot(db: Session, profile_id: int) -> GitHubProfileSnapshot | None:
    return db.query(GitHubProfileSnapshot).filter(
        GitHubProfileSnapshot.profile_id == profile_id
    ).order_by(GitHubProfileSnapshot.generated_at.desc(), GitHubProfileSnapshot.id.desc()).first()


def _uncached_dashboard(db: Session, candidate_id: int) -> dict[str, Any]:
    profile = db.query(CandidateGitHubProfile).filter(
        CandidateGitHubProfile.candidate_id == candidate_id
    ).first()
    if not profile:
        return {
            "connected": False,
            "connection": None,
            "review": None,
            "source_note": "Connect a public GitHub profile to review public profile and repository metadata plus a bounded public activity sample. Private repositories, private activity, source code, and GitHub credentials are never requested.",
        }
    return {
        "connected": True,
        "connection": _connection_payload(profile),
        "review": _snapshot_payload(db, _latest_snapshot(db, profile.id)),
        "source_note": "This Portfolio Health reading uses public GitHub repository metadata plus GitHub's bounded public event feed. It is not an engineering-skill or hiring score; private data, source code, followers, issue counts, and raw event payloads are excluded.",
    }


def get_dashboard(db: Session, candidate_id: int, *, use_cache: bool = True) -> dict[str, Any]:
    key = _dashboard_cache_key(candidate_id)
    if use_cache:
        cached = cache_service.get_json(key)
        if isinstance(cached, dict):
            return cached
    payload = _uncached_dashboard(db, candidate_id)
    cache_service.set_json(key, payload, REVIEW_CACHE_SECONDS)
    return payload


def _invalidate_candidate_views(candidate_id: int) -> None:
    invalidate_github_review_cache(candidate_id)
    # Import locally to keep Readiness free of a reverse dependency.
    from backend.readiness.routes import invalidate_readiness_cache

    invalidate_readiness_cache(candidate_id)
    cache_service.delete(cache_service.key("candidate", candidate_id, "career-activity", 12))


def _verified_claim_by_other_candidate(db: Session, github_user_id: str, candidate_id: int) -> CandidateGitHubProfile | None:
    return db.query(CandidateGitHubProfile).filter(
        CandidateGitHubProfile.github_user_id == str(github_user_id),
        CandidateGitHubProfile.is_verified.is_(True),
        CandidateGitHubProfile.candidate_id != candidate_id,
    ).first()


def _new_verification_code() -> str:
    return f"GITHUB-VERIFY-{secrets.token_hex(4).upper()}"


def connect_profile(db: Session, candidate_id: int, username_or_url: str) -> dict[str, Any]:
    requested_username = normalize_github_username(username_or_url)
    profile = db.query(CandidateGitHubProfile).filter(
        CandidateGitHubProfile.candidate_id == candidate_id
    ).first()
    if profile and profile.username == requested_username and profile.last_synced_at and utc_now() - profile.last_synced_at < timedelta(seconds=MINIMUM_SOURCE_REFRESH_SECONDS):
        verification_code: str | None = None
        if not profile.is_verified:
            verification_code = _new_verification_code()
            profile.verification_code_hash = hashlib.sha256(verification_code.encode("utf-8")).hexdigest()
            profile.verification_expires_at = utc_now() + VERIFICATION_WINDOW
            db.commit()
        _invalidate_candidate_views(candidate_id)
        latest = _latest_snapshot(db, profile.id)
        return {
            "review": get_dashboard(db, candidate_id, use_cache=False),
            "username": profile.username,
            "verification_code": verification_code,
            "snapshot_id": latest.id if latest else 0,
        }

    public_profile = fetch_public_profile(requested_username)
    claimed = _verified_claim_by_other_candidate(db, public_profile.github_user_id, candidate_id)
    if claimed:
        raise ValueError("That public GitHub profile has already been verified by another student account.")

    if profile and profile.github_user_id != public_profile.github_user_id:
        db.delete(profile)
        db.flush()
        profile = None

    verification_code: str | None = None
    if profile is None:
        verification_code = _new_verification_code()
        profile = CandidateGitHubProfile(
            candidate_id=candidate_id,
            github_user_id=public_profile.github_user_id,
            username=public_profile.username,
            is_verified=False,
            verification_code_hash=hashlib.sha256(verification_code.encode("utf-8")).hexdigest(),
            verification_expires_at=utc_now() + VERIFICATION_WINDOW,
        )
        db.add(profile)
        db.flush()
    else:
        profile.username = public_profile.username
        if not profile.is_verified:
            verification_code = _new_verification_code()
            profile.verification_code_hash = hashlib.sha256(verification_code.encode("utf-8")).hexdigest()
            profile.verification_expires_at = utc_now() + VERIFICATION_WINDOW

    snapshot = _write_snapshot(db, profile, public_profile.payload)
    db.commit()
    _invalidate_candidate_views(candidate_id)
    return {
        "review": get_dashboard(db, candidate_id, use_cache=False),
        "username": profile.username,
        "verification_code": verification_code,
        "snapshot_id": snapshot.id,
    }


def verify_profile(db: Session, candidate_id: int, verification_code: str) -> dict[str, Any]:
    profile = db.query(CandidateGitHubProfile).filter(
        CandidateGitHubProfile.candidate_id == candidate_id
    ).first()
    if not profile:
        raise ValueError("Connect a GitHub profile before verifying it.")
    if profile.is_verified:
        return {"review": get_dashboard(db, candidate_id, use_cache=False), "already_verified": True}
    if not profile.verification_code_hash or not profile.verification_expires_at or profile.verification_expires_at < utc_now():
        raise ValueError("That verification code has expired. Connect the profile again to get a new one.")
    supplied_code = (verification_code or "").strip().upper()
    supplied_hash = hashlib.sha256(supplied_code.encode("utf-8")).hexdigest()
    if not secrets.compare_digest(supplied_hash, profile.verification_code_hash):
        raise ValueError("That verification code does not match the connected profile.")

    public_profile = fetch_public_profile(profile.username, force=True)
    _assert_identity(profile, public_profile)
    claimed = _verified_claim_by_other_candidate(db, public_profile.github_user_id, candidate_id)
    if claimed:
        raise ValueError("That public GitHub profile has already been verified by another student account.")
    raw_profile = public_profile.payload.get("profile") if isinstance(public_profile.payload.get("profile"), dict) else {}
    bio = str(raw_profile.get("bio") or "").upper()
    if supplied_code not in bio:
        raise ValueError("Add the verification code to your public GitHub bio, save it, then try again.")

    profile.username = public_profile.username
    profile.is_verified = True
    profile.verification_code_hash = None
    profile.verification_expires_at = None
    _write_snapshot(db, profile, public_profile.payload)
    db.commit()
    _invalidate_candidate_views(candidate_id)
    return {"review": get_dashboard(db, candidate_id, use_cache=False), "verified": True}


def refresh_profile(db: Session, candidate_id: int) -> dict[str, Any]:
    profile = db.query(CandidateGitHubProfile).filter(
        CandidateGitHubProfile.candidate_id == candidate_id
    ).first()
    if not profile:
        raise ValueError("Connect a GitHub profile before refreshing it.")
    if profile.last_synced_at and utc_now() - profile.last_synced_at < timedelta(seconds=MINIMUM_SOURCE_REFRESH_SECONDS):
        return {"review": get_dashboard(db, candidate_id, use_cache=False), "refresh_deferred": True}
    try:
        public_profile = fetch_public_profile(profile.username)
        _assert_identity(profile, public_profile)
        profile.username = public_profile.username
        _write_snapshot(db, profile, public_profile.payload)
        db.commit()
    except (GitHubProviderError, ValueError) as exc:
        profile.last_source_error = str(exc)[:500]
        db.commit()
        logger.info("[GitHubReview] Refresh failed for candidate %s: %s", candidate_id, exc)
        return {"review": get_dashboard(db, candidate_id, use_cache=False), "refresh_error": str(exc)}
    _invalidate_candidate_views(candidate_id)
    return {"review": get_dashboard(db, candidate_id, use_cache=False), "refresh_deferred": False}


def disconnect_profile(db: Session, candidate_id: int) -> None:
    profile = db.query(CandidateGitHubProfile).filter(
        CandidateGitHubProfile.candidate_id == candidate_id
    ).first()
    if profile:
        db.delete(profile)
        db.commit()
    _invalidate_candidate_views(candidate_id)


def get_verified_readiness_evidence(db: Session, candidate_id: int) -> dict[str, Any]:
    """Return the small, verified public-portfolio slice Readiness may use."""
    profile = db.query(CandidateGitHubProfile).filter(
        CandidateGitHubProfile.candidate_id == candidate_id
    ).first()
    if not profile:
        return {"connected": False, "verified": False}
    snapshot = _latest_snapshot(db, profile.id)
    if not profile.is_verified or not snapshot:
        return {
            "connected": True,
            "verified": False,
            "username": profile.username,
            "last_synced_at": _safe_iso(profile.last_synced_at),
        }
    return {
        "connected": True,
        "verified": True,
        "username": profile.username,
        "snapshot_id": snapshot.id,
        "profile_score": snapshot.profile_score,
        "owned_public_repos": snapshot.original_repo_count,
        "active_repos": snapshot.active_repo_count,
        "last_synced_at": _safe_iso(profile.last_synced_at),
    }
