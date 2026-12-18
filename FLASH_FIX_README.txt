CHECKPOINT ALERT — FLASH MESSAGE FIX

This patch restores the visible flash-message styling and the dashboard welcome message.
It also restores the base template that contains Flask's get_flashed_messages block.

STOP Flask with Ctrl+C before replacing files. Back up your current app.py, templates/base.html, and static/css/style.css first.
Extract this ZIP into the project folder and allow these three files to replace the existing copies.
Then run: python app.py

The dashboard will display: “Ready to ride the road with you, Master!”
Success/error notifications such as “Checkpoint report deleted.” and “Checkpoint report deleted successfully.”
will be visible again when their corresponding Flask routes flash them.
