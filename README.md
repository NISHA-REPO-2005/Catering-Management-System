# Catering Management System (CMS)

A complete college Software Engineering mini-project prototype built with **Python 3 standard library (`http.server`, `sqlite3`, `hashlib`, `http.cookies`)** and plain **HTML + CSS**.

## How to Run in VS Code (4 Steps)

1. Open the `CMS` folder in **Visual Studio Code** (`File -> Open Folder...`).
2. Open the VS Code integrated terminal and initialize the database:
   ```bash
   python setup_db.py
   ```
3. Start the web server (or press **F5** using `.vscode/launch.json`):
   ```bash
   python server.py
   ```
4. Open your browser and visit `http://localhost:8000`.


*(Note: If `cms.db` does not exist when `server.py` starts, it automatically runs `setup_db.setup_database()`.)*

## Demo Logins

- **Admin:** `admin@cms.com` / `Admin@123`
- **Customer:** `aarav@example.com` / `Customer@123`
