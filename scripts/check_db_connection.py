import os
import socket
from urllib.parse import urlparse

import psycopg
from dotenv import load_dotenv


def _mask_url(url: str) -> str:
    parsed = urlparse(url)
    if not parsed.password:
        return url
    return url.replace(parsed.password, "***")


def _env_url() -> str:
    load_dotenv()
    return (os.getenv("DATABASE_URL") or os.getenv("SUPABASE_DATABASE_URL") or "").strip()


def main() -> int:
    url = _env_url()
    if not url:
        print("ERROR: DATABASE_URL or SUPABASE_DATABASE_URL is missing in .env")
        return 1

    parsed = urlparse(url)
    print(f"Testing: {_mask_url(url)}")
    print(f"Host: {parsed.hostname or 'unknown'}")
    print(f"Port: {parsed.port or 'default'}")

    try:
        addresses = socket.getaddrinfo(parsed.hostname, parsed.port or 5432, type=socket.SOCK_STREAM)
        printable = sorted({item[4][0] for item in addresses})
        print(f"DNS addresses: {', '.join(printable)}")
    except Exception as exc:
        print(f"DNS lookup failed: {type(exc).__name__}: {exc}")

    try:
        with psycopg.connect(url, connect_timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute("select current_database(), current_user")
                database, user = cur.fetchone()
        print(f"OK: connected to database={database}, user={user}")
        return 0
    except Exception as exc:
        print(f"ERROR: connection failed: {type(exc).__name__}: {exc}")
        if parsed.hostname and parsed.hostname.startswith("db.") and parsed.hostname.endswith(".supabase.co"):
            print(
                "Hint: this is the direct Supabase database host. On local networks without IPv6 support, "
                "use the Shared Pooler session-mode URL (port 5432) for this persistent FastAPI backend."
            )
        return 2


if __name__ == "__main__":
    raise SystemExit(main())
