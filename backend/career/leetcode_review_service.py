"""Deterministic Career analytics for a candidate-owned public LeetCode profile.

The service intentionally produces evidence-led descriptions only. It does not
infer private submissions, employer readiness, or topic skill from data that a
public profile does not expose.
"""

from __future__ import annotations

import hashlib
import json
import logging
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

from sqlalchemy.orm import Session

from backend.career.leetcode_models import (
    CandidateLeetCodeProfile,
    LeetCodePatternSnapshot,
    LeetCodeProfileSnapshot,
    LeetCodeRecommendation,
)
from backend.integrations.leetcode_provider import LeetCodeProviderError, fetch_public_profile, normalize_leetcode_username
from backend.platform.time import utc_now
from backend.services.cache_service import cache_service

logger = logging.getLogger("interviewer.leetcode_review")

REVIEW_CACHE_SECONDS = 60
MINIMUM_SOURCE_REFRESH_SECONDS = 5 * 60
VERIFICATION_WINDOW = timedelta(hours=24)

PATTERN_DEFINITIONS = (
    ("arrays_hashing", "Arrays & hashing", ("array", "hash table", "counting")),
    ("two_pointers", "Two pointers", ("two pointers",)),
    ("sliding_window", "Sliding window", ("sliding window",)),
    ("binary_search", "Binary search", ("binary search",)),
    ("linked_lists", "Linked lists", ("linked list",)),
    ("stack_queue", "Stack & queue", ("stack", "queue", "monotonic stack")),
    ("trees", "Trees", ("tree", "binary tree", "binary search tree", "trie")),
    ("graphs", "Graphs", ("graph", "union find", "topological sort", "shortest path")),
    ("backtracking", "Backtracking", ("backtracking",)),
    ("dynamic_programming", "Dynamic programming", ("dynamic programming", "memoization")),
)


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


def _as_float(value: Any, default: float | None = None) -> float | None:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _safe_iso(value: datetime | None) -> str | None:
    return value.isoformat() if value else None


def _dashboard_cache_key(candidate_id: int) -> str:
    return cache_service.key("candidate", candidate_id, "leetcode-review")


def invalidate_leetcode_review_cache(candidate_id: int) -> None:
    cache_service.delete(_dashboard_cache_key(candidate_id))


def _stat_rows(payload: dict[str, Any], key: str) -> list[dict[str, Any]]:
    matched = payload.get("matchedUser") if isinstance(payload.get("matchedUser"), dict) else {}
    stats = matched.get("submitStatsGlobal") if isinstance(matched.get("submitStatsGlobal"), dict) else {}
    rows = stats.get(key)
    return [row for row in rows if isinstance(row, dict)] if isinstance(rows, list) else []


def _difficulty_map(payload: dict[str, Any]) -> tuple[dict[str, int], dict[str, int], dict[str, int]]:
    solved: dict[str, int] = {"Easy": 0, "Medium": 0, "Hard": 0}
    accepted_submissions: dict[str, int] = {"Easy": 0, "Medium": 0, "Hard": 0}
    total_submissions: dict[str, int] = {"Easy": 0, "Medium": 0, "Hard": 0}
    for row in _stat_rows(payload, "acSubmissionNum"):
        difficulty = str(row.get("difficulty") or "").title()
        if difficulty in solved:
            solved[difficulty] = _as_int(row.get("count"))
            accepted_submissions[difficulty] = _as_int(row.get("submissions"))
    for row in _stat_rows(payload, "totalSubmissionNum"):
        difficulty = str(row.get("difficulty") or "").title()
        if difficulty in total_submissions:
            total_submissions[difficulty] = _as_int(row.get("submissions"))
    return solved, accepted_submissions, total_submissions


def _calendar_days(payload: dict[str, Any]) -> list[dict[str, Any]]:
    matched = payload.get("matchedUser") if isinstance(payload.get("matchedUser"), dict) else {}
    calendar = matched.get("userCalendar") if isinstance(matched.get("userCalendar"), dict) else {}
    raw = calendar.get("submissionCalendar")
    if isinstance(raw, str):
        raw = _loads(raw, {})
    if not isinstance(raw, dict):
        return []
    days: list[dict[str, Any]] = []
    for timestamp, count in raw.items():
        try:
            date = datetime.fromtimestamp(int(timestamp), tz=timezone.utc).date().isoformat()
        except (TypeError, ValueError, OSError, OverflowError):
            continue
        parsed_count = _as_int(count)
        if parsed_count > 0:
            days.append({"date": date, "count": parsed_count})
    return sorted(days, key=lambda item: item["date"])


