"""Relay: single-user IT help desk demo. Run with python3 app.py."""
import json
import re
import sqlite3
import time
from contextlib import closing
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

ROOT = Path(__file__).resolve().parent
DATABASE = Path.home() / "relay-demo.sqlite3"
OPTIONS = {
    "status": ["Open", "In progress", "Resolved"],
    "priority": ["Urgent", "High", "Medium", "Low"],
    "category": ["Access", "Hardware", "Network", "Software", "Other"],
    "agent": ["Unassigned", "Sam Ellis", "Maya Ali", "Leo Chen"],
}
# Age in minutes, subject, requester, description, category, priority, status, agent
EXAMPLES = [
    (4, "Office Wi-Fi keeps disconnecting", "Alex Morgan", "Several laptops in the meeting room lose connection every few minutes.", "Network", "Urgent", "Open", "Unassigned"),
    (16, "Locked out of email account", "Noor Khan", "Email sign-in fails after a password reset. Webmail is also affected.", "Access", "High", "In progress", "Sam Ellis"),
    (38, "Second monitor not detected", "Ben Wilson", "The monitor has power but the laptop cannot detect it through the dock.", "Hardware", "Medium", "Open", "Leo Chen"),
    (68, "Install design software", "Asha Patel", "Please install the approved design tools on the studio workstation.", "Software", "Low", "Resolved", "Maya Ali"),
    (142, "VPN connection times out", "Ella Reid", "The VPN connection fails from home. Other internet services work.", "Network", "High", "In progress", "Sam Ellis"),
    (196, "Shared drive permissions", "Daniel Park", "The new starter needs read access to the team folder.", "Access", "Medium", "Open", "Unassigned"),
    (275, "Printer queue stuck on floor 2", "Amira Shah", "The shared printer has six jobs stuck in the queue.", "Hardware", "Medium", "Resolved", "Leo Chen"),
    (365, "Video calls freeze on launch", "Tom Blake", "The client freezes when the camera turns on.", "Software", "High", "In progress", "Maya Ali"),
    (1500, "Replacement headset request", "Jules Evans", "The microphone on the current headset has stopped working.", "Hardware", "Low", "Open", "Unassigned"),
    (1720, "Meeting room booking issue", "Ari Green", "Bookings are appearing an hour late on the room display.", "Other", "Low", "Resolved", "Sam Ellis"),
]


def initialise(db, demo=True):
    db.executescript("""
        CREATE TABLE IF NOT EXISTS tickets (
            id INTEGER PRIMARY KEY, subject TEXT NOT NULL, requester TEXT NOT NULL,
            description TEXT NOT NULL, category TEXT NOT NULL, priority TEXT NOT NULL,
            status TEXT NOT NULL, agent TEXT NOT NULL, updated INTEGER NOT NULL,
            version INTEGER NOT NULL DEFAULT 1
        );
        CREATE TABLE IF NOT EXISTS events (
            id INTEGER PRIMARY KEY, ticket INTEGER NOT NULL REFERENCES tickets(id),
            at INTEGER NOT NULL, action TEXT NOT NULL, note TEXT NOT NULL
        );
    """)
    if demo and not db.execute("SELECT 1 FROM tickets LIMIT 1").fetchone():
        now = int(time.time())
        with db:
            for age, *details in reversed(EXAMPLES):
                stamp = now - age * 60
                row = db.execute("""INSERT INTO tickets
                    (subject, requester, description, category, priority, status, agent, updated)
                    VALUES (?,?,?,?,?,?,?,?)""", (*details, stamp))
                record(db, row.lastrowid, stamp, "Example ticket added", "")


def record(db, ticket, stamp, action, note):
    db.execute("INSERT INTO events(ticket, at, action, note) VALUES (?,?,?,?)",
               (ticket, stamp, action, note))


def field(data, key, limit, required=True):
    value = data.get(key, "")
    if not isinstance(value, str) or len(value) > limit or (required and not value.strip()):
        raise ValueError(f"Check the {key} field (maximum {limit} characters).")
    return value.strip()


def choice(data, key):
    if data.get(key) not in OPTIONS[key]:
        raise ValueError(f"Choose a valid {key}.")
    return data[key]


