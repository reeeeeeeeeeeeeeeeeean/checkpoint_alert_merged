
"""database.py - everything that talks to SQLite lives here."""
import os
import sqlite3
from datetime import datetime

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checkpoint_alert.db")


def get_connection():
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

    # Safely upgrade an existing database without deleting its saved reports.
    report_columns = {
        row["name"] for row in conn.execute("PRAGMA table_info(reports)").fetchall()
    }
    if "title" not in report_columns:
        conn.execute(
            "ALTER TABLE reports ADD COLUMN title TEXT NOT NULL DEFAULT 'Checkpoint'"
        )

    conn.commit()
    conn.close()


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

def load_sample_data():
    """
    Reset the database, rebuild the complete sample road network,
    and insert simulated checkpoint reports for demonstration.
    """

    conn = get_connection()

    # Clear old records before rebuilding the sample database.
    conn.execute("DELETE FROM reports")
    conn.execute("DELETE FROM roads")
    conn.execute("DELETE FROM intersections")
    conn.execute("DELETE FROM sqlite_sequence")

    ids = {}

    # Original sample intersections.
    names = [
        "PUP Santa Maria Gate",
        "Pulong Buhangin Junction",
        "Santa Maria Town Proper",
        "Balagtas Crossing",
        "Bocaue Exit",
        "Bocaue Town Proper",
        "Marilao Interchange",
        "Meycauayan Terminal"
    ]

    for name in names:
        ids[name] = conn.execute(
            "INSERT INTO intersections (name, description) VALUES (?, ?)",
            (name, "Simulated location")
        ).lastrowid

    # Original sample roads.
    # Removed the incorrect direct Pulong Buhangin-Santa Maria connection.
    roads = []

    for start, end, km, one_way in roads:
        conn.execute(
            """
            INSERT INTO roads (start_id, end_id, distance_km, one_way)
            VALUES (?, ?, ?, ?)
            """,
            (ids[start], ids[end], km, one_way)
        )

    conn.commit()
    conn.close()

    # Rebuild the expanded Santa Maria road network.
    add_santa_maria_roads()
    update_intersection_descriptions()

    # Each report is attached to a road using its intersection names.
    sample_reports = [
        (
            "PUP Santa Maria Gate",
            "Pulong Buhangin Junction",
            "SIMULATED DEMO: Temporary checkpoint report for testing.",
            10,
            "Active"
        ),
        (
            "Pulong Buhangin Junction",
            "KM 37",
            "SIMULATED DEMO: Traffic inspection report, moderate delay.",
            15,
            "Active"
        ),
        (
            "KM 37",
            "Caypombo",
            "SIMULATED DEMO: Road monitoring report for route testing.",
            5,
            "Active"
        ),
        (
            "Caypombo",
            "Guyong",
            "SIMULATED DEMO: Checkpoint report with estimated traffic delay.",
            12,
            "Active"
        ),
        (
            "Guyong",
            "Santa Maria Town Proper",
            "SIMULATED DEMO: Temporary traffic monitoring report.",
            8,
            "Active"
        ),
        (
            "Catmon",
            "Pamahalaang Barangay Bulac",
            "SIMULATED DEMO: Checkpoint activity report for testing.",
            10,
            "Active"
        ),
        (
            "Bulac Chapel",
            "Pamahalaang Barangay Bulac",
            "SIMULATED DEMO: Inspection report, traffic moving slowly.",
            15,
            "Active"
        ),
        (
            "Pamahalaang Barangay Bulac",
            "Kanto Kaylawig",
            "SIMULATED DEMO: Temporary road monitoring report.",
            5,
            "Active"
        ),
        (
            "Kanto Kaylawig",
            "Ramcar",
            "SIMULATED DEMO: Checkpoint report with moderate delay.",
            20,
            "Active"
        ),
        (
            "Ramcar",
            "Binayuyo",
            "SIMULATED DEMO: Traffic inspection report for demonstration.",
            10,
            "Active"
        ),
        (
            "Catmon Bridge",
            "San Jose Patag",
            "SIMULATED DEMO: Temporary checkpoint report.",
            15,
            "Active"
        ),
        (
            "San Jose Patag",
            "Dr. Cabuco Hospital",
            "SIMULATED DEMO: Road monitoring report for testing.",
            5,
            "Active"
        ),
        (
            "Dr. Cabuco Hospital",
            "Burgundy Homes",
            "SIMULATED DEMO: Previous checkpoint report, now cleared.",
            0,
            "Cleared"
        ),
        (
            "Balasing",
            "San Jose Patag",
            "SIMULATED DEMO: Previous traffic inspection, now cleared.",
            0,
            "Cleared"
        )
    ]

    conn = get_connection()
    reported_at = datetime.now().strftime("%Y-%m-%d %H:%M")

    inserted_count = 0

    for start_name, end_name, description, delay, status in sample_reports:

        road = conn.execute(
            """
            SELECT r.id
            FROM roads r
            JOIN intersections s ON r.start_id = s.id
            JOIN intersections e ON r.end_id = e.id
            WHERE
                (s.name = ? AND e.name = ?)
                OR
                (s.name = ? AND e.name = ?)
            LIMIT 1
            """,
            (start_name, end_name, end_name, start_name)
        ).fetchone()

        if road is None:
            print(
                f"WARNING: Sample report road not found: "
                f"{start_name} - {end_name}"
            )
            continue

        conn.execute(
            """
            INSERT INTO reports
            (road_id, description, delay_minutes, status, reported_at)
            VALUES (?, ?, ?, ?, ?)
            """,
            (
                road["id"],
                description,
                delay,
                status,
                reported_at
            )
        )

        inserted_count += 1

    conn.commit()
    conn.close()

    print("Complete Santa Maria sample road network rebuilt.")
    print(f"{inserted_count} simulated checkpoint reports inserted.")
    print("Sample checkpoint reports include Active and Cleared statuses.")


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
            "UPDATE intersections SET description = ? WHERE name = ?",
            (description, name)
        )

    print("Intersection descriptions updated.")
