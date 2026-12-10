# Checkpoint Alert

**Checkpoint Alert** is a Flask-based web application for managing a simulated road network and checkpoint reports. It stores road and report information in SQLite, maintains in-memory data structures for the road network, and provides route assistance using road distances and active checkpoint delays.

This project was developed for **CMPE 201 – Data Structures and Algorithms**.

## Features

### Dashboard
- View the total number of intersections, roads, checkpoint reports, and active checkpoints.
- Review the latest active checkpoint reports.
- Load a sample road network for demonstration. **Loading sample data replaces the current intersections, roads, and reports in the database.**
- Display the Checkpoint Alert banner slideshow using the navigation dots.

### Roads and intersections
- View the registered intersections and roads.
- Add, edit, and delete intersections.
- Add, edit, and delete roads.
- Set roads as one-way or two-way and specify their distance in kilometers.
- Prevent deletion of an intersection while roads are still connected to it.

### Checkpoint reports
- Add, edit, and delete checkpoint reports.
- Associate each report with a road.
- Record a description, estimated delay in minutes, report date/time, and status (`Active` or `Cleared`).
- Validate report details, including the delay range and required description.
- Prevent duplicate active reports with the same road and description.

### Route assistance
- Select a starting intersection and destination.
- Calculate an estimated route time using road distance and active checkpoint delays.
- Respect one-way roads.
- Exclude delays from cleared checkpoint reports.
- Show a message when a route is unavailable.

## Technology

- **Python** – application logic
- **Flask** – web framework and routing
- **SQLite** – persistent data storage
- **HTML/Jinja** – page templates
- **CSS** – interface styling

## Data structures and algorithms

The project uses the following structures in its current implementation:

| File | Data structure / role |
|---|---|
| `road_graph.py` | Graph represented with an adjacency list; stores intersections and road connections. Includes breadth-first route search and the weighted fastest-route calculation used by Route Assistance. |
| `linked_list.py` | Singly linked list of checkpoint reports, maintained separately for each road. |
| `priority_queue.py` | Hand-built min-heap used by the weighted fastest-route calculation. |
| `database.py` | SQLite operations for intersections, roads, and checkpoint reports. |
| `app.py` | Flask routes, form validation, and synchronization between SQLite and in-memory structures. |

For the weighted fastest-route calculation, each road's estimated travel time is calculated as:

```text
travel time (minutes) = (distance in km / assumed speed in km/h) * 60
                         + active checkpoint delay (minutes)
```

The assumed speed is currently **30 km/h**, configured by `AVERAGE_SPEED_KMH` in `app.py`. The route calculation uses the weighted road costs and the current active checkpoint delays. This is an estimate for the simulated network, not live traffic information.

## Requirements

- Windows, macOS, or Linux
- Python **3.10 or newer**
- The packages listed in `requirements.txt` (currently Flask)

## Installation and setup (Windows / VS Code)

1. Install Python from [python.org](https://www.python.org/downloads/). On Windows, enable **Add Python to PATH** during installation.
2. Extract the project ZIP.
3. Open the extracted `checkpoint_alert_merged` folder in VS Code using **File → Open Folder**.
4. Open **Terminal → New Terminal**.
5. Create a virtual environment:

   ```powershell
   py -m venv .venv
   ```

6. Activate the virtual environment:

   ```powershell
   .venv\Scripts\Activate.ps1
   ```

   If PowerShell blocks activation, run this in the current terminal session, then activate again:

   ```powershell
   Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
   .venv\Scripts\Activate.ps1
   ```

7. Install the project dependencies:

   ```powershell
   python -m pip install -r requirements.txt
   ```

8. Start the application:

   ```powershell
   python app.py
   ```

9. Open **http://127.0.0.1:5000** in your browser.

To stop the development server, press **Ctrl + C** in the terminal.

### Running the app again

After the first setup, open the project in VS Code, activate the environment, and run the app:

```powershell
.venv\Scripts\Activate.ps1
python app.py
```

You do not need to reinstall Flask every time. Reinstall dependencies only if the environment is recreated or the requirements change.

## Running the tests

With the virtual environment activated, run:

```powershell
python -m unittest discover -s tests -v
```

The tests cover the min-heap, graph route calculations, checkpoint-delay handling, one-way roads, and Flask page behavior. The Flask-dependent tests require the project dependencies to be installed.

## Project structure

```text
checkpoint_alert_merged/
├── app.py
├── database.py
├── road_graph.py
├── linked_list.py
├── priority_queue.py
├── requirements.txt
├── checkpoint_alert.db
├── templates/
│   ├── base.html
│   ├── dashboard.html
│   ├── roads.html
│   ├── checkpoints.html
│   ├── route.html
│   ├── edit_road.html
│   ├── edit_intersection.html
│   └── edit_checkpoint.html
├── static/
│   ├── css/
│   │   └── style.css
│   └── images/
│       ├── checkpoint-alert-banner.png
│       └── checkpoint-image-police.jpg
└── tests/
    └── test_stage1.py
```

## Important notes

- The SQLite database file stores the project's data between application runs.
- The application rebuilds its in-memory graph and report lists from the database when it starts.
- Adding, editing, or deleting records updates the database and the corresponding in-memory structures.
- **Load sample data is destructive:** it clears the current intersections, roads, and reports before inserting the demonstration data.
- The included sample network uses simulated road distances and checkpoint reports. It does not retrieve live maps, traffic, or checkpoint information.
