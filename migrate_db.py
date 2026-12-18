
import os
import sqlite3
import psycopg
from psycopg.rows import dict_row

# Read the existing local database.
source_path = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "checkpoint_alert.db"
)

if not os.path.exists(source_path):
    raise FileNotFoundError("checkpoint_alert.db was not found.")

database_url = os.environ.get("DATABASE_URL")
if not database_url:
    raise RuntimeError("DATABASE_URL is missing.")

source = sqlite3.connect(source_path)
source.row_factory = sqlite3.Row

# Support older local databases that may not have a title column.
report_columns = {
    row["name"] for row in source.execute("PRAGMA table_info(reports)")
}
title_expression = "title" if "title" in report_columns else "'Checkpoint' AS title"

intersections = source.execute(
    "SELECT id, name, description FROM intersections ORDER BY id"
).fetchall()

roads = source.execute(
    "SELECT id, start_id, end_id, distance_km, one_way FROM roads ORDER BY id"
).fetchall()

reports = source.execute(
    f"""SELECT id, road_id, {title_expression},
        description, delay_minutes, status, reported_at
        FROM reports ORDER BY id"""
).fetchall()

print("Local database loaded:")
print(f"Intersections: {len(intersections)}")
print(f"Roads: {len(roads)}")
print(f"Reports: {len(reports)}")

with psycopg.connect(database_url, row_factory=dict_row) as target:
    with target.cursor() as cursor:

        # Create the tables if they do not already exist.
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS intersections (
                id BIGSERIAL PRIMARY KEY,
                name TEXT NOT NULL UNIQUE,
                description TEXT NOT NULL DEFAULT ''
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS roads (
                id BIGSERIAL PRIMARY KEY,
                start_id BIGINT NOT NULL REFERENCES intersections(id),
                end_id BIGINT NOT NULL REFERENCES intersections(id),
                distance_km DOUBLE PRECISION NOT NULL,
                one_way INTEGER NOT NULL DEFAULT 0
            )
        """)

        cursor.execute("""
            CREATE TABLE IF NOT EXISTS reports (
                id BIGSERIAL PRIMARY KEY,
                road_id BIGINT NOT NULL REFERENCES roads(id) ON DELETE CASCADE,
                title TEXT NOT NULL DEFAULT 'Checkpoint',
                description TEXT NOT NULL,
                delay_minutes INTEGER NOT NULL DEFAULT 0,
                status TEXT NOT NULL DEFAULT 'Active',
                reported_at TEXT NOT NULL
            )
        """)

        cursor.execute("""
            ALTER TABLE reports
            ADD COLUMN IF NOT EXISTS title TEXT NOT NULL DEFAULT 'Checkpoint'
        """)

        # Copy intersections first, then roads, then reports.
        cursor.executemany("""
            INSERT INTO intersections (id, name, description)
            VALUES (%s, %s, %s)
            ON CONFLICT (id) DO NOTHING
        """, [
            (r["id"], r["name"], r["description"])
            for r in intersections
        ])

        cursor.executemany("""
            INSERT INTO roads (id, start_id, end_id, distance_km, one_way)
            VALUES (%s, %s, %s, %s, %s)
            ON CONFLICT (id) DO NOTHING
        """, [
            (r["id"], r["start_id"], r["end_id"],
             r["distance_km"], r["one_way"])
            for r in roads
        ])

        cursor.executemany("""
            INSERT INTO reports
            (id, road_id, title, description, delay_minutes, status, reported_at)
            VALUES (%s, %s, %s, %s, %s, %s, %s)
            ON CONFLICT (id) DO NOTHING
        """, [
            (r["id"], r["road_id"], r["title"], r["description"],
             r["delay_minutes"], r["status"], r["reported_at"])
            for r in reports
        ])

        # Synchronize generated IDs with the imported IDs.
        for table in ("intersections", "roads", "reports"):
            cursor.execute(
                f"""SELECT setval(
                    pg_get_serial_sequence('{table}', 'id'),
                    COALESCE((SELECT MAX(id) FROM {table}), 1),
                    EXISTS (SELECT 1 FROM {table})
                )"""
            )

source.close()

print("SUCCESS: Existing database copied to Neon.")
