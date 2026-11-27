from datetime import datetime, timezone


def utc_now() -> datetime:
    """Return naive UTC for database columns stored without timezone metadata."""
    return datetime.now(timezone.utc).replace(tzinfo=None)
