-- Keep the SQLAlchemy-generated indexes and remove exact duplicates from
-- earlier migrations. These are schema-only cleanups; query coverage remains.
drop index if exists public.ix_events_type;
drop index if exists public.ix_readiness_dimensions_snapshot_id;
drop index if exists public.ix_readiness_source_fingerprint;
