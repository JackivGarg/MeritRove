from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class TrimmedModel(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True)


class PostCreate(TrimmedModel):
    title: str = Field(min_length=4, max_length=180)
    body: str = Field(min_length=8, max_length=8000)
    tags: list[str] = Field(default_factory=list, max_length=5)

    @model_validator(mode="after")
    def normalize_tags(self):
        tags: list[str] = []
        seen: set[str] = set()
        for raw_tag in self.tags:
            tag = raw_tag.strip().lower().replace(" ", "-")
            if tag and len(tag) <= 30 and tag not in seen:
                tags.append(tag)
                seen.add(tag)
        self.tags = tags
        return self


class PostUpdate(PostCreate):
    pass


class CommentCreate(TrimmedModel):
    body: str = Field(min_length=2, max_length=3000)


class CommentUpdate(CommentCreate):
    pass


class ReactionUpdate(BaseModel):
    reaction_type: Literal["like", "bookmark"]
    active: bool = True


class ContentReportCreate(TrimmedModel):
    post_id: int | None = None
    comment_id: int | None = None
    reason: str = Field(min_length=5, max_length=500)
    category: Literal["spam", "harassment", "unsafe", "misinformation", "other"] = "other"

    @model_validator(mode="after")
    def validate_single_target(self):
        if (self.post_id is None) == (self.comment_id is None):
            raise ValueError("Provide exactly one content target")
        return self


class ModerationUpdate(BaseModel):
    status: Literal["active", "hidden"]


class ReportStatusUpdate(BaseModel):
    status: Literal["reviewed", "dismissed"]
    resolution_note: str | None = Field(default=None, max_length=500)


class CommunityBanCreate(TrimmedModel):
    reason: str = Field(min_length=5, max_length=500)
    expires_at: datetime | None = None
