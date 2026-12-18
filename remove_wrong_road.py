
import database

conn = database.get_connection()

print("Checking the road database...")

rows = conn.execute("""
    SELECT r.id
    FROM roads r
    JOIN intersections s ON r.start_id = s.id
    JOIN intersections e ON r.end_id = e.id
    WHERE
        (s.name = ? AND e.name = ?)
        OR
        (s.name = ? AND e.name = ?)
""", (
    "Pulong Buhangin Junction",
    "Santa Maria Town Proper",
    "Santa Maria Town Proper",
    "Pulong Buhangin Junction"
)).fetchall()

road_ids = [row["id"] for row in rows]

if not road_ids:
    print("No incorrect direct connection found.")
else:
    for road_id in road_ids:
        conn.execute(
            "DELETE FROM reports WHERE road_id = ?",
            (road_id,)
        )

        conn.execute(
            "DELETE FROM roads WHERE id = ?",
            (road_id,)
        )

    conn.commit()
    print(f"Successfully removed {len(road_ids)} incorrect road connection(s).")

conn.close()
print("Database check finished.")
