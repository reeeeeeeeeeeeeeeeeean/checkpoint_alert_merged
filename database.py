"""database.py - everything that talks to SQLite lives here."""
import os
import sqlite3

DB_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "checkpoint_alert.db")


def get_connection():
    conn = sqlite3.connect(DB_FILE)
    conn.row_factory = sqlite3.Row            # lets us use row["name"]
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
            description TEXT NOT NULL,
            delay_minutes INTEGER NOT NULL DEFAULT 0,
            status TEXT NOT NULL DEFAULT 'Active',
            reported_at TEXT NOT NULL
        );
    """)
    conn.commit()
    conn.close()


# ---------------- intersections ----------------
def get_intersections():
    return run_query("SELECT * FROM intersections ORDER BY id")


def get_intersection(intersection_id):
    rows = run_query("SELECT * FROM intersections WHERE id = ?", (intersection_id,))
    return rows[0] if rows else None


def intersection_name_exists(name, ignore_id=0):
    rows = run_query("SELECT id FROM intersections WHERE lower(name) = lower(?) AND id != ?",
                     (name, ignore_id))
    return len(rows) > 0


def add_intersection(name, description):
    return run_change("INSERT INTO intersections (name, description) VALUES (?, ?)",
                      (name, description))


def update_intersection(intersection_id, name, description):
    run_change("UPDATE intersections SET name = ?, description = ? WHERE id = ?",
               (name, description, intersection_id))


def count_roads_at_intersection(intersection_id):
    rows = run_query("SELECT COUNT(*) AS total FROM roads WHERE start_id = ? OR end_id = ?",
                     (intersection_id, intersection_id))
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
    return run_change("INSERT INTO roads (start_id, end_id, distance_km, one_way) VALUES (?, ?, ?, ?)",
                      (start_id, end_id, distance_km, one_way))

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
    run_change("UPDATE roads SET start_id = ?, end_id = ?, distance_km = ?, one_way = ? WHERE id = ?",
               (start_id, end_id, distance_km, one_way, road_id))


def delete_road(road_id):
    run_change("DELETE FROM roads WHERE id = ?", (road_id,))   # its reports are deleted too


# ---------------- checkpoint reports ----------------
def get_reports():
    return run_query("SELECT * FROM reports ORDER BY id")


def get_report(report_id):
    rows = run_query("SELECT * FROM reports WHERE id = ?", (report_id,))
    return rows[0] if rows else None


def add_report(road_id, description, delay_minutes, status, reported_at):
    return run_change("""INSERT INTO reports (road_id, description, delay_minutes, status, reported_at)
                         VALUES (?, ?, ?, ?, ?)""",
                      (road_id, description, delay_minutes, status, reported_at))


def update_report(report_id, road_id, description, delay_minutes, status):
    run_change("""UPDATE reports SET road_id = ?, description = ?, delay_minutes = ?, status = ?
                  WHERE id = ?""", (road_id, description, delay_minutes, status, report_id))


def delete_report(report_id):
    run_change("DELETE FROM reports WHERE id = ?", (report_id,))


# ---------------- sample data ----------------
def load_sample_data():
    """Erase everything and fill the database with a small simulated road network."""
    conn = get_connection()
    conn.execute("DELETE FROM reports")
    conn.execute("DELETE FROM roads")
    conn.execute("DELETE FROM intersections")
    conn.execute("DELETE FROM sqlite_sequence")        # ids start from 1 again
    ids = {}
    names = ["PUP Santa Maria Gate", "Pulong Buhangin Junction", "Santa Maria Town Proper",
             "Balagtas Crossing", "Bocaue Exit", "Bocaue Town Proper",
             "Marilao Interchange", "Meycauayan Terminal"]
    for name in names:
        ids[name] = conn.execute("INSERT INTO intersections (name, description) VALUES (?, ?)",
                                 (name, "Simulated location")).lastrowid
    # (from, to, distance in km, one_way)  - distances are made up for the simulation
    roads = [("PUP Santa Maria Gate", "Pulong Buhangin Junction", 0.8, 0),
             ("Pulong Buhangin Junction", "Santa Maria Town Proper", 2.5, 0),
             ("Santa Maria Town Proper", "Balagtas Crossing", 4.0, 0),
             ("Pulong Buhangin Junction", "Bocaue Exit", 5.5, 0),
             ("Bocaue Exit", "Bocaue Town Proper", 1.5, 0),
             ("Balagtas Crossing", "Bocaue Town Proper", 6.0, 0),
             ("Bocaue Exit", "Marilao Interchange", 4.5, 1),
             ("Bocaue Town Proper", "Marilao Interchange", 5.0, 0)]
    road_ids = []
    for start, end, km, one_way in roads:
        road_ids.append(conn.execute(
            "INSERT INTO roads (start_id, end_id, distance_km, one_way) VALUES (?, ?, ?, ?)",
            (ids[start], ids[end], km, one_way)).lastrowid)
    reports = [(3, "Police checkpoint, vehicles being inspected", 10, "Active", "2026-12-01 07:30"),
               (2, "Checkpoint removed after inspection", 0, "Cleared", "2026-11-30 18:00"),
               (6, "Inspection lane, traffic moving slowly", 15, "Active", "2026-12-01 08:10"),
               (0, "ID check near the campus gate", 5, "Active", "2026-12-01 06:45")]
    for index, desc, delay, status, when in reports:
        conn.execute("""INSERT INTO reports (road_id, description, delay_minutes, status, reported_at)
                        VALUES (?, ?, ?, ?, ?)""", (road_ids[index], desc, delay, status, when))
    conn.commit()
    conn.close()

    # add here expanded uhhh santa maria road network
    add_santa_maria_roads()
    update_intersection_descriptions()


def add_santa_maria_roads():
    """
    Add the Santa Maria road network without deleting existing roads.

    Distances marked ESTIMATED are provisional and should be
    replaced with verified driving distances later.
    """

    roads = [

        # MAIN ROUTE
        ("Garden Village", "Tierra De Santa Maria", 0.5),
        ("Tierra De Santa Maria", "Cityland", 0.6),
        ("Cityland", "Gulod", 0.7),
        ("Gulod", "PUP Santa Maria Gate", 0.5),

        # This connection already exists in your database.
        # The helper will skip it instead of duplicating it.
        ("PUP Santa Maria Gate", "Pulong Buhangin Junction", 0.8),

        ("Pulong Buhangin Junction", "KM 37", 1.2),
        ("KM 37", "Caypombo", 3.5),
        ("Caypombo", "Guyong", 5.5),
        ("Guyong", "Santa Maria Town Proper", 2.6),

        # BALASING SHORTCUT / BILUCAO BYPASS
        ("KM 37", "Camella KM37 Bypass Junction", 0.2),
        ("Camella KM37 Bypass Junction",
         "KM38 Road Bypass Junction", 0.4),
        ("KM38 Road Bypass Junction", "Balasing", 1.2),

        # BALASING - CATMON
        ("Balasing", "Catmon", 3.0),

        # CATMON - BULAC - PATAG
        ("Santa Maria Town Proper", "Catmon", 6.0),
        ("Catmon", "Bulac", 2.0),
        ("Bulac", "San Jose Patag", 4.25),

        # BALASING - SAN JOSE PATAG ROAD
        ("Balasing", "San Jose Patag", 3.5),

        # CAYPOMBO - MAG-ASAWANG SAPA
        ("Caypombo", "Mag-asawang Sapa", 4.16),
        ("Mag-asawang Sapa", "Guyong", 2.0),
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
    """Replace generic intersection descriptions with location details."""

    descriptions = {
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

        "Bulac":
            "Brgy. Bulac, with local roads connecting toward San Jose Patag and other Santa Maria barangays.",

        "San Jose Patag":
            "Brgy. San Jose Patag, along the Santa Maria-San Jose road corridor.",

        "Mag-asawang Sapa":
            "Brgy. Mag-asawang Sapa, connected to the Caypombo-Mag-asawang Sapa road corridor.",
    }

    for name, description in descriptions.items():
        run_change(
            "UPDATE intersections SET description = ? WHERE name = ?",
            (description, name)
        )

    print("Intersection descriptions updated.")
