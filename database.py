

"""database.py - SQLite locally, Neon PostgreSQL when deployed."""
import os
import sqlite3
import shutil
import re
from datetime import datetime

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checkpoint_alert.db")


class PostgresCursor:
    def __init__(self, cursor, lastrowid=None):
        self.cursor = cursor
        self.lastrowid = lastrowid

    def fetchall(self):
        return self.cursor.fetchall()

    def fetchone(self):
        return self.cursor.fetchone()

    @property
    def rowcount(self):
        return self.cursor.rowcount


class PostgresConnection:
    def __init__(self, connection):
        self.connection = connection

    
    def execute(self, sql, params=()):
        sql = sql.strip()

        if sql.upper() == "PRAGMA FOREIGN_KEYS = ON":
            return PostgresCursor(self.connection.cursor())

        if sql.upper() == "PRAGMA TABLE_INFO(REPORTS)":
            cursor = self.connection.execute("""
                SELECT column_name AS name
                FROM information_schema.columns
                WHERE table_schema = current_schema()
                  AND table_name = 'reports'
            """)
            return PostgresCursor(cursor)

        ignore_conflicts = bool(
            re.match(r"INSERT\s+OR\s+IGNORE\s+INTO", sql, re.IGNORECASE)
        )

        sql = sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
        sql = re.sub(
            r"INSERT\s+OR\s+IGNORE\s+INTO",
            "INSERT INTO",
            sql,
            flags=re.IGNORECASE
        )
        sql = sql.replace("?", "%s")

        is_insert = bool(re.match(r"INSERT\s+INTO", sql, re.IGNORECASE))

        if ignore_conflicts and "ON CONFLICT" not in sql.upper():
            sql = sql.rstrip(";") + " ON CONFLICT DO NOTHING"

        if is_insert and "RETURNING" not in sql.upper():
            sql = sql.rstrip(";") + " RETURNING id"

        cursor = self.connection.execute(sql, params)
        new_id = None

        if is_insert:
            row = cursor.fetchone()
            if row:
                new_id = row["id"]

        return PostgresCursor(cursor, new_id)


        sql = sql.replace("INTEGER PRIMARY KEY AUTOINCREMENT", "SERIAL PRIMARY KEY")
        sql = re.sub(r"INSERT\s+OR\s+IGNORE\s+INTO", "INSERT INTO", sql, flags=re.IGNORECASE)

        if re.match(r"INSERT\s+INTO", sql, flags=re.IGNORECASE) and "ON CONFLICT" not in sql.upper():
            sql = sql.rstrip(";") + " ON CONFLICT DO NOTHING" if "OR IGNORE" in sql.upper() else sql

        sql = sql.replace("?", "%s")

        is_insert = bool(re.match(r"INSERT\s+INTO", sql, flags=re.IGNORECASE))
        if is_insert and "RETURNING" not in sql.upper():
            sql = sql.rstrip(";") + " RETURNING id"

        cursor = self.connection.execute(sql, params)
        new_id = None

        if is_insert:
            row = cursor.fetchone()
            if row:
                new_id = row["id"]

        return PostgresCursor(cursor, new_id)

    def executescript(self, script):
        for statement in script.split(";"):
            if statement.strip():
                self.execute(statement)

    def commit(self):
        self.connection.commit()

    def close(self):
        self.connection.close()


def get_connection():
    database_url = os.environ.get("DATABASE_URL")

    if database_url:
        import psycopg
        from psycopg.rows import dict_row

        connection = psycopg.connect(database_url, row_factory=dict_row)
        return PostgresConnection(connection)

    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def run_query(sql, params=()):
    conn = get_connection()
    rows = conn.execute(sql, params).fetchall()
    conn.close()
    return rows


def run_change(sql, params=()):
    conn = get_connection()
    cursor = conn.execute(sql, params)
    conn.commit()
    new_id = cursor.lastrowid
    conn.close()
    return new_id


