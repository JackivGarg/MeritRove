import json
import unittest
from types import SimpleNamespace

from backend.community.circle_vector_service import circle_document, rank_circles_by_relevance


def circle(circle_id: int, name: str, motto: str, description: str, requirements: dict | None = None):
    return SimpleNamespace(
        id=circle_id,
        name=name,
        motto=motto,
        description=description,
        requirements_json=json.dumps(requirements or {}),
    )


class CircleVectorFallbackTests(unittest.TestCase):
    def test_document_includes_public_motto_and_requirements(self):
        document = circle_document(circle(7, "ML builders", "Build model projects", "Evaluate an applied project", {"skills": ["Python"], "min_github_score": 40}))

        self.assertEqual(document.circle_id, 7)
        self.assertIn("Build model projects", document.text)
        self.assertIn("Python", document.text)
        self.assertIn("github portfolio score", document.text)

    def test_local_relevance_prefers_related_circle_language(self):
        applied_ml = circle(1, "Applied ML Builders", "Turn a model into a strong portfolio story", "Evaluation and machine learning project feedback")
        dsa = circle(2, "Daily DSA", "Solve coding problems consistently", "Algorithms and LeetCode practice")

        ranked = rank_circles_by_relevance([dsa, applied_ml], "machine learning portfolio")

        self.assertEqual(ranked[0], applied_ml.id)
        self.assertNotIn(dsa.id, ranked)


if __name__ == "__main__":
    unittest.main()
