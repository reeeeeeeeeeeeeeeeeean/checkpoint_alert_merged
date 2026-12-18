"""
app.py - Flask routes for CHECKPOINT ALERT.

Two copies of the data are kept in step:
  1. SQLite (database.py)   -> saved on disk, survives restarts
  2. In-memory structures   -> RoadGraph (road_graph.py) and one ReportList per road (linked_list.py)

Route assistance uses Dijkstra's algorithm (road_graph.py) with a MinHeap (priority_queue.py).

Every Add / Edit / Delete changes BOTH. On startup, initialize_structures()
rebuilds the structures from the database.
"""
import math
from datetime import datetime

from flask import Flask, render_template, request, redirect, url_for, flash

import database
from linked_list import ReportList
from road_graph import RoadGraph

app = Flask(__name__)
app.secret_key = "checkpoint-alert-school-project"

STATUS_CHOICES = ["Active", "Cleared"]

REPORT_TITLE_CHOICES = [
    "Heavy Traffic",
    "Slow Traffic",
    "Traffic Buildup",
    "Accident",
    "Road Obstruction",
    "Road Hazard",
    "Road Repair",
    "Road Closure",
    "Lane Restriction",
    "Checkpoint",
    "Traffic Enforcement",
    "Emergency Response",
    "Flooding",
    "Poor Visibility",
    "Fallen Tree",
    "Other"
]
AVERAGE_SPEED_KMH = 30        # assumed driving speed, used to turn kilometres into minutes

graph = RoadGraph()
reports_by_road = {}          # road_id -> ReportList
active_report_keys = set()    # unique keys for Active checkpoint reports

def make_report_key(road_id, title):
    """Create a consistent key using the road ID and report title."""
    normalized_title = " ".join(title.split()).casefold()
    return (road_id, normalized_title)


def rebuild_active_report_keys():
    """Rebuild the Set from current linked lists to keep it synchronized."""
    active_report_keys.clear()
    for report_list in reports_by_road.values():
        for report in report_list.to_list():
            if report["status"] == "Active":
                active_report_keys.add(
                    make_report_key(report["road_id"], report["title"])
                )


def active_report_key_is_used(key, exclude_report_id=None):
    """
    Use Set membership, then identify whether another Active report owns key.
    The linked-list check also handles duplicate records already in old data.
    """
    if key not in active_report_keys:
        return False

    for report_list in reports_by_road.values():
        for report in report_list.to_list():
            if report["status"] != "Active":
                continue
            if exclude_report_id is not None and report["id"] == exclude_report_id:
                continue
            if make_report_key(report["road_id"], report["title"]) == key:
                return True
    return False


# =============== INITIALIZE ===============
def initialize_structures():
    """Build the graph, linked lists, and active report Set from the database."""
    global graph, reports_by_road, active_report_keys

    graph = RoadGraph()
    reports_by_road = {}
    active_report_keys = set()
    for row in database.get_intersections():
        graph.add_intersection(row["id"])
    for row in database.get_roads():
        graph.add_road(row["id"], row["start_id"], row["end_id"], bool(row["one_way"]),
                       row["distance_km"])
        reports_by_road[row["id"]] = ReportList()
    for row in database.get_reports():
        reports_by_road[row["road_id"]].insert(dict(row))

        if row["status"] == "Active":
            key = make_report_key(row["road_id"], row["title"])
            active_report_keys.add(key)


database.init_db()
initialize_structures()


# =============== helpers ===============
def road_label(road):
    arrow = "→" if road["one_way"] else "↔"
    return f"{road['start_name']} {arrow} {road['end_name']}"


def all_reports():
    """Collect every report from every linked list (newest first)."""
    result = []

    for road in database.get_roads():
        road_reports = reports_by_road.get(road["id"])

        if road_reports is not None:
            for report in road_reports.to_list():
                item = dict(report)
                item["road_label"] = road_label(road)
                result.append(item)

    result.sort(key=lambda r: r["id"], reverse=True)
    return result


