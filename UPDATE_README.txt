CHECKPOINT ALERT — SAFE SAMPLE NETWORK + REPORTS UPDATE

WHAT THIS UPDATE INCLUDES
- Updated database.py with non-destructive, repeat-safe sample integration.
- Updated app.py to rebuild the in-memory graph and report linked lists after integration.
- Updated dashboard.html with a clearly named Add / Update Sample Network & Reports button and report-type column.
- Updated checkpoints.html and edit_checkpoint.html to retain the custom report-type dropdown.
- Updated style.css for the custom dropdown appearance.

FOUR DEMONSTRATION REPORTS
1. Kanto Pa-Linawan → Bulac Chapel — Checkpoint — 4-minute estimated delay.
2. Catmon Bridge → San Jose Patag — Checkpoint — 5-minute estimated delay.
3. Guyong → Santa Maria Town Proper — Road Repair — 12-minute estimated delay.
4. Burgundy Homes → Santa Maria Town Proper — Traffic Enforcement (used for the requested patrolling category) — 2-minute estimated delay.

IMPORTANT: These are sample/demo entries created for testing the project. Their descriptions explicitly state that they are not verified live incidents. The estimated delays are illustrative values, not measured traffic data.

INSTALLATION
1. Stop Flask in the VS Code terminal with Ctrl+C.
2. Make a copy of your current checkpoint_alert.db somewhere safe.
3. Extract this ZIP into your project folder, keeping the folders as shown. Allow replacement of the included files:
   - database.py
   - app.py
   - templates/dashboard.html
   - templates/checkpoints.html
   - templates/edit_checkpoint.html
   - static/css/style.css
4. Do NOT replace checkpoint_alert.db with a database from this ZIP. No database file is included intentionally.
5. Start the app again with: python app.py
6. Open the dashboard and click “Add / Update Sample Network & Reports” once.

SAFETY
- The integration function does not DELETE reports, roads, or intersections.
- It creates a timestamped backup in a backups folder before integration.
- It adds missing roads/intersections only.
- It replaces only old generic rows whose description begins with `SIMULATED DEMO:`; it does not delete or overwrite user-written reports.
- It adds the four requested reports and skips duplicates if the same Active title already exists on that road.
- Repeating the button does not repeatedly add the same Active sample reports.
- Existing user-created data is preserved. No old demo reports are automatically inserted on startup.
- Do not use any older Load Sample Data button/code from an old copy of the project. The updated button is the safe additive version.
