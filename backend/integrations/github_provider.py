"""Small, public-only adapter for GitHub portfolio metadata.

The provider deliberately uses GitHub's official REST API and requests only
public profile, public repository metadata, and GitHub's public event stream.
It never requests repository contents, private repositories, or a user's
GitHub access token.
"""

from __future__ import annotations

import json
import os
import re
import urllib.error
import urllib.parse
import urllib.request
from dataclasses import dataclass
from typing import Any

from backend.services.cache_service import cache_service


GITHUB_API_URL = "https://api.github.com"
# Match the dashboard refresh floor: cache one public profile/repository sample
# for 15 minutes instead of repeatedly consuming GitHub's public REST budget.
PROFILE_CACHE_SECONDS = 15 * 60
MAX_PUBLIC_REPOSITORY_PAGES = 3
MAX_PUBLIC_EVENTS = 100
USERNAME_PATTERN = re.compile(r"^[A-Za-z0-9](?:[A-Za-z0-9-]{0,37})?$")


class GitHubProviderError(RuntimeError):
    """A public GitHub profile could not be retrieved safely."""


@dataclass(frozen=True)
class PublicGitHubProfile:
    username: str
    github_user_id: str
    payload: dict[str, Any]


def normalize_github_username(value: str) -> str:
    """Accept a GitHub username or public profile URL and return its handle."""
    raw = (value or "").strip()
    if not raw:
        raise GitHubProviderError("Enter a GitHub username or public profile link.")

    candidate = raw
    if "://" in raw or raw.lower().startswith("github.com/") or raw.lower().startswith("www.github.com/"):
        parsed = urllib.parse.urlparse(raw if "://" in raw else f"https://{raw}")
        host = parsed.netloc.lower().split(":", 1)[0]
        if host not in {"github.com", "www.github.com"}:
            raise GitHubProviderError("Use a public github.com profile link, not a different website.")
        segments = [segment for segment in parsed.path.split("/") if segment]
        if len(segments) != 1:
            raise GitHubProviderError("Use a GitHub profile link such as github.com/USERNAME.")
        candidate = segments[0]

    candidate = urllib.parse.unquote(candidate).strip().strip("/").lstrip("@")
    if not USERNAME_PATTERN.fullmatch(candidate) or candidate.endswith("-"):
        raise GitHubProviderError("GitHub usernames may contain letters, numbers, and hyphens (up to 39 characters).")
    return candidate.lower()


def _cache_key(username: str) -> str:
    return cache_service.key("external", "github", "public-profile", username)


def _headers() -> dict[str, str]:
    headers = {
        "Accept": "application/vnd.github+json",
        "X-GitHub-Api-Version": "2022-11-28",
        "User-Agent": "TheInterviewer/1.0 public-portfolio-review",
    }
    # Authentication is optional: the dashboard works with public data alone.
    # When deployment config supplies an application token, GitHub grants the
    # backend a larger public-data rate limit. It is never returned to clients.
    token = (os.getenv("GITHUB_API_TOKEN") or os.getenv("GITHUB_TOKEN") or "").strip()
    if token:
        headers["Authorization"] = f"Bearer {token}"
    return headers


def _get_json(path: str) -> Any:
    request = urllib.request.Request(
        f"{GITHUB_API_URL}{path}",
        headers=_headers(),
        method="GET",
    )
    try:
        with urllib.request.urlopen(request, timeout=12) as response:
            raw = response.read().decode("utf-8")
    except urllib.error.HTTPError as exc:
        if exc.code == 404:
            raise GitHubProviderError("No public GitHub profile was found for that username.") from exc
        if exc.code in {403, 429}:
            remaining = exc.headers.get("X-RateLimit-Remaining") if exc.headers else None
            if remaining == "0":
                raise GitHubProviderError("GitHub's public API rate limit was reached. Please try again later.") from exc
            raise GitHubProviderError("GitHub temporarily rejected this public-profile request. Please try again shortly.") from exc
        raise GitHubProviderError("GitHub could not load that public profile right now.") from exc
    except (urllib.error.URLError, TimeoutError, OSError) as exc:
        raise GitHubProviderError("GitHub could not be reached right now. Your last saved review is still available.") from exc

    try:
        return json.loads(raw)
    except ValueError as exc:
        raise GitHubProviderError("GitHub returned an unreadable public-profile response.") from exc


