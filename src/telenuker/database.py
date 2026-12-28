"""SQLite persistence for consented contact records."""

from __future__ import annotations

import sqlite3
from pathlib import Path

from .contacts import Contact


SCHEMA = """
CREATE TABLE IF NOT EXISTS contacts (
    phone TEXT PRIMARY KEY,
    consent INTEGER NOT NULL CHECK (consent = 1),
    telegram_id TEXT,
    first_name TEXT,
    last_name TEXT,
    username TEXT,
    source TEXT NOT NULL DEFAULT 'csv',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
"""


class ContactDatabase:
    def __init__(self, path: str | Path = "data/telenuker.sqlite3"):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.connection = sqlite3.connect(self.path)
        self.connection.row_factory = sqlite3.Row
        self.connection.execute("PRAGMA journal_mode=WAL")
        self.connection.execute("PRAGMA synchronous=NORMAL")
        self.connection.executescript(SCHEMA)
        self.connection.commit()

    def upsert(self, contact: Contact) -> None:
        self.connection.execute(
            """
            INSERT INTO contacts
                (phone, consent, telegram_id, first_name, last_name, username)
            VALUES (?, 1, ?, ?, ?, ?)
            ON CONFLICT(phone) DO UPDATE SET
                consent=1,
                telegram_id=COALESCE(NULLIF(excluded.telegram_id, ''), contacts.telegram_id),
                first_name=COALESCE(NULLIF(excluded.first_name, ''), contacts.first_name),
                last_name=COALESCE(NULLIF(excluded.last_name, ''), contacts.last_name),
                username=COALESCE(NULLIF(excluded.username, ''), contacts.username),
                updated_at=CURRENT_TIMESTAMP
            """,
            (contact.phone, contact.telegram_id, contact.first_name,
             contact.last_name, contact.username),
        )

    def commit(self) -> None:
        """Persist pending contact changes to the SQLite database."""
        self.connection.commit()

    def list_consented_contacts(self) -> list[sqlite3.Row]:
        """Return only contacts whose consent flag is affirmative."""
        return list(self.connection.execute(
            "SELECT phone, telegram_id, first_name, last_name, username "
            "FROM contacts WHERE consent = 1 ORDER BY phone"
        ))

    def update_telegram_match(
        self,
        phone: str,
        telegram_id: str,
        first_name: str,
        last_name: str,
        username: str,
    ) -> None:
        """Persist Telegram identity fields for a successfully resolved contact."""
        self.connection.execute(
            """
            UPDATE contacts
            SET telegram_id = ?, first_name = ?, last_name = ?, username = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE phone = ? AND consent = 1
            """,
            (telegram_id, first_name, last_name, username, phone),
        )

    def count(self) -> int:
        return int(self.connection.execute("SELECT COUNT(*) FROM contacts").fetchone()[0])

    def export_csv(self, destination: str | Path) -> int:
        import csv

        output = Path(destination)
        output.parent.mkdir(parents=True, exist_ok=True)
        rows = self.connection.execute(
            """SELECT phone, consent, telegram_id, first_name, last_name, username
               FROM contacts ORDER BY phone"""
        )
        with output.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.writer(handle)
            writer.writerow(["phone", "consent", "telegram_id", "first_name", "last_name", "username"])
            count = 0
            for row in rows:
                writer.writerow([row["phone"], "true", row["telegram_id"] or "",
                                 row["first_name"] or "", row["last_name"] or "",
                                 row["username"] or ""])
                count += 1
        return count

    def close(self) -> None:
        self.connection.close()