def read_road_form(ignore_id=0):
    """Read and check the road form. Returns (values, error_message)."""
    try:
        start_id = int(request.form.get("start_id", ""))
        end_id = int(request.form.get("end_id", ""))
        distance = float(request.form.get("distance_km", ""))
    except ValueError:
        return None, "Choose both intersections and enter the distance as a number."
    if database.get_intersection(start_id) is None or database.get_intersection(end_id) is None:
        return None, "Choose intersections from the list."
    if start_id == end_id:
        return None, "A road must connect two different intersections."
    if not math.isfinite(distance) or distance <= 0:
        return None, "Distance must be a number greater than 0."
    if database.road_exists(start_id, end_id, ignore_id):
        return None, "A road between these two intersections already exists."
    one_way = 1 if request.form.get("one_way") else 0
    return {"start_id": start_id, "end_id": end_id, "distance": round(distance, 2),
            "one_way": one_way}, None


def read_report_form():
    """Read and check the checkpoint report form. Returns (values, error_message)."""
    try:
        road_id = int(request.form.get("road_id", ""))
        delay = int(request.form.get("delay_minutes", "0") or 0)
    except ValueError:
        return None, "Choose a road and enter the delay as a whole number."
    title = request.form.get("title", "").strip()
    description = request.form.get("description", "").strip()
    status = request.form.get("status", "")
    if road_id not in reports_by_road:
        return None, "Choose a road from the list."
    if title not in REPORT_TITLE_CHOICES:
        return None, "Please select a valid report title."
    if not description:
        return None, "Description is required."
    if len(description) > 200:
        return None, "Description must be 200 characters or fewer."
    if delay < 0 or delay > 600:
        return None, "Delay must be between 0 and 600 minutes."
    if status not in STATUS_CHOICES:
        return None, "Choose a valid status."
    return {"road_id": road_id, "title": title, "description": description,
            "delay": delay, "status": status}, None


# =============== DASHBOARD ===============
@app.route("/")
def dashboard():
    reports = all_reports()
    active = [r for r in reports if r["status"] == "Active"]
    return render_template(
        "dashboard.html",
        intersection_total=len(graph.adjacency),
        road_total=len(reports_by_road),
        report_total=sum(lst.count() for lst in reports_by_road.values()),   # uses ReportList.count()
        active_total=len(active),
        active_reports=active[:6])

# =============== ABOUT AND TEAM PAGES ===============
@app.route("/about")
def about_page():
    return render_template("about.html")


@app.route("/team")
def team_page():
    return render_template("team.html")

@app.route("/how-it-works")
def how_it_works_page():
    return render_template("how_it_works.html")


@app.route("/safety")
def safety_page():
    return render_template("safety.html")


@app.route("/project-info")
def project_info_page():
    return render_template("project_info.html")


@app.route("/contact")
def contact_page():
    return render_template("contact.html")

@app.route("/load-sample", methods=["POST"])
def load_sample():
    database.load_sample_data()
    initialize_structures()
    flash("Sample road network and four demonstration reports integrated. Existing reports and custom data were preserved.", "success")
    return redirect(url_for("dashboard"))


# =============== ROADS AND INTERSECTIONS ===============
@app.route("/roads")
def roads_page():
    roads = database.get_roads()
    return render_template("roads.html", intersections=database.get_intersections(),
                           roads=roads, labels={r["id"]: road_label(r) for r in roads})


@app.route("/intersections/add", methods=["POST"])
def add_intersection():
    name = request.form.get("name", "").strip()
    description = request.form.get("description", "").strip()
    if not name:
        flash("Intersection name is required.", "error")
    elif len(name) > 80:
        flash("Intersection name must be 80 characters or fewer.", "error")
    elif database.intersection_name_exists(name):
        flash("An intersection with that name already exists.", "error")
    else:
        new_id = database.add_intersection(name, description)
        graph.add_intersection(new_id)
        flash(f"Intersection '{name}' added.", "success")
    return redirect(url_for("roads_page"))


@app.route("/intersections/<int:intersection_id>/edit", methods=["GET", "POST"])
def edit_intersection(intersection_id):
    intersection = database.get_intersection(intersection_id)
    if intersection is None:
        flash("That intersection no longer exists.", "error")
        return redirect(url_for("roads_page"))
    if request.method == "POST":
        name = request.form.get("name", "").strip()
        description = request.form.get("description", "").strip()
        if not name:
            flash("Intersection name is required.", "error")
        elif len(name) > 80:
            flash("Intersection name must be 80 characters or fewer.", "error")
        elif database.intersection_name_exists(name, intersection_id):
            flash("Another intersection already uses that name.", "error")
        else:
            database.update_intersection(intersection_id, name, description)
            flash("Intersection updated.", "success")
            return redirect(url_for("roads_page"))
    return render_template("edit_intersection.html", intersection=intersection)