def init_db():
    """Create the tables if they do not exist yet."""
    conn = get_connection()

    conn.executescript("""
        CREATE TABLE IF NOT EXISTS intersections (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            name TEXT NOT NULL UNIQUE,
            description TEXT NOT NULL DEFAULT ''
        );
        CREATE TABLE IF NOT EXISTS roads (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            start_id INTEGER NOT NULL REFERENCES intersections(id),
            end_id INTEGER NOT NULL REFERENCES intersections(id),
            distance_km REAL NOT NULL,
            one_way INTEGER NOT NULL DEFAULT 0
        );
        CREATE TABLE IF NOT EXISTS reports (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            road_id INTEGER NOT NULL REFERENCES roads(id) ON DELETE CASCADE,
            title TEXT NOT NULL DEFAULT 'Checkpoint',
            description TEXT NOT NULL,
            delay_minutes INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'Active',
            reported_at TEXT NOT NULL
        );
    """)

    report_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(reports)").fetchall()
    }

    if "title" not in report_columns:
        conn.execute(
            "ALTER TABLE reports ADD COLUMN title TEXT NOT NULL DEFAULT 'Checkpoint'"
        )

    conn.commit()
    conn.close()

    add_bagbaguin_bocaue_intersections()


# ---------------- intersections ----------------
def get_intersections():
    return run_query("SELECT * FROM intersections ORDER BY id")


def get_intersection(intersection_id):
    rows = run_query("SELECT * FROM intersections WHERE id = ?", (intersection_id,))
    return rows[0] if rows else None


def intersection_name_exists(name, ignore_id=0):
    rows = run_query(
        "SELECT id FROM intersections WHERE lower(name) = lower(?) AND id != ?",
        (name, ignore_id)
    )
    return len(rows) > 0


def add_intersection(name, description):
    return run_change(
        "INSERT INTO intersections (name, description) VALUES (?, ?)",
        (name, description)
    )


def update_intersection(intersection_id, name, description):
    run_change(
        "UPDATE intersections SET name = ?, description = ? WHERE id = ?",
        (name, description, intersection_id)
    )


def count_roads_at_intersection(intersection_id):
    rows = run_query(
        "SELECT COUNT(*) AS total FROM roads WHERE start_id = ? OR end_id = ?",
        (intersection_id, intersection_id)
    )
    return rows[0]["total"]


def delete_intersection(intersection_id):
    run_change("DELETE FROM intersections WHERE id = ?", (intersection_id,))


# ---------------- roads ----------------
def get_roads():
    return run_query("""
        SELECT r.*, s.name AS start_name, e.name AS end_name
        FROM roads r
        JOIN intersections s ON r.start_id = s.id
        JOIN intersections e ON r.end_id = e.id
        ORDER BY r.id
    """)


def get_road(road_id):
    for road in get_roads():
        if road["id"] == road_id:
            return road
    return None


def road_exists(start_id, end_id, ignore_id=0):
    """Check for a road in either direction."""
    rows = run_query("""
        SELECT id
        FROM roads
        WHERE (
            (start_id = ? AND end_id = ?)
            OR
            (start_id = ? AND end_id = ?)
        )
        AND id != ?
    """, (start_id, end_id, end_id, start_id, ignore_id))

    return len(rows) > 0


def add_road(start_id, end_id, distance_km, one_way):
    return run_change(
        "INSERT INTO roads (start_id, end_id, distance_km, one_way) VALUES (?, ?, ?, ?)",
        (start_id, end_id, distance_km, one_way)
    )


def get_or_create_intersection(name, description=""):
    """Reuse an intersection if it already exists; otherwise create it."""
    rows = run_query(
        "SELECT id FROM intersections WHERE lower(name) = lower(?)",
        (name,)
    )

    if rows:
        return rows[0]["id"]

    return add_intersection(name, description)


def road_connection_exists(start_id, end_id, one_way=0):
    """Check whether a road connection already exists."""
    if one_way:
        rows = run_query(
            """
            SELECT id FROM roads
            WHERE start_id = ? AND end_id = ?
            """,
            (start_id, end_id)
        )
    else:
        rows = run_query(
            """
            SELECT id FROM roads
            WHERE (start_id = ? AND end_id = ?)
               OR (start_id = ? AND end_id = ?)
            """,
            (start_id, end_id, end_id, start_id)
        )

    return len(rows) > 0


def add_road_if_missing(start_name, end_name, distance_km, one_way=0):
    """Add a road only if the connection does not already exist."""
    if distance_km <= 0:
        raise ValueError("Road distance must be greater than zero.")

    start_id = get_or_create_intersection(start_name)
    end_id = get_or_create_intersection(end_name)

    if road_connection_exists(start_id, end_id, one_way):
        print(f"Skipped existing road: {start_name} -> {end_name}")
        return None

    road_id = add_road(start_id, end_id, distance_km, one_way)

    print(f"Added road: {start_name} -> {end_name} ({distance_km} km)")
    return road_id