def _streaks(calendar_days: list[dict[str, Any]]) -> tuple[int, int]:
    if not calendar_days:
        return 0, 0
    dates = sorted({datetime.fromisoformat(row["date"]).date() for row in calendar_days})
    longest = current_run = 1
    for previous, current in zip(dates, dates[1:]):
        if (current - previous).days == 1:
            current_run += 1
        else:
            current_run = 1
        longest = max(longest, current_run)
    today = datetime.now(timezone.utc).date()
    if dates[-1] != today:
        return 0, longest
    current = 1
    for previous, item in zip(reversed(dates[:-1]), reversed(dates[1:])):
        if (item - previous).days != 1:
            break
        current += 1
    return current, longest


def _tag_counts(payload: dict[str, Any]) -> dict[str, int]:
    matched = payload.get("matchedUser") if isinstance(payload.get("matchedUser"), dict) else {}
    raw = matched.get("tagProblemCounts") if isinstance(matched.get("tagProblemCounts"), dict) else {}
    counts: dict[str, int] = {}
    for tier in ("fundamental", "intermediate", "advanced"):
        entries = raw.get(tier)
        if not isinstance(entries, list):
            continue
        for row in entries:
            if not isinstance(row, dict):
                continue
            tag = str(row.get("tagName") or "").strip().lower()
            if tag:
                counts[tag] = _as_int(row.get("problemsSolved"))
    return counts


def _languages(payload: dict[str, Any]) -> list[dict[str, Any]]:
    matched = payload.get("matchedUser") if isinstance(payload.get("matchedUser"), dict) else {}
    rows = matched.get("languageProblemCount") if isinstance(matched.get("languageProblemCount"), list) else []
    languages = [
        {"name": str(row.get("languageName") or "Unknown"), "solved": _as_int(row.get("problemsSolved"))}
        for row in rows
        if isinstance(row, dict) and _as_int(row.get("problemsSolved")) > 0
    ]
    return sorted(languages, key=lambda item: (-item["solved"], item["name"].lower()))


def _recent_submissions(payload: dict[str, Any]) -> list[dict[str, Any]]:
    rows = payload.get("recentSubmissionList") if isinstance(payload.get("recentSubmissionList"), list) else []
    result = []
    for row in rows[:20]:
        if not isinstance(row, dict):
            continue
        timestamp = _as_int(row.get("timestamp"))
        result.append({
            "title": str(row.get("title") or "Untitled problem"),
            "slug": str(row.get("titleSlug") or ""),
            "status": str(row.get("statusDisplay") or "Unknown"),
            "language": str(row.get("lang") or "Unknown"),
            "submitted_at": datetime.fromtimestamp(timestamp, tz=timezone.utc).isoformat() if timestamp else None,
        })
    return result


def _patterns(tag_counts: dict[str, int]) -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []
    for key, label, aliases in PATTERN_DEFINITIONS:
        matches = {tag: count for tag, count in tag_counts.items() if any(alias in tag for alias in aliases)}
        count = sum(matches.values())
        if count >= 10:
            status, score = "demonstrated", min(100, 68 + min(32, count))
            explanation = f"{count} solved public-profile problems across {', '.join(sorted(matches)[:2])}."
        elif count > 0:
            status, score = "developing", min(65, 18 + count * 8)
            explanation = f"{count} solved public-profile problems across {', '.join(sorted(matches)[:2])}; more varied practice would strengthen this pattern."
        else:
            status, score = "unexplored", 0
            explanation = "No solved public-profile problems were returned for this pattern yet."
        rows.append({
            "key": key,
            "label": label,
            "status": status,
            "score": score,
            "evidence_count": count,
            "recent_failure_count": 0,
            "explanation": explanation,
        })
    return rows


