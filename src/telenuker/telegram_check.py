"""Consent-based Telegram phone resolution with a compact live progress panel."""

from __future__ import annotations

import asyncio
import csv
from pathlib import Path
from typing import Any

from rich.console import Console, Group
from rich.live import Live
from rich.panel import Panel
from rich.text import Text
from telethon.errors import FloodWaitError, PhoneNotOccupiedError
from telethon.tl.types import User

from .database import ContactDatabase
from .telegram_client import TelegramAccount


def _mask_phone(phone: str) -> str:
    """Keep the country prefix and final four digits visible."""
    if len(phone) <= 7:
        return "*" * max(0, len(phone) - 2) + phone[-2:]
    return f"{phone[:3]}{'*' * (len(phone) - 7)}{phone[-4:]}"


def _panel(
    index: int,
    total: int,
    phone: str,
    state: str,
    detail: str,
    matched: int,
    not_matched: int,
    inconclusive: int,
) -> Panel:
    percent = int(index * 100 / total) if total else 0
    lines = [
        Text(f"Progress   {index}/{total} ({percent}%)", style="bold cyan"),
        Text(f"Contact    {_mask_phone(phone) if phone else '—'}"),
        Text(f"Status     {state}", style="bold"),
        Text(f"Details    {detail or 'Waiting…'}"),
        Text(""),
        Text(f"Matched: {matched}    Not matched: {not_matched}    Inconclusive: {inconclusive}"),
        Text("Ctrl+C to stop; completed matches are saved to the local database.", style="dim"),
    ]
    return Panel(Group(*lines), title="Telenuker · Telegram contact check", border_style="cyan")


def _write_results(path: str | Path, rows: list[dict[str, str]]) -> None:
    output = Path(path)
    output.parent.mkdir(parents=True, exist_ok=True)
    fields = [
        "phone", "status", "telegram_id", "first_name",
        "last_name", "username", "detail",
    ]
    with output.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)


async def _check_contacts(db_path: str, output_path: str) -> dict[str, Any]:
    db = ContactDatabase(db_path)
    account = TelegramAccount()
    console = Console()
    live_enabled = console.is_terminal
    results: list[dict[str, str]] = []
    matched = not_matched = inconclusive = 0

    try:
        contacts = db.list_consented_contacts()
        total = len(contacts)
        if not total:
            raise RuntimeError("No consented contacts found. Import contacts with consent=true first.")

        await account.client.connect()
        if not await account.client.is_user_authorized():
            raise RuntimeError("No authorized Telegram session. Run: telenuker telegram login")

        live = Live(
            _panel(0, total, "", "Starting", "Telegram session authorized", 0, 0, 0),
            console=console,
            refresh_per_second=8,
            transient=False,
            redirect_stdout=False,
            redirect_stderr=False,
        )

        if live_enabled:
            live.start()

        try:
            for index, contact in enumerate(contacts, start=1):
                phone = str(contact["phone"])
                state = "Checking"
                detail = "Resolving with Telegram…"

                if live_enabled:
                    live.update(_panel(index - 1, total, phone, state, detail,
                                        matched, not_matched, inconclusive))

                while True:
                    try:
                        entity = await account.client.get_entity(phone)
                        if not isinstance(entity, User):
                            raise RuntimeError("Telegram returned a non-user entity.")

                        record = {
                            "phone": phone,
                            "status": "MATCHED",
                            "telegram_id": str(entity.id),
                            "first_name": entity.first_name or "",
                            "last_name": entity.last_name or "",
                            "username": entity.username or "",
                            "detail": "Telegram resolved this number to a user.",
                        }
                        db.update_telegram_match(
                            phone=phone,
                            telegram_id=record["telegram_id"],
                            first_name=record["first_name"],
                            last_name=record["last_name"],
                            username=record["username"],
                        )
                        db.commit()
                        matched += 1
                        detail = "MATCHED · " + " ".join(
                            part for part in [record["first_name"], record["last_name"]] if part
                        )
                        if record["username"]:
                            detail += f" · @{record['username']}"
                        state = "MATCHED"
                        break

                    except PhoneNotOccupiedError:
                        not_matched += 1
                        state = "NOT MATCHED"
                        detail = "Telegram did not resolve this number; this does not prove no account exists."
                        record = {
                            "phone": phone,
                            "status": "NOT_MATCHED",
                            "telegram_id": "",
                            "first_name": "",
                            "last_name": "",
                            "username": "",
                            "detail": detail,
                        }
                        break

                    except FloodWaitError as exc:
                        state = "RATE LIMITED"
                        detail = f"Telegram requested a {exc.seconds}s wait; retrying this contact."
                        if live_enabled:
                            live.update(_panel(index - 1, total, phone, state, detail,
                                                matched, not_matched, inconclusive))
                        await asyncio.sleep(exc.seconds + 1)

                    except Exception as exc:
                        inconclusive += 1
                        state = "INCONCLUSIVE"
                        detail = f"Could not determine status ({type(exc).__name__})."
                        record = {
                            "phone": phone,
                            "status": "INCONCLUSIVE",
                            "telegram_id": "",
                            "first_name": "",
                            "last_name": "",
                            "username": "",
                            "detail": detail,
                        }
                        break

                results.append(record)
                if live_enabled:
                    live.update(_panel(index, total, phone, state, detail,
                                        matched, not_matched, inconclusive))

            _write_results(output_path, results)
            if live_enabled:
                live.update(_panel(
                    total, total, "", "COMPLETE",
                    f"Results saved to {output_path}",
                    matched, not_matched, inconclusive,
                ))
            else:
                console.print(
                    f"Checked {total} contacts: {matched} matched, "
                    f"{not_matched} not matched, {inconclusive} inconclusive."
                )
                console.print(f"Results saved to {output_path}")
        finally:
            if live_enabled:
                live.stop()

        return {
            "total": total,
            "matched": matched,
            "not_matched": not_matched,
            "inconclusive": inconclusive,
            "output": output_path,
        }
    finally:
        if account.client.is_connected():
            await account.client.disconnect()
        db.close()


def run_check_contacts(db_path: str = "data/telenuker.sqlite3",
                       output_path: str = "exports/telegram-results.csv") -> dict[str, Any]:
    return asyncio.run(_check_contacts(db_path, output_path))