def _public_event_summary(rows: list[dict[str, Any]]) -> dict[str, Any]:
    """Store a deliberately small, public-only event sample.

    GitHub's Events API is a recent, bounded feed rather than a full activity
    history. Do not persist its raw payload: push events can contain commit
    metadata that this dashboard does not need.
    """
    labels = {
        "PushEvent": ("push", "Project update"),
        "PullRequestEvent": ("pull_request", "Pull request"),
        "PullRequestReviewEvent": ("review", "Pull request review"),
        "IssuesEvent": ("issue", "Issue activity"),
        "ReleaseEvent": ("release", "Release"),
        "CreateEvent": ("create", "Repository activity"),
    }
    type_labels = {key: label for key, label in labels.values()}
    counts: dict[str, int] = {}
    days: set[str] = set()
    repositories: set[str] = set()
    recent: list[dict[str, Any]] = []
    created_values: list[str] = []
    for row in rows[:MAX_PUBLIC_EVENTS]:
        event_type = str(row.get("type") or "")
        key, label = labels.get(event_type, ("other", "Other public activity"))
        created_at = str(row.get("created_at") or "").strip()
        repository = row.get("repo") if isinstance(row.get("repo"), dict) else {}
        repository_name = str(repository.get("name") or "").strip()
        if created_at:
            created_values.append(created_at)
            days.add(created_at[:10])
        if repository_name:
            repositories.add(repository_name)
        counts[key] = counts.get(key, 0) + 1
        if len(recent) < 6:
            payload = row.get("payload") if isinstance(row.get("payload"), dict) else {}
            action = str(payload.get("action") or "").strip()[:48]
            recent.append({
                "kind": key,
                "label": label,
                "repository": repository_name,
                "created_at": created_at,
                "action": action,
            })
    return {
        "events_observed": len(rows[:MAX_PUBLIC_EVENTS]),
        "active_days_observed": len(days),
        "repositories_touched": len(repositories),
        "window_start": min(created_values) if created_values else None,
        "window_end": max(created_values) if created_values else None,
        "by_type": [
            {"key": key, "label": type_labels.get(key, "Other public activity"), "count": count}
            for key, count in sorted(counts.items(), key=lambda item: (-item[1], item[0]))
        ],
        "recent_events": recent,
    }


def _fetch_remote(username: str) -> PublicGitHubProfile:
    encoded_username = urllib.parse.quote(username, safe="")
    profile = _get_json(f"/users/{encoded_username}")
    if not isinstance(profile, dict) or not profile.get("login") or profile.get("id") is None:
        raise GitHubProviderError("GitHub returned an unexpected public-profile response.")

    public_repo_count = max(0, int(profile.get("public_repos") or 0))
    repositories: list[dict[str, Any]] = []
    pages_needed = min(MAX_PUBLIC_REPOSITORY_PAGES, max(1, (public_repo_count + 99) // 100)) if public_repo_count else 0
    for page in range(1, pages_needed + 1):
        query = urllib.parse.urlencode({
            "type": "owner",
            "sort": "updated",
            "direction": "desc",
            "per_page": 100,
            "page": page,
        })
        rows = _get_json(f"/users/{encoded_username}/repos?{query}")
        if not isinstance(rows, list):
            raise GitHubProviderError("GitHub returned an unexpected repository list.")
        repositories.extend(row for row in rows if isinstance(row, dict) and row.get("private") is not True)
        if len(rows) < 100:
            break

    # This endpoint is explicitly public and bounded. It is enrichment only:
    # a rate-limit failure must not prevent a portfolio review from loading.
    try:
        event_rows = _get_json(
            f"/users/{encoded_username}/events/public?{urllib.parse.urlencode({'per_page': MAX_PUBLIC_EVENTS, 'page': 1})}"
        )
        public_events = _public_event_summary([row for row in event_rows if isinstance(row, dict)]) if isinstance(event_rows, list) else _public_event_summary([])
    except GitHubProviderError:
        public_events = _public_event_summary([])

    payload = {
        "profile": profile,
        "repositories": repositories,
        "public_event_summary": public_events,
        "repository_sample": {
            "public_repo_count": public_repo_count,
            "repositories_analyzed": len(repositories),
            "is_truncated": public_repo_count > len(repositories),
            "max_pages": MAX_PUBLIC_REPOSITORY_PAGES,
        },
    }
    return PublicGitHubProfile(
        username=str(profile["login"]).lower(),
        github_user_id=str(profile["id"]),
        payload=payload,
    )


def fetch_public_profile(username_or_url: str, *, force: bool = False) -> PublicGitHubProfile:
    username = normalize_github_username(username_or_url)
    key = _cache_key(username)
    if not force:
        cached = cache_service.get_json(key)
        if isinstance(cached, dict):
            profile = cached.get("profile")
            if isinstance(profile, dict) and profile.get("login") and profile.get("id") is not None:
                return PublicGitHubProfile(
                    username=str(profile["login"]).lower(),
                    github_user_id=str(profile["id"]),
                    payload=cached,
                )

    result = _fetch_remote(username)
    cache_service.set_json(key, result.payload, PROFILE_CACHE_SECONDS)
    return result
