"""Read-only inventory of application tables in the connected Supabase public schema.

Prints schema metadata and exact row counts as JSON. It never reads row contents.
"""

from __future__ import annotations

import json
from datetime import UTC

from sqlalchemy import text

from backend.database import engine


TABLES_SQL = text("""
    select c.relname as table_name, pg_total_relation_size(c.oid) as size_bytes
    from pg_class c
    join pg_namespace n on n.oid = c.relnamespace
    where n.nspname = 'public' and c.relkind in ('r', 'p')
    order by c.relname
""")

COLUMNS_SQL = text("""
    select cols.table_name, cols.column_name,
           format_type(attr.atttypid, attr.atttypmod) as formatted_type,
           cols.is_nullable, cols.is_identity, cols.ordinal_position
    from information_schema.columns cols
    join pg_namespace ns on ns.nspname = cols.table_schema
    join pg_class cls on cls.relnamespace = ns.oid and cls.relname = cols.table_name
    join pg_attribute attr on attr.attrelid = cls.oid and attr.attname = cols.column_name
    where cols.table_schema = 'public'
    order by cols.table_name, cols.ordinal_position
""")

KEYS_SQL = text("""
    select tc.table_name, kcu.column_name, tc.constraint_type,
           ccu.table_name as referenced_table, ccu.column_name as referenced_column
    from information_schema.table_constraints tc
    join information_schema.key_column_usage kcu
      on tc.constraint_name = kcu.constraint_name
     and tc.table_schema = kcu.table_schema
    left join information_schema.constraint_column_usage ccu
      on tc.constraint_name = ccu.constraint_name
     and tc.table_schema = ccu.table_schema
    where tc.table_schema = 'public'
      and tc.constraint_type in ('PRIMARY KEY', 'FOREIGN KEY')
    order by tc.table_name, kcu.ordinal_position
""")


def main() -> None:
    with engine.connect() as connection:
        with connection.begin():
            connection.execute(text("set transaction isolation level repeatable read read only"))
            observed_at = connection.execute(text("select now()")).scalar_one().astimezone(UTC).isoformat()
            database_name = connection.execute(text("select current_database()")).scalar_one()
            table_rows = connection.execute(TABLES_SQL).mappings().all()
            column_rows = connection.execute(COLUMNS_SQL).mappings().all()
            key_rows = connection.execute(KEYS_SQL).mappings().all()

            columns_by_table: dict[str, list[dict[str, object]]] = {}
            for row in column_rows:
                columns_by_table.setdefault(row["table_name"], []).append({
                    "name": row["column_name"],
                    "type": row["formatted_type"],
                    "nullable": row["is_nullable"] == "YES",
                    "identity": row["is_identity"] == "YES",
                    "keys": [],
                })

            for row in key_rows:
                for column in columns_by_table.get(row["table_name"], []):
                    if column["name"] == row["column_name"]:
                        if row["constraint_type"] == "PRIMARY KEY":
                            column["keys"].append("PK")
                        else:
                            column["keys"].append(f"FK → {row['referenced_table']}.{row['referenced_column']}")

            tables = []
            for row in table_rows:
                name = row["table_name"]
                quoted_name = '"' + name.replace('"', '""') + '"'
                count = connection.execute(text(f"select count(*) from public.{quoted_name}")).scalar_one()
                has_candidate_id = any(column["name"] == "candidate_id" for column in columns_by_table.get(name, []))
                candidate_count = connection.execute(
                    text(f"select count(distinct candidate_id) from public.{quoted_name}")
                ).scalar_one() if has_candidate_id else None
                tables.append({
                    "name": name,
                    "rows": count,
                    "size_bytes": row["size_bytes"],
                    "distinct_candidates": candidate_count,
                    "columns": columns_by_table.get(name, []),
                })

            roadmap_summary = {
                "candidate_roles": dict(connection.execute(text(
                    "select role::text, count(*) from public.candidates group by role"
                )).all()),
                "active_plans": connection.execute(text(
                    "select count(*) from public.career_plans where is_active"
                )).scalar_one(),
                "students_with_plans": connection.execute(text(
                    "select count(distinct candidate_id) from public.career_plans"
                )).scalar_one(),
                "verified_leetcode_profiles": connection.execute(text(
                    "select count(*) from public.candidate_leetcode_profiles where is_verified"
                )).scalar_one(),
                "verified_github_profiles": connection.execute(text(
                    "select count(*) from public.candidate_github_profiles where is_verified"
                )).scalar_one(),
            }

    print(json.dumps({"observed_at": observed_at, "database": database_name, "schema": "public", "tables": tables, "roadmap_summary": roadmap_summary}))


if __name__ == "__main__":
    main()
