"""Validated request shapes for the Career Mission prototype."""

from __future__ import annotations

import ipaddress
import re
from typing import Literal
from urllib.parse import urlparse, urlunparse

from pydantic import BaseModel, Field, field_validator


ReviewSignal = Literal["working", "impressive", "helpful", "needs_attention"]


def _clean_text(value: object) -> str:
    return str(value or "").strip()


def _safe_https_url(value: object, *, label: str) -> str:
    cleaned = _clean_text(value)
    if not cleaned:
        return ""
    parsed = urlparse(cleaned)
    hostname = (parsed.hostname or "").lower().rstrip(".")
    if parsed.scheme != "https" or not hostname or parsed.username or parsed.password:
        raise ValueError(f"{label} must be a public https URL")
    try:
        address = ipaddress.ip_address(hostname)
    except ValueError:
        address = None
    if hostname == "localhost" or hostname.endswith(".local") or (address is not None and not address.is_global):
        raise ValueError(f"{label} must not point to a local or private network address")
    return urlunparse(("https", parsed.netloc, parsed.path.rstrip("/"), "", parsed.query, ""))


def _github_repository_url(value: object) -> str:
    cleaned = _safe_https_url(value, label="Repository URL")
    parsed = urlparse(cleaned)
    hostname = (parsed.hostname or "").lower()
    parts = [part for part in parsed.path.split("/") if part]
    valid_part = re.compile(r"^[A-Za-z0-9_.-]{1,100}$")
    if hostname not in {"github.com", "www.github.com"} or len(parts) != 2 or not all(valid_part.fullmatch(part.removesuffix(".git")) for part in parts):
        raise ValueError("Repository URL must be a public GitHub repository URL such as https://github.com/owner/repository")
    if parsed.query or parsed.fragment:
        raise ValueError("Repository URL cannot include query parameters or fragments")
    return f"https://github.com/{parts[0]}/{parts[1].removesuffix('.git')}"


def _demo_url(value: object) -> str:
    cleaned = _safe_https_url(value, label="Demo video URL")
    if not cleaned:
        return ""
    hostname = (urlparse(cleaned).hostname or "").lower()
    allowed = {"youtube.com", "www.youtube.com", "youtu.be", "loom.com", "www.loom.com", "vimeo.com", "www.vimeo.com"}
    if hostname not in allowed:
        raise ValueError("Demo video URL must use YouTube, Loom, or Vimeo for this prototype")
    return cleaned


def _manifest_path(value: object) -> str:
    cleaned = _clean_text(value).replace("\\", "/")
    if not cleaned or cleaned.startswith("/") or "//" in cleaned:
        raise ValueError("Declared file paths must be relative project paths")
    parts = cleaned.split("/")
    if any(part in {"", ".", ".."} for part in parts):
        raise ValueError("Declared file paths cannot escape the project root")
    if len(cleaned) > 300:
        raise ValueError("Declared file path is too long")
    return cleaned


class MissionClaimRequest(BaseModel):
    mission_key: str = Field(min_length=3, max_length=100)

    @field_validator("mission_key", mode="before")
    @classmethod
    def clean_key(cls, value: object) -> str:
        return _clean_text(value)


class MissionSubmissionRequest(BaseModel):
    repository_url: str = Field(min_length=12, max_length=700)
    commit_sha: str = Field(min_length=7, max_length=64)
    deployment_url: str = Field(default="", max_length=700)
    demo_url: str = Field(default="", max_length=700)
    reflection: str = Field(min_length=24, max_length=1800)
    declared_files: list[str] = Field(default_factory=list, min_length=1, max_length=80)
    is_public: bool = True

    @field_validator("repository_url", mode="before")
    @classmethod
    def validate_repository(cls, value: object) -> str:
        return _github_repository_url(value)

    @field_validator("commit_sha", mode="before")
    @classmethod
    def validate_commit(cls, value: object) -> str:
        cleaned = _clean_text(value).lower()
        if not re.fullmatch(r"[0-9a-f]{7,64}", cleaned):
            raise ValueError("Commit must be a 7–64 character hexadecimal Git commit SHA")
        return cleaned

    @field_validator("deployment_url", mode="before")
    @classmethod
    def validate_deployment(cls, value: object) -> str:
        return _safe_https_url(value, label="Deployment URL")

    @field_validator("demo_url", mode="before")
    @classmethod
    def validate_demo(cls, value: object) -> str:
        return _demo_url(value)

    @field_validator("reflection", mode="before")
    @classmethod
    def clean_reflection(cls, value: object) -> str:
        return _clean_text(value)

    @field_validator("declared_files", mode="before")
    @classmethod
    def normalize_manifest(cls, value: object) -> list[str]:
        if not isinstance(value, list):
            raise ValueError("Declared files must be a list")
        paths = [_manifest_path(item) for item in value]
        if len({path.casefold() for path in paths}) != len(paths):
            raise ValueError("Declared files cannot contain duplicates")
        return paths


class MissionPeerReviewRequest(BaseModel):
    signal: ReviewSignal = "working"
    comment: str = Field(min_length=24, max_length=1000)

    @field_validator("comment", mode="before")
    @classmethod
    def clean_comment(cls, value: object) -> str:
        return _clean_text(value)


class CareerProofSettingsUpdate(BaseModel):
    headline: str = Field(default="", max_length=240)
    is_public: bool = False

    @field_validator("headline", mode="before")
    @classmethod
    def clean_headline(cls, value: object) -> str:
        return _clean_text(value)
