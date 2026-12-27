"""Saves categories, queues and settings."""

import json
import sqlite3

from tezload.core.models import AfterAction, Category, Queue, Schedule, Settings


class CategoryStore:
    def __init__(self, db: sqlite3.Connection):
        self.db = db

    def all(self) -> list[Category]:
        rows = self.db.execute("SELECT * FROM categories ORDER BY id")
        return [
            Category(r["name"], json.loads(r["extensions"]), r["folder"], r["id"]) for r in rows
        ]

    def save(self, item: Category) -> int:
        values = (item.name, json.dumps(item.extensions), item.folder)
        if item.id is None:
            item.id = self.db.execute(
                "INSERT INTO categories (name, extensions, folder) VALUES (?, ?, ?)", values
            ).lastrowid
        else:
            self.db.execute(
                "UPDATE categories SET name = ?, extensions = ?, folder = ? WHERE id = ?",
                (*values, item.id),
            )
        return item.id

    def remove(self, item_id: int) -> None:
        self.db.execute("DELETE FROM categories WHERE id = ?", (item_id,))


class QueueStore:
    def __init__(self, db: sqlite3.Connection):
        self.db = db

    def all(self) -> list[Queue]:
        found = []
        for row in self.db.execute("SELECT * FROM queues ORDER BY id"):
            schedule = Schedule(**json.loads(row["schedule"])) if row["schedule"] else None
            after = AfterAction(row["after_action"]) if row["after_action"] else None
            found.append(Queue(row["name"], row["max_active"], schedule, after, row["id"]))
        return found

    def save(self, item: Queue) -> int:
        plan = item.schedule
        data = plan and {
            "start": plan.start,
            "stop": plan.stop,
            "days": plan.days,
            "date": plan.date,
        }
        values = (item.name, item.max_active, json.dumps(data) if data else None, item.after_action)
        if item.id is None:
            item.id = self.db.execute(
                "INSERT INTO queues (name, max_active, schedule, after_action) VALUES (?, ?, ?, ?)",
                values,
            ).lastrowid
        else:
            self.db.execute(
                "UPDATE queues SET name = ?, max_active = ?, schedule = ?, after_action = ? "
                "WHERE id = ?",
                (*values, item.id),
            )
        return item.id

    def remove(self, item_id: int) -> None:
        self.db.execute("DELETE FROM queues WHERE id = ?", (item_id,))


class SettingsStore:
    def __init__(self, db: sqlite3.Connection):
        self.db = db

    def load(self) -> Settings:
        rows = self.db.execute("SELECT key, value FROM settings")
        return Settings.from_dict({r["key"]: json.loads(r["value"]) for r in rows})

    def save(self, settings: Settings) -> None:
        self.db.execute("BEGIN IMMEDIATE")
        self.db.executemany(
            "INSERT INTO settings VALUES (?, ?) ON CONFLICT (key) DO UPDATE SET value = "
            "excluded.value",
            [(k, json.dumps(v)) for k, v in settings.to_dict().items()],
        )
        self.db.execute("COMMIT")