def _analytics(payload: dict[str, Any]) -> dict[str, Any]:
    matched = payload.get("matchedUser") if isinstance(payload.get("matchedUser"), dict) else {}
    profile = matched.get("profile") if isinstance(matched.get("profile"), dict) else {}
    solved, accepted_submissions, total_submissions = _difficulty_map(payload)
    total_solved = sum(solved.values())
    total_accepted = sum(accepted_submissions.values())
    total_attempted = sum(total_submissions.values())
    acceptance_rate = round((total_accepted / total_attempted) * 100, 1) if total_attempted else None
    calendar_days = _calendar_days(payload)
    current_streak, longest_streak = _streaks(calendar_days)
    now = datetime.now(timezone.utc).date()
    active_last_28 = sum(1 for row in calendar_days if datetime.fromisoformat(row["date"]).date() >= now - timedelta(days=27))
    difficulty_balance = min(100.0, ((solved["Medium"] / max(total_solved, 1)) * 140) + ((solved["Hard"] / max(total_solved, 1)) * 250))
    coverage = min(100.0, (total_solved / 250) * 100)
    consistency = min(100.0, (active_last_28 / 12) * 55 + (min(current_streak, 14) / 14) * 45)
    recent = _recent_submissions(payload)
    recent_outcomes = [row for row in recent if row["status"]]
    recent_success = (
        round((sum(1 for row in recent_outcomes if row["status"].lower() == "accepted") / len(recent_outcomes)) * 100, 1)
        if recent_outcomes else 50.0
    )
    score = round((coverage * 0.35) + (difficulty_balance * 0.25) + (consistency * 0.25) + (recent_success * 0.15), 1)
    confidence = "high" if total_solved >= 75 and len(calendar_days) >= 12 else "medium" if total_solved >= 12 else "low"
    tag_counts = _tag_counts(payload)
    languages = _languages(payload)
    contest = payload.get("userContestRanking") if isinstance(payload.get("userContestRanking"), dict) else {}
    difficulty_rows = [
        {"difficulty": difficulty, "solved": solved[difficulty], "accepted_submissions": accepted_submissions[difficulty], "total_submissions": total_submissions[difficulty]}
        for difficulty in ("Easy", "Medium", "Hard")
    ]
    return {
        "profile": {
            "username": str(matched.get("username") or ""),
            "real_name": str(profile.get("realName") or ""),
            "avatar_url": str(profile.get("userAvatar") or ""),
            "rank": _as_int(profile.get("ranking")) or None,
            "websites": [str(item) for item in profile.get("websites", []) if isinstance(item, str)][:5],
            "primary_language": languages[0]["name"] if languages else None,
            "contest": {
                "attended": _as_int(contest.get("attendedContestsCount")),
                "rating": _as_float(contest.get("rating")),
                "global_ranking": _as_int(contest.get("globalRanking")) or None,
                "top_percentage": _as_float(contest.get("topPercentage")),
                "badge": str((contest.get("badge") or {}).get("name") or "") if isinstance(contest.get("badge"), dict) else "",
            },
        },
        "stats": {
            "total_solved": total_solved,
            "acceptance_rate": acceptance_rate,
            "current_streak": current_streak,
            "longest_streak": longest_streak,
            "active_days": len(calendar_days),
            "active_last_28_days": active_last_28,
            "recent_success_rate": recent_success if recent_outcomes else None,
        },
        "difficulty": difficulty_rows,
        "components": [
            {"key": "coverage", "label": "Problem coverage", "score": round(coverage, 1), "weight": 35},
            {"key": "difficulty", "label": "Difficulty balance", "score": round(difficulty_balance, 1), "weight": 25},
            {"key": "consistency", "label": "Recent consistency", "score": round(consistency, 1), "weight": 25},
            {"key": "recent_outcomes", "label": "Recent outcomes", "score": recent_success if recent_outcomes else None, "weight": 15},
        ],
        "profile_score": score,
        "score_confidence": confidence,
        "calendar": calendar_days,
        "languages": languages,
        "recent_submissions": recent,
        "patterns": _patterns(tag_counts),
        "milestones": [
            {"target": value, "reached": total_solved >= value}
            for value in (50, 100, 250, 500, 1000)
        ],
    }


def _recommendations(patterns: list[dict[str, Any]]) -> list[dict[str, Any]]:
    ordered = sorted(patterns, key=lambda row: (0 if row["status"] == "unexplored" else 1 if row["status"] == "developing" else 2, row["evidence_count"], row["label"]))
    rows = []
    for position, pattern in enumerate(ordered[:3], start=1):
        difficulty = "Easy" if pattern["status"] == "unexplored" else "Medium"
        rows.append({
            "position": position,
            "kind": "pattern",
            "title": f"Practise {pattern['label']}",
            "question_id": None,
            "difficulty": difficulty,
            "reason": pattern["explanation"],
            "action": f"Choose one {difficulty.lower()} {pattern['label'].lower()} problem, explain the approach, then review edge cases.",
        })
    return rows


