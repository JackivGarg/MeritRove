import json
import unittest

from fastapi import HTTPException
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker

from backend.community.models import Community, CommunityBan, CommunityComment, CommunityMembership, CommunityPost
from backend.community.routes import update_comment, update_post
from backend.community.schemas import CommentUpdate, PostUpdate
from backend.community.service import get_post_payload, list_communities, list_joined_feed
from backend.database import Base
from backend.models import Candidate


class CommunityBehaviorTests(unittest.TestCase):
    def setUp(self):
        self.engine = create_engine("sqlite:///:memory:")
        Base.metadata.create_all(self.engine)
        self.db = sessionmaker(bind=self.engine)()

    def tearDown(self):
        self.db.close()
        self.engine.dispose()

    def test_joined_feed_only_contains_joined_community_posts(self):
        student = Candidate(name="Student", email="student@example.test", password="hash", role="candidate")
        author = Candidate(name="Author", email="author@example.test", password="hash", role="candidate")
        joined = Community(slug="joined", name="Joined", description="Joined space", category="Practice")
        other = Community(slug="other", name="Other", description="Other space", category="Practice")
        self.db.add_all([student, author, joined, other])
        self.db.commit()
        self.db.add(CommunityMembership(community_id=joined.id, candidate_id=student.id))
        self.db.add_all([
            CommunityPost(community_id=joined.id, author_id=author.id, title="Joined discussion", body="A useful joined discussion", tags_json=json.dumps(["dsa"])),
            CommunityPost(community_id=other.id, author_id=author.id, title="Other discussion", body="A discussion outside the feed", tags_json="[]"),
        ])
        self.db.commit()

        payload = list_joined_feed(self.db, student.id, limit=20)

        self.assertEqual([post["title"] for post in payload["posts"]], ["Joined discussion"])
        self.assertEqual(payload["posts"][0]["community_slug"], "joined")
        self.assertTrue(payload["posts"][0]["viewer_joined"])
        self.assertEqual(payload["posts"][0]["feed_reason"], "following")

    def test_feed_adds_relevant_public_discovery_after_followed_posts(self):
        student = Candidate(
            name="Student",
            email="student@example.test",
            password="hash",
            role="candidate",
            skills="React, TypeScript",
            target_roles_json='["Frontend Developer"]',
        )
        author = Candidate(name="Author", email="author@example.test", password="hash", role="candidate")
        joined = Community(slug="joined", name="Joined", description="Joined space", category="Practice")
        discovery = Community(slug="builders", name="Builders", description="Project feedback", category="Technology")
        self.db.add_all([student, author, joined, discovery])
        self.db.commit()
        self.db.add(CommunityMembership(community_id=joined.id, candidate_id=student.id))
        self.db.add_all([
            CommunityPost(community_id=joined.id, author_id=author.id, title="Following discussion", body="A useful joined discussion", tags_json='["practice"]'),
            CommunityPost(community_id=discovery.id, author_id=author.id, title="React project feedback", body="Share your TypeScript interface for review", tags_json='["react", "portfolio"]'),
        ])
        self.db.commit()

        payload = list_joined_feed(self.db, student.id, limit=10)

        self.assertEqual([post["feed_reason"] for post in payload["posts"]], ["following", "suggested"])
        self.assertEqual(payload["posts"][1]["title"], "React project feedback")

    def test_catalog_summary_uses_one_query_and_returns_counts(self):
        student = Candidate(name="Student", email="student@example.test", password="hash", role="candidate")
        author = Candidate(name="Author", email="author@example.test", password="hash", role="candidate")
        community = Community(slug="fast", name="Fast", description="Fast space", category="Practice")
        self.db.add_all([student, author, community])
        self.db.commit()
        candidate_id = student.id
        community_id = community.id
        author_id = author.id
        self.db.add_all([
            CommunityMembership(community_id=community_id, candidate_id=candidate_id),
            CommunityMembership(community_id=community_id, candidate_id=author_id),
            CommunityPost(community_id=community_id, author_id=author_id, title="Active", body="Visible post body", tags_json="[]"),
            CommunityPost(community_id=community_id, author_id=author_id, title="Deleted", body="Hidden post body", tags_json="[]", status="deleted"),
        ])
        self.db.commit()
        statements: list[str] = []

        def record_query(_connection, _cursor, statement, _parameters, _context, _executemany):
            if statement.lstrip().upper().startswith("SELECT"):
                statements.append(statement)

        event.listen(self.engine, "before_cursor_execute", record_query)
        try:
            payload = list_communities(self.db, candidate_id)
        finally:
            event.remove(self.engine, "before_cursor_execute", record_query)

        self.assertEqual(len(statements), 1)
        self.assertEqual(payload[0]["member_count"], 2)
        self.assertEqual(payload[0]["post_count"], 1)
        self.assertTrue(payload[0]["joined"])

    def test_community_payload_never_uses_email_as_public_name(self):
        student = Candidate(name=" ", email="private@example.test", password="hash", role="candidate")
        community = Community(slug="privacy", name="Privacy", description="Privacy space", category="Practice")
        self.db.add_all([student, community])
        self.db.commit()
        post = CommunityPost(community_id=community.id, author_id=student.id, title="Useful question", body="A discussion without a profile name", tags_json="[]")
        self.db.add(post)
        self.db.commit()

        payload = get_post_payload(self.db, post, student.id)

        self.assertEqual(payload["author_name"], "Community member")
        self.assertNotIn("private@example.test", str(payload))

    def test_suspension_blocks_post_and_comment_edits(self):
        student = Candidate(name="Student", email="student@example.test", password="hash", role="candidate")
        community = Community(slug="moderation", name="Moderation", description="Moderation space", category="Practice")
        self.db.add_all([student, community])
        self.db.commit()
        post = CommunityPost(community_id=community.id, author_id=student.id, title="Original title", body="Original post body", tags_json="[]")
        self.db.add(post)
        self.db.commit()
        comment = CommunityComment(post_id=post.id, author_id=student.id, body="Original comment")
        self.db.add(comment)
        self.db.add(CommunityBan(community_id=community.id, candidate_id=student.id, created_by=student.id, reason="Moderation test"))
        self.db.commit()

        with self.assertRaises(HTTPException) as post_error:
            update_post(post.id, PostUpdate(title="Updated title", body="Updated post body"), self.db, (student, "candidate"))
        with self.assertRaises(HTTPException) as comment_error:
            update_comment(comment.id, CommentUpdate(body="Updated comment"), self.db, (student, "candidate"))

        self.assertEqual(post_error.exception.status_code, 403)
        self.assertEqual(comment_error.exception.status_code, 403)


if __name__ == "__main__":
    unittest.main()
