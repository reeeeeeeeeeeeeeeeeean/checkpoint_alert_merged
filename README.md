# Checkpoint Alert

A Flask web app (CMPE 201 – Data Structures and Algorithms final project) that manages a
simulated road network and checkpoint reports, and finds the fastest route between two
intersections.

> **Progress: Stage 1 of the approved plan.** The README is updated at the end of every stage.
> Only the items marked ✅ below actually work today.

## What works now

| Feature / data structure | Status |
|---|---|
| Initialize / Add / Edit / Delete (with confirmation) for intersections, roads, checkpoint reports | ✅ |
| Graph (adjacency list) of the road network – `road_graph.py` | ✅ |
| Heap / Priority Queue (hand-written min-heap) – `priority_queue.py` | ✅ Stage 1 |
| Dijkstra's greedy algorithm – fastest route, includes checkpoint delays – `road_graph.py` | ✅ Stage 1 |
| Singly linked list of reports per road – `linked_list.py` | ✅ (original project) |
| Map, Set, Queue, Stack, Doubly Linked List, Recursion, avoid-checkpoints, step-by-step directions, one-tap report, auto-expiration, undo | ⏳ Not yet implemented – coming in later stages |

## Install and run on Windows (VS Code)

1. Install Python 3.10 or newer from https://www.python.org/downloads/
   (tick **"Add python.exe to PATH"** in the installer).
2. Unzip the project and open the folder in VS Code (**File → Open Folder…**).
3. Open a terminal in VS Code (**Terminal → New Terminal**). If it is PowerShell, run this once
   if scripts are blocked: `Set-ExecutionPolicy -Scope Process Bypass`
4. Create and activate a virtual environment:
   ```
   python -m venv venv
   venv\Scripts\activate
   ```
5. Install the requirements:
   ```
   pip install -r requirements.txt
   ```
6. Start the app:
   ```
   python app.py
   ```
7. Open http://127.0.0.1:5000 in your browser. Press `Ctrl+C` in the terminal to stop.

The first start uses the included `checkpoint_alert.db`. To get a fresh demo network at any
time, click **Load sample data** on the Dashboard.

## Run the automated tests

```
python -m unittest discover -s tests -v
```

The tests use a temporary database, so they never change `checkpoint_alert.db`.

## Files

| File | Purpose |
|---|---|
| `app.py` | Flask routes; keeps SQLite and the in-memory structures in step |
| `database.py` | All SQLite code |
| `road_graph.py` | Graph, BFS, and Dijkstra's algorithm |
| `priority_queue.py` | Hand-written MinHeap used by Dijkstra |
| `linked_list.py` | Singly linked list of checkpoint reports |
| `templates/`, `static/` | Pages and styling |
| `tests/` | Automated tests |

## How the fastest route is calculated (Stage 1)

* Each road (edge) costs **minutes** = `distance_km ÷ 30 km/h × 60` + the delay of every
  **Active** checkpoint report on that road. (30 km/h is an assumed speed, set by
  `AVERAGE_SPEED_KMH` in `app.py`.)
* `RoadGraph.fastest_route()` runs Dijkstra: it repeatedly takes the cheapest unfinished
  intersection out of the **MinHeap**, tries to improve each neighbour, and stops when the
  destination is taken out of the heap.
* Cleared reports are ignored. One-way roads are respected.
