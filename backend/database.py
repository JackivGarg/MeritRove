from sqlalchemy.ext.declarative import declarative_base
from sqlalchemy.orm import sessionmaker

import logging
import os
from dotenv import load_dotenv

from backend.core.database_engine import create_postgres_engine, normalize_database_url

logger = logging.getLogger("interviewer.database")
load_dotenv()

_configured_url = os.getenv("DATABASE_URL", "").strip() or os.getenv("SUPABASE_DATABASE_URL", "").strip()
if not _configured_url:
    raise RuntimeError(
        "Supabase/Postgres database URL is required. Set DATABASE_URL or SUPABASE_DATABASE_URL in .env."
    )

SQLALCHEMY_DATABASE_URL = normalize_database_url(_configured_url)

if not SQLALCHEMY_DATABASE_URL.startswith("postgresql+psycopg://"):
    raise RuntimeError(
        "Only Supabase/Postgres is supported for the main backend database. "
        "Use a postgresql:// connection string in DATABASE_URL or SUPABASE_DATABASE_URL."
    )

database_target = SQLALCHEMY_DATABASE_URL.split("@")[-1]
logger.info("[DB] Database target configured: %s", database_target)

engine = create_postgres_engine(SQLALCHEMY_DATABASE_URL, application_name="interviewer-api")
SessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)

Base = declarative_base()

logger.info("[DB] SQLAlchemy engine and session factory initialized")
