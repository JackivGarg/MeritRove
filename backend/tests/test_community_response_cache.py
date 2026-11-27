import unittest
from unittest.mock import patch

from backend.community import response_cache


class _ImmediateExecutor:
    def submit(self, fn, *args, **kwargs):
        fn(*args, **kwargs)


class CommunityResponseCacheTests(unittest.TestCase):
    def setUp(self):
        with response_cache._lock:
            response_cache._hot_entries.clear()
            response_cache._invalidated_keys.clear()

    def tearDown(self):
        with response_cache._lock:
            response_cache._hot_entries.clear()
            response_cache._invalidated_keys.clear()

    def test_invalidation_does_not_revive_an_older_remote_value(self):
        key = "test:community:response-cache"
        with patch.object(response_cache, "_shared_cache_writer", _ImmediateExecutor()), patch.object(
            response_cache.cache_service, "get_json", return_value={"version": "old"}
        ), patch.object(
            response_cache.cache_service, "set_json", return_value=True
        ), patch.object(response_cache.cache_service, "_pipeline", return_value=[]):
            response_cache.store_cached_response(key, {"version": "current"}, 30)
            self.assertEqual(response_cache.get_cached_response(key), {"version": "current"})

            response_cache.invalidate_cached_responses(key)

            self.assertIsNone(response_cache.get_cached_response(key))


if __name__ == "__main__":
    unittest.main()