def create(db, data):
    subject = field(data, "subject", 100)
    requester = field(data, "requester", 60)
    description = field(data, "description", 2000)
    category, priority, agent = (choice(data, k) for k in ("category", "priority", "agent"))
    stamp = int(time.time())
    with db:
        row = db.execute("""INSERT INTO tickets
            (subject, requester, description, category, priority, status, agent, updated)
            VALUES (?,?,?,?,?,'Open',?,?)""",
            (subject, requester, description, category, priority, agent, stamp))
        record(db, row.lastrowid, stamp, f"Ticket opened · {priority} · {agent}", "")
    return row.lastrowid


class Conflict(Exception):
    """Another tab saved first."""


def update(db, ticket, data):
    old = db.execute("SELECT * FROM tickets WHERE id=?", (ticket,)).fetchone()
    if old is None:
        raise LookupError("Ticket not found.")
    version = data.get("version")
    if type(version) is not int or version != old["version"]:
        raise Conflict("Ticket changed. Copy your note, then refresh and reopen the ticket.")
    note = field(data, "note", 1500, required=False)
    changes = []
    for key in ("status", "priority", "agent"):
        value = choice(data, key)
        if old[key] != value:
            changes.append(f"{key.title()}: {old[key]} → {value}")
    if not changes and not note:
        raise ValueError("Change a field or write a note first.")
    stamp = int(time.time())
    # A version check prevents stale tabs from overwriting newer changes.
    with db:
        row = db.execute("""UPDATE tickets SET status=?, priority=?, agent=?,
            updated=?, version=version+1 WHERE id=? AND version=?""",
            (data["status"], data["priority"], data["agent"], stamp, ticket, old["version"]))
        if row.rowcount != 1:
            raise Conflict("Ticket changed. Copy your note, then refresh and reopen the ticket.")
        record(db, ticket, stamp, " · ".join(changes) or "Note added", note)


def dashboard(db):
    rows = db.execute("SELECT * FROM tickets ORDER BY updated DESC, id DESC")
    return {"tickets": [dict(row) for row in rows], "options": OPTIONS}


def history(db, ticket):
    rows = db.execute("SELECT * FROM events WHERE ticket=? ORDER BY id DESC", (ticket,))
    return [dict(row) for row in rows]


FILES = {"/": ("index.html", "text/html"), "/style.css": ("style.css", "text/css"),
         "/desk.js": ("desk.js", "text/javascript")}


class Handler(BaseHTTPRequestHandler):
    def send(self, payload, code=200, mime="application/json"):
        if mime == "application/json":
            payload = json.dumps(payload).encode()
        self.send_response(code)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Content-Length", str(len(payload)))
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Security-Policy", "default-src 'self'; frame-ancestors 'none'")
        self.end_headers()
        self.wfile.write(payload)

    def do_GET(self):
        path = urlsplit(self.path).path
        if path in FILES:
            name, mime = FILES[path]
            return self.send((ROOT / name).read_bytes(), mime=mime)
        match = re.fullmatch(r"/api/tickets/([0-9]{1,15})/history", path)
        with closing(connect()) as db:
            if path == "/api/tickets":
                return self.send(dashboard(db))
            if match:
                return self.send(history(db, int(match[1])))
        self.send({"error": "Not found"}, 404)

    def do_POST(self):
        try:
            length = int(self.headers.get("Content-Length", 0))
            if self.headers.get_content_type() != "application/json" or not 0 < length <= 32000:
                return self.send({"error": "Expected a small JSON request."}, 400)
            data = json.loads(self.rfile.read(length))
            if not isinstance(data, dict):
                raise ValueError("Expected a ticket object.")
            match = re.fullmatch(r"/api/tickets/([0-9]{1,15})", self.path)
            with closing(connect()) as db:
                if self.path == "/api/tickets":
                    return self.send({"id": create(db, data)}, 201)
                if match:
                    update(db, int(match[1]), data)
                    return self.send({"saved": True})
            self.send({"error": "Not found"}, 404)
        except Conflict as error:
            self.send({"error": str(error)}, 409)
        except LookupError as error:
            self.send({"error": str(error)}, 404)
        except ValueError as error:
            self.send({"error": str(error)}, 400)
        except sqlite3.Error:
            self.send({"error": "Database unavailable. Try again."}, 503)


def connect():
    db = sqlite3.connect(DATABASE)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


if __name__ == "__main__":
    with closing(connect()) as database:
        initialise(database)
    with ThreadingHTTPServer(("127.0.0.1", 8000), Handler) as server:
        print("Relay is running at http://localhost:8000", flush=True)
        print("Keep the port private. Use fictional details. Press Ctrl+C to stop.")
        try:
            server.serve_forever()
        except KeyboardInterrupt:
            print("Stopped.")