@app.route("/intersections/<int:intersection_id>/delete", methods=["POST"])
def delete_intersection(intersection_id):
    if database.get_intersection(intersection_id) is None:
        flash("That intersection no longer exists.", "error")
    elif database.count_roads_at_intersection(intersection_id) > 0:
        flash("Cannot delete: roads still connect to this intersection. Delete those roads first.", "error")
    else:
        database.delete_intersection(intersection_id)
        graph.remove_intersection(intersection_id)
        flash("Intersection deleted.", "success")
    return redirect(url_for("roads_page"))


@app.route("/roads/add", methods=["POST"])
def add_road():
    values, error = read_road_form()
    if error:
        flash(error, "error")
    else:
        new_id = database.add_road(values["start_id"], values["end_id"], values["distance"], values["one_way"])
        graph.add_road(new_id, values["start_id"], values["end_id"], bool(values["one_way"]),
                       values["distance"])
        reports_by_road[new_id] = ReportList()
        flash("Road added.", "success")
    return redirect(url_for("roads_page"))


@app.route("/roads/<int:road_id>/edit", methods=["GET", "POST"])
def edit_road(road_id):
    road = database.get_road(road_id)
    if road is None:
        flash("That road no longer exists.", "error")
        return redirect(url_for("roads_page"))
    if request.method == "POST":
        values, error = read_road_form(ignore_id=road_id)
        if error:
            flash(error, "error")
        else:
            database.update_road(road_id, values["start_id"], values["end_id"],
                                 values["distance"], values["one_way"])
            graph.remove_road(road_id)                       # take the old edge out ...
            graph.add_road(road_id, values["start_id"], values["end_id"],
                           bool(values["one_way"]), values["distance"])   # ... and put the new one in
            flash("Road updated.", "success")
            return redirect(url_for("roads_page"))
    return render_template("edit_road.html", road=road, intersections=database.get_intersections())


@app.route("/roads/<int:road_id>/delete", methods=["POST"])
def delete_road(road_id):
    if database.get_road(road_id) is None:
        flash("That road no longer exists.", "error")
    else:
        database.delete_road(road_id)
        graph.remove_road(road_id)
        reports_by_road.pop(road_id, None)       # its whole linked list goes away
        rebuild_active_report_keys()
        flash("Road and its checkpoint reports deleted.", "success")
    return redirect(url_for("roads_page"))


# =============== CHECKPOINT REPORTS ===============
@app.route("/checkpoints")
def checkpoints_page():
    roads = database.get_roads()
    return render_template(
        "checkpoints.html",
        reports=all_reports(),
        roads=roads,
        labels={r["id"]: road_label(r) for r in roads},
        statuses=STATUS_CHOICES,
        report_titles=REPORT_TITLE_CHOICES,
    )


@app.route("/checkpoints/add", methods=["POST"])
def add_checkpoint():
    values, error = read_report_form()
    if error:
        flash(error, "error")
    else:
        key = make_report_key(values["road_id"], values["title"])
        if values["status"] == "Active" and active_report_key_is_used(key):
            flash(
                "An Active report with this title already exists on this road.",
                "error",
            )
        else:
            when = datetime.now().strftime("%Y-%m-%d %H:%M")
            new_id = database.add_report(
                values["road_id"], values["title"], values["description"],
                values["delay"], values["status"], when
            )
            reports_by_road[values["road_id"]].insert({
                "id": new_id, "road_id": values["road_id"],
                "title": values["title"], "description": values["description"],
                "delay_minutes": values["delay"], "status": values["status"],
                "reported_at": when,
            })
            rebuild_active_report_keys()
            flash("Checkpoint report added.", "success")
    return redirect(url_for("checkpoints_page"))

