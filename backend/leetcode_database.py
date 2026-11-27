import logging
import os

from dotenv import load_dotenv
from sqlalchemy.orm import declarative_base, sessionmaker

from backend.core.database_engine import create_postgres_engine, normalize_database_url

load_dotenv()

logger = logging.getLogger("interviewer.leetcode_db")


SUPABASE_DATABASE_URL = (
    os.getenv("LEETCODE_DATABASE_URL", "").strip()
    or os.getenv("SUPABASE_DATABASE_URL", "").strip()
    or os.getenv("DATABASE_URL", "").strip()
)

if SUPABASE_DATABASE_URL:
    LEETCODE_DATABASE_URL = normalize_database_url(SUPABASE_DATABASE_URL)
    main_database_url = normalize_database_url(
        os.getenv("DATABASE_URL", "").strip() or os.getenv("SUPABASE_DATABASE_URL", "").strip()
    )
    if main_database_url and LEETCODE_DATABASE_URL == main_database_url:
        from backend.database import SessionLocal, engine

        leetcode_engine = engine
        LeetCodeSessionLocal = SessionLocal
        logger.info("[LeetCodeDB] Reusing the main Supabase connection pool")
    else:
        leetcode_engine = create_postgres_engine(LEETCODE_DATABASE_URL, application_name="interviewer-question-bank")
        LeetCodeSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=leetcode_engine)
        logger.info("[LeetCodeDB] Dedicated Supabase engine initialized")
else:
    LEETCODE_DATABASE_URL = ""
    leetcode_engine = None
    LeetCodeSessionLocal = None
    logger.warning("[LeetCodeDB] SUPABASE_DATABASE_URL is not configured")


LeetCodeBase = declarative_base()


def get_leetcode_db():
    if LeetCodeSessionLocal is None:
        raise RuntimeError("LeetCode Supabase/Postgres database URL is not configured")
    db = LeetCodeSessionLocal()
    try:
        yield db
    finally:
        db.close()