def update_road(road_id, start_id, end_id, distance_km, one_way):
    run_change(
        "UPDATE roads SET start_id = ?, end_id = ?, distance_km = ?, one_way = ? WHERE id = ?",
        (start_id, end_id, distance_km, one_way, road_id)
    )


def delete_road(road_id):
    run_change("DELETE FROM roads WHERE id = ?", (road_id,))


# ---------------- checkpoint reports ----------------
def get_reports():
    return run_query("SELECT * FROM reports ORDER BY id")


def get_report(report_id):
    rows = run_query("SELECT * FROM reports WHERE id = ?", (report_id,))
    return rows[0] if rows else None


def add_report(road_id, title, description, delay_minutes, status, reported_at):
    return run_change("""
        INSERT INTO reports
        (road_id, title, description, delay_minutes, status, reported_at)
        VALUES (?, ?, ?, ?, ?, ?)
    """, (road_id, title, description, delay_minutes, status, reported_at))


def update_report(report_id, road_id, title, description, delay_minutes, status):
    run_change("""
        UPDATE reports
        SET road_id = ?, title = ?, description = ?, delay_minutes = ?, status = ?
        WHERE id = ?
    """, (road_id, title, description, delay_minutes, status, report_id))


def delete_report(report_id):
    run_change("DELETE FROM reports WHERE id = ?", (report_id,))


# ---------------- sample data ----------------


def create_database_backup():
    """Create a timestamped SQLite backup locally.
    
    Skip file backups on Vercel because production uses
    PostgreSQL through Neon and the deployment filesystem
    is read-only.
    """

    # Skip SQLite file backups in production.
    if os.environ.get("VERCEL") == "1" or os.environ.get("DATABASE_URL"):
        print("Skipping SQLite backup: production uses PostgreSQL.")
        return None

    # No local database file to back up.
    if not os.path.exists(DB_FILE):
        return None

    backup_dir = os.path.join(os.path.dirname(DB_FILE), "backups")
    os.makedirs(backup_dir, exist_ok=True)

    timestamp = datetime.now().strftime("%Y%m%d_%H%M%S_%f")
    backup_path = os.path.join(
        backup_dir,
        f"checkpoint_alert_{timestamp}.db"
    )

    shutil.copy2(DB_FILE, backup_path)

    print(f"Database backup created: {backup_path}")
    return backup_path


def load_sample_data():
    """Safely add missing sample intersections and roads without deleting user data.

    Despite the legacy function name, this no longer resets the database and
    never inserts simulated checkpoint reports. It is safe to run repeatedly.
    """
    create_database_backup()

    # Keep the original reference locations available, adding only missing ones.
    original_locations = [
        "PUP Santa Maria Gate",
        "Pulong Buhangin Junction",
        "Santa Maria Town Proper",
        "Balagtas Crossing",
        "Bocaue Exit",
        "Bocaue Town Proper",
        "Marilao Interchange",
        "Meycauayan Terminal",
    ]
    for name in original_locations:
        get_or_create_intersection(name)

    # Both functions are additive: existing roads and intersections are reused.
    add_santa_maria_roads()
    add_bagbaguin_bocaue_intersections()

    # Fill descriptions only where they are blank or still the old default.
    update_intersection_descriptions()

    # Remove only the old generic demo rows from the previous sample dataset.
    # User-created reports (which do not carry this reserved marker) remain intact.
    conn = get_connection()
    removed_demo_rows = conn.execute(
        "DELETE FROM reports WHERE description LIKE 'SIMULATED DEMO:%'"
    ).rowcount
    conn.commit()
    conn.close()
    if removed_demo_rows:
        print(f"Replaced {removed_demo_rows} old generic demo reports.")

    # Add the four requested demonstration reports using the exact report
    # categories supported by app.py. Existing user reports are never replaced.
    add_sample_checkpoint_reports()

    print("Sample road network and demonstration reports integrated safely.")
    print("Existing roads, intersections, checkpoint reports, and custom descriptions were preserved.")