@app.route("/checkpoints/<int:report_id>/edit", methods=["GET", "POST"])
def edit_checkpoint(report_id):
    report = database.get_report(report_id)
    if report is None:
        flash("woah! that doesn't exist no moreeee", "error")
        return redirect(url_for("checkpoints_page"))
    if request.method == "POST":
        values, error = read_report_form()
        if error:
            flash(error, "error")
        else:
            new_key = make_report_key(values["road_id"], values["title"])
            if (
                values["status"] == "Active"
                and active_report_key_is_used(new_key, exclude_report_id=report_id)
            ):
                flash(
                    "An Active report with this title already exists on this road.",
                    "error",
                )
            else:
                database.update_report(
                    report_id, values["road_id"], values["title"],
                    values["description"], values["delay"], values["status"]
                )

                # Replace the linked-list entry so every edited field, including
                # the new title, is synchronized in memory as well as in SQLite.
                reports_by_road[report["road_id"]].delete(report_id)
                reports_by_road[values["road_id"]].insert({
                    "id": report_id, "road_id": values["road_id"],
                    "title": values["title"], "description": values["description"],
                    "delay_minutes": values["delay"], "status": values["status"],
                    "reported_at": report["reported_at"],
                })
                rebuild_active_report_keys()
                flash("Checkpoint report updated.", "success")
                return redirect(url_for("checkpoints_page"))
    roads = database.get_roads()
    return render_template(
        "edit_checkpoint.html", report=report, roads=roads,
        labels={r["id"]: road_label(r) for r in roads},
        statuses=STATUS_CHOICES,
        report_titles=REPORT_TITLE_CHOICES,
    )

@app.route("/checkpoints/<int:report_id>/delete", methods=["POST"])
def delete_checkpoint(report_id):
    report = database.get_report(report_id)
    if report is None:
        flash("That report no longer exists.", "error")
    else:
        database.delete_report(report_id)
        reports_by_road[report["road_id"]].delete(report_id)
        rebuild_active_report_keys()
        flash("Checkpoint report deleted.", "success")
    return redirect(url_for("checkpoints_page"))


# =============== ROUTE ASSISTANCE ===============
def active_delay_by_road():
    """For every road, add up the delay of its ACTIVE checkpoint reports (road_id -> minutes)."""
    delays = {}
    for road_id, report_list in reports_by_road.items():
        delays[road_id] = sum(r["delay_minutes"] for r in report_list.to_list()
                              if r["status"] == "Active")
    return delays


@app.route("/route")
def route_page():
    intersections = database.get_intersections()
    start_id = request.args.get("start_id", type=int)
    end_id = request.args.get("end_id", type=int)
    message, steps = None, None
    total_km = drive_minutes = delay_minutes = total_minutes = 0

    if start_id and end_id:
        if start_id == end_id:
            message = "Start and destination are the same place. Choose two different intersections."
        else:
            delays = active_delay_by_road()
            # Dijkstra + MinHeap: the route with the smallest travel time + checkpoint delay
            found = graph.fastest_route(start_id, end_id, AVERAGE_SPEED_KMH, delays)
            if found is None:
                message = "No route found between these two intersections."
            else:
                nodes, road_ids = found["nodes"], found["roads"]
                names = {i["id"]: i["name"] for i in intersections}
                roads = {r["id"]: r for r in database.get_roads()}
                steps = []
                for index, road_id in enumerate(road_ids):
                    active = [r for r in reports_by_road[road_id].to_list() if r["status"] == "Active"]
                    km = roads[road_id]["distance_km"]
                    drive = km / AVERAGE_SPEED_KMH * 60
                    total_km += km
                    drive_minutes += drive
                    delay_minutes += delays[road_id]
                    steps.append({"from": names[nodes[index]], "to": names[nodes[index + 1]],
                                  "km": km, "drive": round(drive, 1), "checkpoints": active})
                total_minutes = drive_minutes + delay_minutes
    return render_template("route.html", intersections=intersections, start_id=start_id,
                           end_id=end_id, message=message, steps=steps, speed=AVERAGE_SPEED_KMH,
                           total_km=round(total_km, 2), drive_minutes=round(drive_minutes, 1),
                           delay_minutes=delay_minutes, total_minutes=round(total_minutes, 1))


if __name__ == "__main__":
    app.run(debug=True)
