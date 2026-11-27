from datetime import datetime, timezone
import unittest

from backend.career.routes import _sortable_utc


class CareerActivityTimestampTests(unittest.TestCase):
    def test_mixed_datetime_styles_can_be_sorted(self):
        naive = datetime(2026, 9, 5, 10, 0, 0)
        aware = datetime(2026, 9, 5, 11, 0, 0, tzinfo=timezone.utc)

        ordered = sorted([naive, aware], key=_sortable_utc, reverse=True)

        self.assertEqual(ordered, [aware, naive])

    def test_naive_values_are_treated_as_utc(self):
        value = datetime(2026, 9, 5, 10, 0, 0)

        self.assertEqual(_sortable_utc(value), value.replace(tzinfo=timezone.utc))