def add_sample_checkpoint_reports():
    """Insert the four requested sample reports once, using valid report types.

    These are clearly marked demonstration entries, not verified live incidents.
    The function resolves each report to an existing road segment and skips an
    entry if an Active report with the same road and title already exists.
    """
    samples = [
        {
            "start": "Kanto Pa-Linawan",
            "end": "Bulac Chapel",
            "title": "Checkpoint",
            "description": "Sample checkpoint report near Kanto Pa-Linawan. Demonstration entry only; current checkpoint activity has not been verified.",
            "delay": 4,
        },
        {
            "start": "Catmon Bridge",
            "end": "San Jose Patag",
            "title": "Checkpoint",
            "description": "Sample checkpoint report along the San Jose Patag approach. Demonstration entry only; current checkpoint activity has not been verified.",
            "delay": 5,
        },
        {
            "start": "Guyong",
            "end": "Santa Maria Town Proper",
            "title": "Road Repair",
            "description": "Sample road repair report on the Guyong route toward Santa Maria. Demonstration entry only; no active work zone has been verified.",
            "delay": 12,
        },
        {
            "start": "Burgundy Homes",
            "end": "Santa Maria Town Proper",
            "title": "Traffic Enforcement",
            "description": "Sample traffic patrol report near Santa Maria Town Proper. Demonstration entry only; no live patrol deployment has been verified.",
            "delay": 2,
        },
    ]

    conn = get_connection()
    inserted = 0
    for item in samples:
        road = conn.execute(
            """SELECT r.id FROM roads r
               JOIN intersections s ON s.id = r.start_id
               JOIN intersections e ON e.id = r.end_id
               WHERE (lower(s.name) = lower(?) AND lower(e.name) = lower(?))
                  OR (lower(s.name) = lower(?) AND lower(e.name) = lower(?))
               ORDER BY r.id LIMIT 1""",
            (item["start"], item["end"], item["end"], item["start"])
        ).fetchone()
        if road is None:
            print(f"Skipped sample report; road not found: {item['start']} - {item['end']}")
            continue

        already_exists = conn.execute(
            """SELECT id, description FROM reports
               WHERE road_id = ? AND title = ? AND status = 'Active'
               ORDER BY id LIMIT 1""",
            (road["id"], item["title"])
        ).fetchone()
        if already_exists:
            # Refresh only the old generic demo placeholder. Never overwrite a
            # user-written report, even if it is on the same road and category.
            if (already_exists["description"] or "").startswith("SIMULATED DEMO:"):
                conn.execute(
                    """UPDATE reports SET description = ?, delay_minutes = ?
                       WHERE id = ?""",
                    (item["description"], item["delay"], already_exists["id"])
                )
            continue

        conn.execute(
            """INSERT INTO reports
               (road_id, title, description, delay_minutes, status, reported_at)
               VALUES (?, ?, ?, ?, 'Active', ?)""",
            (road["id"], item["title"], item["description"], item["delay"],
             datetime.now().strftime("%Y-%m-%d %H:%M"))
        )
        inserted += 1

    conn.commit()
    conn.close()
    print(f"Added {inserted} new sample checkpoint reports.")

def add_bagbaguin_bocaue_intersections():
    """
    Add the missing Bagbaguin / San Gabriel / Ciudad de Victoria locations.

    This is intentionally an intersections-only update. Road edges are not
    created here because reliable segment-by-segment distances have not yet
    been verified. Existing intersections, roads, and reports are preserved.
    Safe to run repeatedly.
    """

    new_locations = {
        "Philippine Arena / Ciudad de Victoria":
            "Philippine Arena and Ciudad de Victoria complex in Barangay Turo, Bocaue, Bulacan. This is a separate destination branch, not the same node as Bocaue Exit or Bocaue Town Proper.",
        "Ciudad de Victoria Interchange":
            "Road junction serving the Ciudad de Victoria and Philippine Arena access road, connecting toward the Santa Maria Bypass corridor. Exact junction pin should be checked against the final map alignment.",
        "Santo Tomas":
            "Barangay Santo Tomas, Santa Maria, Bulacan, along the Santa Maria Bypass corridor toward Bagbaguin.",
        "Bagbaguin":
            "Barangay Bagbaguin, Santa Maria, Bulacan, along the Santa Maria Bypass corridor.",
        "San Gabriel":
            "Barangay San Gabriel, Santa Maria, Bulacan, along the bypass corridor connecting Bagbaguin toward the town proper.",
    }

    conn = get_connection()
    inserted = 0
    for name, description in new_locations.items():
        cursor = conn.execute(
            "INSERT OR IGNORE INTO intersections (name, description) VALUES (?, ?)",
            (name, description)
        )
        if cursor.rowcount == 1:
            inserted += 1
        else:
            # Fill only empty/default descriptions; preserve user-edited text.
            conn.execute(
                """
                UPDATE intersections
                SET description = ?
                WHERE lower(name) = lower(?)
                  AND (description IS NULL OR trim(description) = ''
                       OR description = 'Simulated location')
                """,
                (description, name)
            )

    conn.commit()
    conn.close()
    print(f"Bagbaguin / Bocaue branch locations ready ({inserted} new intersections).")


