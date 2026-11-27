"""Thin adapter for LeetCode's publicly accessible GraphQL profile data.

This is deliberately isolated from Career services. LeetCode does not provide
an official public profile API for this product use case, so callers must
expect rate limits or contract changes and continue from persisted snapshots.
"""

from __future__ import annotations

import json
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from backend.services.cache_service import cache_service


LEETCODE_GRAPHQL_URL = "https://leetcode.com/graphql/"
PROFILE_CACHE_SECONDS = 60 * 60
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9_-]{1,64}$")


class LeetCodeProviderError(RuntimeError):
    """A public LeetCode profile could not be retrieved safely."""


@dataclass(frozen=True)
class PublicLeetCodeProfile:
    username: str
    payload: dict[str, Any]


PUBLIC_PROFILE_QUERY = """
query PublicProfile($username: String!) {
  matchedUser(username: $username) {
    username
    profile { realName userAvatar ranking aboutMe websites }
    submitStatsGlobal {
      acSubmissionNum { difficulty count submissions }
      totalSubmissionNum { difficulty count submissions }
    }
    userCalendar { activeYears streak totalActiveDays submissionCalendar }
    tagProblemCounts {
      advanced { tagName problemsSolved }
      intermediate { tagName problemsSolved }
      fundamental { tagName problemsSolved }
    }
    languageProblemCount { languageName problemsSolved }
  }
  recentAcSubmissionList(username: $username, limit: 20) { title titleSlug timestamp }
  recentSubmissionList(username: $username, limit: 20) { title titleSlug timestamp statusDisplay lang }
  userContestRanking(username: $username) {
    attendedContestsCount rating globalRanking totalParticipants topPercentage
    badge { name }
  }
}
"""


def normalize_leetcode_username(value: str) -> str:
    """Accept a public profile URL or username and return a canonical handle."""
    raw = (value or "").strip()
    if not raw:
        raise LeetCodeProviderError("Enter a LeetCode username or public profile link.")
    candidate = raw
    if "://" in raw or raw.lower().startswith("leetcode.com/") or raw.lower().startswith("www.leetcode.com/"):
        parsed = urllib.parse.urlparse(raw if "://" in raw else f"https://{raw}")
        host = parsed.netloc.lower().split(":", 1)[0]
        if host not in {"leetcode.com", "www.leetcode.com"}:
            raise LeetCodeProviderError("Use a public leetcode.com profile link, not a different website.")
        segments = [segment for segment in parsed.path.split("/") if segment]
        if len(segments) >= 2 and segments[0].lower() in {"u", "profile"}:
            candidate = segments[1]
        elif len(segments) == 1:
            candidate = segments[0]
        else:
            raise LeetCodeProviderError("That link does not contain a LeetCode username.")
    candidate = urllib.parse.unquote(candidate).strip().strip("/")
    if not USERNAME_PATTERN.fullmatch(candidate):
        raise LeetCodeProviderError("LeetCode usernames may contain only letters, numbers, hyphens, and underscores.")
    return candidate.lower()


def _cache_key(username: str) -> str:
    return cache_service.key("external", "leetcode", "public-profile", username)


def _post_graphql(username: str) -> dict[str, Any]:
    body = json.dumps({"query": PUBLIC_PROFILE_QUERY, "variables": {"username": username}}).encode("utf-8")
    request = urllib.request.Request(
        LEETCODE_GRAPHQL_URL,
        data=body,
        method="POST",
        headers={
            "Content-Type": "application/json",
            "Accept": "application/json",
            "Origin": "https://leetcode.com",
            "Referer": "https://leetcode.com/",
            "User-Agent": "TheInterviewer/1.0 public-profile-review",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=10) as response:
            raw = response.read().decode("utf-8")
    except (urllib.error.HTTPError, urllib.error.URLError, TimeoutError, OSError) as exc:
        raise LeetCodeProviderError("LeetCode could not be reached right now. Your last saved review is still available.") from exc
    try:
        payload = json.loads(raw)
    except ValueError as exc:
        raise LeetCodeProviderError("LeetCode returned an unreadable profile response.") from exc
    if not isinstance(payload, dict):
        raise LeetCodeProviderError("LeetCode returned an unexpected profile response.")
    if payload.get("errors"):
        raise LeetCodeProviderError("LeetCode could not load that public profile right now.")
    data = payload.get("data")
    if not isinstance(data, dict) or not isinstance(data.get("matchedUser"), dict):
        raise LeetCodeProviderError("No public LeetCode profile was found for that username.")
    return data


def fetch_public_profile(username_or_url: str, *, force: bool = False) -> PublicLeetCodeProfile:
    username = normalize_leetcode_username(username_or_url)
    key = _cache_key(username)
    if not force:
        cached = cache_service.get_json(key)
        if isinstance(cached, dict) and isinstance(cached.get("matchedUser"), dict):
            return PublicLeetCodeProfile(username=username, payload=cached)
    payload = _post_graphql(username)
    cache_service.set_json(key, payload, PROFILE_CACHE_SECONDS)
    matched = payload["matchedUser"]
    canonical = str(matched.get("username") or username).strip().lower()
    return PublicLeetCodeProfile(username=canonical, payload=payload)
