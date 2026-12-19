"""Run with python3 -m unittest -v. All data lives in temporary folders."""
import json
import threading
import unittest
from contextlib import closing
from http.client import HTTPConnection
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest.mock import patch

import app

TICKET = dict(subject="Laptop display flickers", description="Only on battery power",
              requester="Alex O'Neil", category="Hardware", priority="High", agent="Unassigned")
CHANGE = dict(status="In progress", agent="Sam Ellis", priority="Medium",
              note="Checking the display driver.", version=1)


class Tickets(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        storage = patch.object(app, "DATABASE", Path(folder.name) / "test.db")
        storage.start()
        self.addCleanup(storage.stop)
        self.db = app.connect()
        self.addCleanup(self.db.close)
        app.initialise(self.db, demo=False)

    def tickets(self):
        return app.dashboard(self.db)["tickets"]

    def test_seed_only_once(self):
        app.initialise(self.db)
        app.initialise(self.db)
        self.assertEqual(len(self.tickets()), 10)

    def test_new_order_and_default_status(self):
        app.create(self.db, TICKET)
        latest = app.create(self.db, dict(TICKET, subject="Second issue"))
        self.assertEqual(self.tickets()[0]["id"], latest)
        self.assertEqual(self.tickets()[0]["status"], "Open")

    def test_data_survives_reopening_database(self):
        app.create(self.db, TICKET)
        with closing(app.connect()) as db:
            app.initialise(db)
            rows = app.dashboard(db)["tickets"]
            self.assertEqual(len(rows), 1)
            self.assertEqual(rows[0]["requester"], "Alex O'Neil")

    def test_empty_or_oversized_fields(self):
        for value in (" ", None, "x" * 101, 42):
            with self.subTest(value=value), self.assertRaises(ValueError):
                app.create(self.db, dict(TICKET, subject=value))
        self.assertEqual(self.tickets(), [])

    def test_invalid_choices(self):
        for key in ("agent", "category", "priority"):
            with self.subTest(key=key), self.assertRaises(ValueError):
                app.create(self.db, {**TICKET, key: "unknown"})

    def test_assign_reprioritise_and_log(self):
        key = app.create(self.db, TICKET)
        app.update(self.db, key, CHANGE)
        ticket = self.tickets()[0]
        for field in ("agent", "priority", "status"):
            self.assertEqual(ticket[field], CHANGE[field])
        log = app.history(self.db, key)
        self.assertEqual(len(log), 2)
        self.assertIn("Unassigned → Sam Ellis", log[0]["action"])
        self.assertEqual(log[0]["note"], CHANGE["note"])

    def test_resolve_and_reopen(self):
        key = app.create(self.db, TICKET)
        app.update(self.db, key, dict(CHANGE, status="Resolved"))
        app.update(self.db, key, dict(CHANGE, status="Open", version=2))
        self.assertEqual(self.tickets()[0]["status"], "Open")
        self.assertEqual(len(app.history(self.db, key)), 3)

    def test_notes_stay_with_their_ticket(self):
        first = app.create(self.db, TICKET)
        second = app.create(self.db, TICKET)
        app.update(self.db, first, CHANGE)
        app.update(self.db, first, dict(CHANGE, version=2, note="Driver updated."))
        self.assertEqual(app.history(self.db, first)[0]["action"], "Note added")
        self.assertEqual(len(app.history(self.db, second)), 1)

    def test_stale_changes_rejected(self):
        key = app.create(self.db, TICKET)
        app.update(self.db, key, CHANGE)
        with self.assertRaises(app.Conflict):
            app.update(self.db, key, dict(CHANGE, status="Resolved"))
        self.assertEqual(self.tickets()[0]["status"], "In progress")
        self.assertEqual(len(app.history(self.db, key)), 2)

    def test_invalid_update_leaves_no_history(self):
        key = app.create(self.db, TICKET)
        for data in [dict(CHANGE, status="unknown"), dict(CHANGE, note="x"*1501),
                     dict(TICKET, status="Open", version=1)]:
            with self.assertRaises(ValueError):
                app.update(self.db, key, data)
        self.assertEqual(len(app.history(self.db, key)), 1)

    def test_missing_ticket(self):
        with self.assertRaises(LookupError):
            app.update(self.db, 404, CHANGE)

    def test_browser_api(self):
        server = app.ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.addCleanup(server.server_close)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.addCleanup(server.shutdown)
        with closing(HTTPConnection(*server.server_address, timeout=5)) as client:
            def request(path, data=None):
                body = json.dumps(data) if data else None
                client.request("POST" if data else "GET", path, body,
                               {"Content-Type": "application/json"})
                response = client.getresponse()
                return response.status, response.read()

            for path in ("/", "/desk.js", "/style.css"):
                self.assertEqual(request(path)[0], 200)
            self.assertEqual(request("/app.py")[0], 404)
            status, body = request("/api/tickets", TICKET)
            self.assertEqual(status, 201)
            path = "/api/tickets/" + str(json.loads(body)["id"])
            self.assertEqual(request(path, CHANGE)[0], 200)
            self.assertEqual(request(path, CHANGE)[0], 409)
            self.assertEqual(len(json.loads(request(path+"/history")[1])), 2)
            self.assertEqual(request(path, {"version": 2})[0], 400)
