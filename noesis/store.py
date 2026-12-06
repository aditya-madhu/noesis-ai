import json
import os
import sqlite3
from contextlib import closing
from pathlib import Path
from uuid import uuid4


class Store:
    def __init__(self, folder=None):
        base = Path(folder or os.getenv("NOESIS_DATA") or Path.home() / ".noesis")
        base.mkdir(mode=0o700, parents=True, exist_ok=True)
        self.path = base / "workspace.db"
        with closing(self.connect()) as db, db:
            db.execute("""CREATE TABLE IF NOT EXISTS runs (
                id TEXT PRIMARY KEY, question TEXT NOT NULL, mode TEXT NOT NULL,
                created TEXT DEFAULT CURRENT_TIMESTAMP, status TEXT NOT NULL,
                events TEXT NOT NULL DEFAULT '[]', result TEXT NOT NULL DEFAULT '{}')""")
            db.execute("""CREATE TABLE IF NOT EXISTS drafts (
                run_id TEXT PRIMARY KEY, version INTEGER NOT NULL, blocks TEXT NOT NULL)""")
            db.execute("""CREATE TABLE IF NOT EXISTS draft_history (
                run_id TEXT NOT NULL, version INTEGER NOT NULL, blocks TEXT NOT NULL,
                PRIMARY KEY (run_id, version))""")
            db.execute("""CREATE TABLE IF NOT EXISTS workspaces (
                id TEXT PRIMARY KEY, name TEXT NOT NULL UNIQUE COLLATE NOCASE)""")
            db.execute("""CREATE TABLE IF NOT EXISTS documents (
                id TEXT PRIMARY KEY, name TEXT NOT NULL, page_count INTEGER NOT NULL, pages TEXT NOT NULL)""")
            db.execute("UPDATE runs SET status='interrupted' WHERE status='running'")

    def connect(self):
        db = sqlite3.connect(self.path)
        db.row_factory = sqlite3.Row
        return db

    def create(self, question, mode):
        key = uuid4().hex
        with closing(self.connect()) as db, db:
            db.execute("INSERT INTO runs(id,question,mode,status) VALUES(?,?,?,'running')",
                       (key, question, mode))
        return key

    def event(self, key, message):
        with closing(self.connect()) as db, db:
            db.execute("UPDATE runs SET events=json_insert(events,'$[#]',?) WHERE id=? AND status='running'",
                       (message, key))

    def finish(self, key, status, result):
        with closing(self.connect()) as db, db:
            db.execute("UPDATE runs SET status=?,result=? WHERE id=? AND status='running'",
                       (status, json.dumps(result), key))

    def list(self):
        with closing(self.connect()) as db:
            return [dict(row) for row in db.execute(
                "SELECT id,question,mode,created,status,json_extract(result,'$.outcome') AS outcome FROM runs ORDER BY rowid DESC LIMIT 100")]

    def get(self, key):
        with closing(self.connect()) as db:
            row = db.execute("SELECT * FROM runs WHERE id=?", (key,)).fetchone()
            if row is None:
                return None
            result = json.loads(row["result"])
            if row["mode"] == "local" and "outcome" not in result:
                for item in result.get("evidence", []):
                    name, separator, label = item.get("title", "").rpartition(" · ")
                    if not separator or item.get("url") or item.get("document") or not item.get("quote"):
                        continue
                    # Old runs stored only a display title and quotation. Resolve
                    # only a unique corroborating page within this workspace.
                    matches = db.execute("""
                        SELECT d.id, p.key + 1 AS number FROM documents AS d, json_each(d.pages) AS p
                        WHERE d.name=? AND json_extract(p.value,'$.label')=?
                          AND instr(json_extract(p.value,'$.text'), ?) > 0 LIMIT 2
                    """, (name, label, item["quote"])).fetchall()
                    if len(matches) == 1:
                        item.update(document=matches[0]["id"], page=label, page_index=matches[0]["number"])
        return dict(dict(row), events=json.loads(row["events"]), result=result)

