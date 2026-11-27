from sqlalchemy import Boolean, CheckConstraint, Column, DateTime, ForeignKey, Index, Integer, String, Text, UniqueConstraint

from backend.database import Base
from backend.platform.time import utc_now


class Community(Base):
    __tablename__ = "communities"

    id = Column(Integer, primary_key=True)
    slug = Column(String(80), nullable=False, unique=True, index=True)
    name = Column(String(120), nullable=False)
    description = Column(Text, nullable=False, default="")
    category = Column(String(60), nullable=False, index=True)
    accent_color = Column(String(20), nullable=False, default="#0f8c68")
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class CommunityMembership(Base):
    __tablename__ = "community_memberships"
    __table_args__ = (
        UniqueConstraint("community_id", "candidate_id", name="uq_community_membership_candidate"),
        CheckConstraint("member_role in ('member', 'moderator')", name="ck_community_membership_role"),
        Index("ix_community_memberships_candidate_joined", "candidate_id", "joined_at"),
    )

    id = Column(Integer, primary_key=True)
    community_id = Column(Integer, ForeignKey("communities.id", ondelete="CASCADE"), nullable=False, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    member_role = Column(String(20), nullable=False, default="member")
    joined_at = Column(DateTime, nullable=False, default=utc_now)


class CommunityPost(Base):
    __tablename__ = "community_posts"
    __table_args__ = (
        CheckConstraint("status in ('active', 'hidden', 'deleted')", name="ck_community_post_status"),
        Index("ix_community_posts_feed", "community_id", "status", "created_at"),
    )

    id = Column(Integer, primary_key=True)
    community_id = Column(Integer, ForeignKey("communities.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    title = Column(String(180), nullable=False)
    body = Column(Text, nullable=False)
    tags_json = Column(Text, nullable=False, default="[]")
    status = Column(String(20), nullable=False, default="active", index=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)


class CommunityComment(Base):
    __tablename__ = "community_comments"
    __table_args__ = (
        CheckConstraint("status in ('active', 'hidden', 'deleted')", name="ck_community_comment_status"),
        Index("ix_community_comments_post_created", "post_id", "status", "created_at"),
    )

    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("community_posts.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    body = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="active", index=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)


class CommunityReaction(Base):
    __tablename__ = "community_reactions"
    __table_args__ = (
        UniqueConstraint("post_id", "candidate_id", "reaction_type", name="uq_community_reaction_candidate"),
        CheckConstraint("reaction_type in ('like', 'bookmark')", name="ck_community_reaction_type"),
    )

    id = Column(Integer, primary_key=True)
    post_id = Column(Integer, ForeignKey("community_posts.id", ondelete="CASCADE"), nullable=False, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    reaction_type = Column(String(20), nullable=False)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class ContentReport(Base):
    __tablename__ = "content_reports"
    __table_args__ = (
        CheckConstraint("status in ('pending', 'reviewed', 'dismissed')", name="ck_content_report_status"),
        CheckConstraint(
            "(post_id is not null and comment_id is null) or (post_id is null and comment_id is not null)",
            name="ck_content_report_single_target",
        ),
        Index("ix_content_reports_queue", "status", "created_at"),
    )

    id = Column(Integer, primary_key=True)
    reporter_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    post_id = Column(Integer, ForeignKey("community_posts.id", ondelete="CASCADE"), nullable=True, index=True)
    comment_id = Column(Integer, ForeignKey("community_comments.id", ondelete="CASCADE"), nullable=True, index=True)
    reason = Column(String(500), nullable=False)
    category = Column(String(40), nullable=False, default="other")
    status = Column(String(20), nullable=False, default="pending", index=True)
    resolution_note = Column(String(500), nullable=True)
    resolved_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class CommunityBan(Base):
    __tablename__ = "community_bans"
    __table_args__ = (
        UniqueConstraint("community_id", "candidate_id", name="uq_community_ban_candidate"),
        Index("ix_community_bans_candidate_expires", "candidate_id", "expires_at"),
    )

    id = Column(Integer, primary_key=True)
    community_id = Column(Integer, ForeignKey("communities.id", ondelete="CASCADE"), nullable=False, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    created_by = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    reason = Column(String(500), nullable=False)
    expires_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)


class CommunityCircle(Base):
    """A candidate-owned small collaboration group inside Community."""

    __tablename__ = "community_circles"
    __table_args__ = (
        CheckConstraint("visibility in ('public', 'private')", name="ck_community_circle_visibility"),
        Index("ix_community_circles_catalog", "visibility", "is_active", "created_at"),
        Index("ix_community_circles_owner_created", "owner_id", "created_at"),
    )

    id = Column(Integer, primary_key=True)
    owner_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    name = Column(String(120), nullable=False)
    motto = Column(String(260), nullable=False)
    description = Column(Text, nullable=False, default="")
    visibility = Column(String(20), nullable=False, default="public", index=True)
    requirements_json = Column(Text, nullable=False, default="{}")
    is_active = Column(Boolean, nullable=False, default=True, index=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)


class CommunityCircleMembership(Base):
    __tablename__ = "community_circle_memberships"
    __table_args__ = (
        UniqueConstraint("circle_id", "candidate_id", name="uq_community_circle_member"),
        CheckConstraint("member_role in ('owner', 'member')", name="ck_community_circle_member_role"),
        CheckConstraint("join_source in ('created', 'joined', 'invited', 'added')", name="ck_community_circle_join_source"),
        Index("ix_community_circle_memberships_candidate_joined", "candidate_id", "joined_at"),
    )

    id = Column(Integer, primary_key=True)
    circle_id = Column(Integer, ForeignKey("community_circles.id", ondelete="CASCADE"), nullable=False, index=True)
    candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    member_role = Column(String(20), nullable=False, default="member")
    join_source = Column(String(20), nullable=False, default="joined")
    joined_at = Column(DateTime, nullable=False, default=utc_now)


class CommunityCircleInvitation(Base):
    __tablename__ = "community_circle_invitations"
    __table_args__ = (
        UniqueConstraint("circle_id", "invited_candidate_id", name="uq_community_circle_invitation"),
        CheckConstraint("status in ('pending', 'accepted', 'revoked')", name="ck_community_circle_invitation_status"),
        Index("ix_community_circle_invitations_recipient", "invited_candidate_id", "status", "updated_at"),
    )

    id = Column(Integer, primary_key=True)
    circle_id = Column(Integer, ForeignKey("community_circles.id", ondelete="CASCADE"), nullable=False, index=True)
    invited_candidate_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    invited_by_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    status = Column(String(20), nullable=False, default="pending", index=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)


class CommunityCircleMessage(Base):
    __tablename__ = "community_circle_messages"
    __table_args__ = (
        CheckConstraint("status in ('active', 'deleted')", name="ck_community_circle_message_status"),
        Index("ix_community_circle_messages_timeline", "circle_id", "status", "created_at"),
    )

    id = Column(Integer, primary_key=True)
    circle_id = Column(Integer, ForeignKey("community_circles.id", ondelete="CASCADE"), nullable=False, index=True)
    author_id = Column(Integer, ForeignKey("candidates.id", ondelete="CASCADE"), nullable=False, index=True)
    body = Column(Text, nullable=False)
    status = Column(String(20), nullable=False, default="active", index=True)
    created_at = Column(DateTime, nullable=False, default=utc_now)
    updated_at = Column(DateTime, nullable=False, default=utc_now, onupdate=utc_now)
