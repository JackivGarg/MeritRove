import unittest

from backend.api.paths import API_V1_PREFIX
from backend.main import app


class PlatformFoundationTests(unittest.TestCase):
    def test_current_endpoints_have_versioned_and_legacy_routes(self):
        paths = {route.path for route in app.routes}
        canonical_paths = {
            f"{API_V1_PREFIX}/me",
            f"{API_V1_PREFIX}/auth/login",
            f"{API_V1_PREFIX}/auth/signup/candidate",
            f"{API_V1_PREFIX}/interview/templates",
            f"{API_V1_PREFIX}/company-mode",
            f"{API_V1_PREFIX}/candidate/sessions",
            f"{API_V1_PREFIX}/interview/prepare",
            f"{API_V1_PREFIX}/interview/sessions/{{session_id}}/insights",
        }
        legacy_paths = {
            "/",
            "/login",
            "/signup/candidate",
            "/api/interview/templates",
            "/api/company-mode",
            "/candidate/sessions",
            "/api/interview/prepare",
            "/api/interview/sessions/{session_id}/insights",
        }
        self.assertTrue(canonical_paths.issubset(paths))
        self.assertTrue(legacy_paths.issubset(paths))

    def test_openapi_publishes_canonical_contract_only(self):
        documented_paths = set(app.openapi()["paths"])
        self.assertIn(f"{API_V1_PREFIX}/interview/templates", documented_paths)
        self.assertIn(f"{API_V1_PREFIX}/health", documented_paths)
        self.assertNotIn("/api/interview/templates", documented_paths)
        self.assertNotIn("/login", documented_paths)


if __name__ == "__main__":
    unittest.main()