def add_santa_maria_roads():
    """
    Add the existing Santa Maria road network and the new
    Bulac-Catmon-San Jose Patag route.

    Newly researched distances are provisional route estimates.
    Replace them if more accurate local measurements become available.
    """

    roads = [
                # ==========================================
        # PULONG BUHANGIN MAIN ROUTE
        # ==========================================
        ("Garden Village", "Tierra De Santa Maria", 0.5),
        ("Tierra De Santa Maria", "Cityland", 0.6),
        ("Cityland", "Gulod", 0.7),
        ("Gulod", "PUP Santa Maria Gate", 0.5),
        ("PUP Santa Maria Gate", "Pulong Buhangin Junction", 0.8),
        ("Pulong Buhangin Junction", "Balasing", 3.09),
        ("Balasing", "KM38 Road Bypass Junction", 1.2),
        ("KM38 Road Bypass Junction", "Camella KM37 Bypass Junction", 0.4),
        ("Camella KM37 Bypass Junction", "KM 37", 0.2),
        ("KM 37", "Caypombo", 3.5),
        ("Caypombo", "Guyong", 5.5),
        ("Guyong", "Santa Maria Town Proper", 2.6),

        #Route ng mga magagaling pakshet
        ("Gulod", "Balasing", 3.2),

        # ==========================================
        # CAYPOMBO - MAG-ASAWANG SAPA
        # ==========================================
        ("Caypombo", "Mag-asawang Sapa", 4.16),
        ("Mag-asawang Sapa", "Guyong", 2.0),

        # ==========================================
        # CATMON - BULAC ROUTE
        # ==========================================
        ("Balasing", "Catmon", 3.0),
        ("Catmon", "7/11 Intersection", 2.0), #placeholder muna huhu, not yet accurate
        ("Kanto Pa-Linawan", "Bulac Chapel", 0.75),
        ("Bulac Chapel", "Pamahalaang Barangay Bulac", 0.77),
        ("Pamahalaang Barangay Bulac", "Kanto Kaylawig", 0.49),
        ("Kanto Kaylawig", "Ramcar", 2.83),
        ("Ramcar", "Binayuyo", 2.52),
        ("Binayuyo", "Catmon - Simbahang Malaki", 1.18),
        ("Catmon - Simbahang Malaki", "7/11 Intersection", 0.89),
        ("7/11 Intersection", "Pagsibol Village", 1.82),
        ("Pagsibol Village", "Sapporo Intersection", 3.75),
        ("Sapporo Intersection", "Catmon Bridge", 0.50),

        # ==========================================
        # SAN JOSE PATAG LANDMARKS
        # ==========================================
        ("Catmon Bridge", "San Jose Patag", 1.19),
        ("San Jose Patag", "Dr. Cabuco Hospital", 0.37),
        ("Dr. Cabuco Hospital", "Burgundy Homes", 0.57),
        ("Burgundy Homes", "Santa Maria Town Proper", 2.5),
    ]

    for start_name, end_name, distance_km in roads:
        add_road_if_missing(
            start_name,
            end_name,
            distance_km,
            one_way=0
        )

    print("Santa Maria road network added or already exists.")