def _fingerprint(payload: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(payload, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode("utf-8")).hexdigest()


def _write_snapshot(db: Session, profile: CandidateLeetCodeProfile, source_payload: dict[str, Any]) -> LeetCodeProfileSnapshot:
    fingerprint = _fingerprint(source_payload)
    existing = db.query(LeetCodeProfileSnapshot).filter(
        LeetCodeProfileSnapshot.profile_id == profile.id,
        LeetCodeProfileSnapshot.source_fingerprint == fingerprint,
    ).order_by(LeetCodeProfileSnapshot.id.desc()).first()
    if existing:
        profile.last_synced_at = utc_now()
        profile.last_source_error = None
        db.flush()
        return existing

    analytics = _analytics(source_payload)
    stats = analytics["stats"]
    difficulty = {row["difficulty"]: row["solved"] for row in analytics["difficulty"]}
    row = LeetCodeProfileSnapshot(
        profile_id=profile.id,
        candidate_id=profile.candidate_id,
        source_fingerprint=fingerprint,
        profile_score=analytics["profile_score"],
        score_confidence=analytics["score_confidence"],
        total_solved=stats["total_solved"],
        easy_solved=difficulty["Easy"],
        medium_solved=difficulty["Medium"],
        hard_solved=difficulty["Hard"],
        acceptance_rate=stats["acceptance_rate"],
        current_streak=stats["current_streak"],
        longest_streak=stats["longest_streak"],
        active_days=stats["active_days"],
        profile_json=json.dumps(analytics["profile"], ensure_ascii=False),
        analytics_json=json.dumps({key: value for key, value in analytics.items() if key not in {"profile", "patterns"}}, ensure_ascii=False),
    )
    db.add(row)
    db.flush()
    for pattern in analytics["patterns"]:
        db.add(LeetCodePatternSnapshot(
            snapshot_id=row.id,
            pattern_key=pattern["key"],
            label=pattern["label"],
            status=pattern["status"],
            score=pattern["score"],
            evidence_count=pattern["evidence_count"],
            recent_failure_count=pattern["recent_failure_count"],
            explanation=pattern["explanation"],
        ))
    for recommendation in _recommendations(analytics["patterns"]):
        db.add(LeetCodeRecommendation(snapshot_id=row.id, **recommendation))
    profile.last_synced_at = utc_now()
    profile.last_source_error = None
    db.flush()
    return row


def _connection_payload(profile: CandidateLeetCodeProfile) -> dict[str, Any]:
    return {
        "username": profile.username,
        "verified": bool(profile.is_verified),
        "verification_required": not profile.is_verified,
        "verification_expires_at": _safe_iso(profile.verification_expires_at),
        "last_synced_at": _safe_iso(profile.last_synced_at),
        "last_source_error": profile.last_source_error,
    }


def _snapshot_payload(db: Session, snapshot: LeetCodeProfileSnapshot | None) -> dict[str, Any] | None:
    if snapshot is None:
        return None
    profile = _loads(snapshot.profile_json, {})
    analytics = _loads(snapshot.analytics_json, {})
    patterns = db.query(LeetCodePatternSnapshot).filter(
        LeetCodePatternSnapshot.snapshot_id == snapshot.id
    ).order_by(LeetCodePatternSnapshot.status.asc(), LeetCodePatternSnapshot.label.asc()).all()
    recommendations = db.query(LeetCodeRecommendation).filter(
        LeetCodeRecommendation.snapshot_id == snapshot.id
    ).order_by(LeetCodeRecommendation.position.asc()).all()
    return {
        "snapshot_id": snapshot.id,
        "generated_at": snapshot.generated_at.isoformat(),
        "profile_score": snapshot.profile_score,
        "score_confidence": snapshot.score_confidence,
        "profile": profile,
        "stats": analytics.get("stats", {}),
        "difficulty": analytics.get("difficulty", []),
        "components": analytics.get("components", []),
        "calendar": analytics.get("calendar", []),
        "languages": analytics.get("languages", []),
        "recent_submissions": analytics.get("recent_submissions", []),
        "milestones": analytics.get("milestones", []),
        "patterns": [
            {
                "key": row.pattern_key,
                "label": row.label,
                "status": row.status,
                "score": row.score,
                "evidence_count": row.evidence_count,
                "recent_failure_count": row.recent_failure_count,
                "explanation": row.explanation,
            }
            for row in patterns
        ],
        "recommendations": [
            {
                "position": row.position,
                "kind": row.kind,
                "title": row.title,
                "question_id": row.question_id,
                "difficulty": row.difficulty,
                "reason": row.reason,
                "action": row.action,
            }
            for row in recommendations
        ],
        "sheets": [
            {"key": "neetcode-150", "title": "NeetCode 150", "status": "not_configured", "solved": 0, "total": 0},
            {"key": "striver-a2z", "title": "Striver A2Z", "status": "not_configured", "solved": 0, "total": 0},
        ],
    }


def _latest_snapshot(db: Session, profile_id: int) -> LeetCodeProfileSnapshot | None:
    return db.query(LeetCodeProfileSnapshot).filter(
        LeetCodeProfileSnapshot.profile_id == profile_id
    ).order_by(LeetCodeProfileSnapshot.generated_at.desc(), LeetCodeProfileSnapshot.id.desc()).first()


def _uncached_dashboard(db: Session, candidate_id: int) -> dict[str, Any]:
    profile = db.query(CandidateLeetCodeProfile).filter(
        CandidateLeetCodeProfile.candidate_id == candidate_id
    ).first()
    if not profile:
        return {
            "connected": False,
            "connection": None,
            "review": None,
            "source_note": "Connect a public LeetCode profile to review only its visible profile activity. No password, cookie, or private submission data is requested.",
        }
    return {
        "connected": True,
        "connection": _connection_payload(profile),
        "review": _snapshot_payload(db, _latest_snapshot(db, profile.id)),
        "source_note": "This review uses public leetcode.com profile data. It may not include private activity or a complete submission history.",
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
    invalidate_leetcode_review_cache(candidate_id)
    # Import locally to keep the read-only readiness service free of an import cycle.
    from backend.readiness.routes import invalidate_readiness_cache

    invalidate_readiness_cache(candidate_id)
    cache_service.delete(cache_service.key("candidate", candidate_id, "career-activity", 12))


def connect_profile(db: Session, candidate_id: int, username_or_url: str) -> dict[str, Any]:
    requested_username = normalize_leetcode_username(username_or_url)
    profile = db.query(CandidateLeetCodeProfile).filter(
        CandidateLeetCodeProfile.candidate_id == candidate_id
    ).first()
    # Avoid burning the public endpoint when a candidate double-clicks Connect
    # or revisits the page shortly after a successful lookup.
    if profile and profile.username == requested_username and profile.last_synced_at and utc_now() - profile.last_synced_at < timedelta(seconds=MINIMUM_SOURCE_REFRESH_SECONDS):
        verification_code: str | None = None
        if not profile.is_verified:
            verification_code = f"VERIFY-{secrets.token_hex(4).upper()}"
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

    public_profile = fetch_public_profile(requested_username, force=True)
    username = public_profile.username
    conflicting = db.query(CandidateLeetCodeProfile).filter(
        CandidateLeetCodeProfile.username == username,
        CandidateLeetCodeProfile.candidate_id != candidate_id,
    ).first()
    if conflicting:
        raise ValueError("That public LeetCode profile is already connected to another student account.")

    if profile and profile.username != username:
        db.delete(profile)
        db.flush()
        profile = None
    verification_code: str | None = None
    if profile is None:
        verification_code = f"VERIFY-{secrets.token_hex(4).upper()}"
        profile = CandidateLeetCodeProfile(
            candidate_id=candidate_id,
            username=username,
            is_verified=False,
            verification_code_hash=hashlib.sha256(verification_code.encode("utf-8")).hexdigest(),
            verification_expires_at=utc_now() + VERIFICATION_WINDOW,
        )
        db.add(profile)
        db.flush()
    elif not profile.is_verified:
        # Reconnecting an unverified profile intentionally rotates the code.
        # The previous raw code is never retained, only its digest.
        verification_code = f"VERIFY-{secrets.token_hex(4).upper()}"
        profile.verification_code_hash = hashlib.sha256(verification_code.encode("utf-8")).hexdigest()
        profile.verification_expires_at = utc_now() + VERIFICATION_WINDOW
    snapshot = _write_snapshot(db, profile, public_profile.payload)
    db.commit()
    _invalidate_candidate_views(candidate_id)
    dashboard = get_dashboard(db, candidate_id, use_cache=False)
    return {
        "review": dashboard,
        "username": username,
        "verification_code": verification_code,
        "snapshot_id": snapshot.id,
    }


def verify_profile(db: Session, candidate_id: int, verification_code: str) -> dict[str, Any]:
    profile = db.query(CandidateLeetCodeProfile).filter(
        CandidateLeetCodeProfile.candidate_id == candidate_id
    ).first()
    if not profile:
        raise ValueError("Connect a LeetCode profile before verifying it.")
    if profile.is_verified:
        return {"review": get_dashboard(db, candidate_id, use_cache=False), "already_verified": True}
    if not profile.verification_code_hash or not profile.verification_expires_at or profile.verification_expires_at < utc_now():
        raise ValueError("That verification code has expired. Connect the profile again to get a new one.")
    supplied_hash = hashlib.sha256((verification_code or "").strip().upper().encode("utf-8")).hexdigest()
    if not secrets.compare_digest(supplied_hash, profile.verification_code_hash):
        raise ValueError("That verification code does not match the connected profile.")
    public_profile = fetch_public_profile(profile.username, force=True)
    matched = public_profile.payload.get("matchedUser") if isinstance(public_profile.payload.get("matchedUser"), dict) else {}
    public = matched.get("profile") if isinstance(matched.get("profile"), dict) else {}
    bio = str(public.get("aboutMe") or "").upper()
    if (verification_code or "").strip().upper() not in bio:
        raise ValueError("Add the verification code to your public LeetCode profile bio, save it, then try again.")
    profile.is_verified = True
    profile.verification_code_hash = None
    profile.verification_expires_at = None
    _write_snapshot(db, profile, public_profile.payload)
    db.commit()
    _invalidate_candidate_views(candidate_id)
    return {"review": get_dashboard(db, candidate_id, use_cache=False), "verified": True}


def refresh_profile(db: Session, candidate_id: int) -> dict[str, Any]:
    profile = db.query(CandidateLeetCodeProfile).filter(
        CandidateLeetCodeProfile.candidate_id == candidate_id
    ).first()
    if not profile:
        raise ValueError("Connect a LeetCode profile before refreshing it.")
    if profile.last_synced_at and utc_now() - profile.last_synced_at < timedelta(seconds=MINIMUM_SOURCE_REFRESH_SECONDS):
        return {"review": get_dashboard(db, candidate_id, use_cache=False), "refresh_deferred": True}
    try:
        public_profile = fetch_public_profile(profile.username, force=True)
        _write_snapshot(db, profile, public_profile.payload)
        db.commit()
    except LeetCodeProviderError as exc:
        profile.last_source_error = str(exc)[:500]
        db.commit()
        logger.info("[LeetCodeReview] Refresh failed for candidate %s: %s", candidate_id, exc)
        return {"review": get_dashboard(db, candidate_id, use_cache=False), "refresh_error": str(exc)}
    _invalidate_candidate_views(candidate_id)
    return {"review": get_dashboard(db, candidate_id, use_cache=False), "refresh_deferred": False}


def disconnect_profile(db: Session, candidate_id: int) -> None:
    profile = db.query(CandidateLeetCodeProfile).filter(
        CandidateLeetCodeProfile.candidate_id == candidate_id
    ).first()
    if profile:
        db.delete(profile)
        db.commit()
    _invalidate_candidate_views(candidate_id)


def get_verified_readiness_evidence(db: Session, candidate_id: int) -> dict[str, Any]:
    """Return the small, verified slice Readiness is allowed to consume."""
    profile = db.query(CandidateLeetCodeProfile).filter(
        CandidateLeetCodeProfile.candidate_id == candidate_id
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
    analytics = _loads(snapshot.analytics_json, {})
    components = analytics.get("components") if isinstance(analytics.get("components"), list) else []
    consistency = next((row.get("score") for row in components if isinstance(row, dict) and row.get("key") == "consistency"), None)
    return {
        "connected": True,
        "verified": True,
        "username": profile.username,
        "snapshot_id": snapshot.id,
        "profile_score": snapshot.profile_score,
        "consistency_score": _as_float(consistency),
        "total_solved": snapshot.total_solved,
        "last_synced_at": _safe_iso(profile.last_synced_at),
    }