def update_intersection_descriptions():
    """Update descriptions of all sample intersections."""

    descriptions = {
        # ==========================================
        # EXISTING MAIN NETWORK
        # ==========================================
        "PUP Santa Maria Gate":
            "PUP Sta. Maria campus entrance at Km 38, Sitio Gulod, Brgy. Pulong Buhangin.",

        "Pulong Buhangin Junction":
            "Road junction in Brgy. Pulong Buhangin, near the Norzagaray-Santa Maria road network.",

        "Santa Maria Town Proper":
            "Santa Maria town center in Poblacion, with municipal offices, shops, and commercial activity.",

        "Balagtas Crossing":
            "Road crossing and local junction in Balagtas, Bulacan.",

        "Bocaue Exit":
            "NLEX Bocaue Exit area, providing highway access to Bocaue and nearby local roads.",

        "Bocaue Town Proper":
            "Bocaue town center, with local businesses and municipal services.",

        "Marilao Interchange":
            "Highway interchange area connecting traffic to Marilao and nearby local roads.",

        "Meycauayan Terminal":
            "Transport terminal area in Meycauayan; exact terminal name is not specified in this project.",

        "Garden Village":
            "Residential subdivision in Pulong Buhangin. Garden Village Multipurpose Hall is a local landmark.",

        "Tierra De Santa Maria":
            "Residential subdivision in Pulong Buhangin with internal streets and housing blocks.",

        "Cityland":
            "Cityland Subdivision in Pulong Buhangin. The Pulong Buhangin Barangay Hall is listed on Cityland Street.",

        "Gulod":
            "Sitio Gulod in Brgy. Pulong Buhangin, where the PUP Sta. Maria campus is located.",

        "KM 37":
            "Km 37 marker along Norzagaray-Santa Maria Road in Pulong Buhangin.",

        "Caypombo":
            "Brgy. Caypombo, a residential and local-road area in Santa Maria.",

        "Guyong":
            "Brgy. Guyong, served by Norzagaray-Santa Maria Road and local barangay roads.",

        "Camella KM37 Bypass Junction":
            "Project road node near the Camella KM 37 area. Exact bypass entrance needs map-pin verification.",

        "KM38 Road Bypass Junction":
            "Project road node near the Km 38 and PUP Sta. Maria area. Exact bypass alignment needs verification.",

        "Balasing":
            "Brgy. Balasing, connected by Balasing-San Jose Road and the Pulong Buhangin-Balasing-Catmon road corridor.",

        "Catmon":
            "Brgy. Catmon, along the Santa Maria-San Jose via Catmon road corridor.",

        "San Jose Patag":
            "Brgy. San Jose Patag, along the Santa Maria-San Jose road corridor.",

        "Mag-asawang Sapa":
            "Brgy. Mag-asawang Sapa, connected to the Caypombo-Mag-asawang Sapa road corridor.",

        # ==========================================
        # NEW BULAC - CATMON - SAN JOSE PATAG NODES
        # ==========================================
        "Kanto Pa-Linawan":
            "Local road junction along the route toward Linawan, known in the area for frequent checkpoint activity.",

        "Bulac Chapel":
            "Chapel landmark along the local road in Barangay Bulac, Santa Maria, Bulacan.",

        "Pamahalaang Barangay Bulac":
            "Barangay government center of Barangay Bulac, Santa Maria, Bulacan.",

        "Kanto Kaylawig":
            "Local road junction serving the Kaylawig area.",

        "Ramcar":
            "Local road landmark in the Catmon area.",

        "Binayuyo":
            "Local area and road landmark in Catmon.",

        "Catmon - Simbahang Malaki":
            "Church landmark and nearby road junction in Catmon.",

        "Pagsibol Village":
            "Residential community in the Catmon area.",

        "Sapporo Intersection":
            "Local road junction near the Sapporo landmark.",

        "Catmon Bridge":
            "Bridge landmark along the Catmon-San Jose Patag road corridor.",

        "Dr. Cabuco Hospital":
            "Hospital landmark in Barangay San Jose Patag, Santa Maria, Bulacan.",

        "Burgundy Homes":
            "Residential subdivision in Barangay San Jose Patag, Santa Maria, Bulacan.",

        "Dulong Bayan":
            "Local area and road landmark in the San Jose Patag vicinity.",
    }

    for name, description in descriptions.items():
        run_change(
            """
            UPDATE intersections
            SET description = ?
            WHERE name = ?
              AND (description IS NULL OR trim(description) = ''
                   OR description = 'Simulated location')
            """,
            (description, name)
        )

    print("Intersection descriptions updated.")
