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
from telethon.tl.functions.contacts import ResolvePhoneRequest
from telethon.tl.types import User

from .database import ContactDatabase
from .telegram_client import TelegramAccount

# Telegram documents no more than one contacts.resolvePhone call every 3 seconds.
_RESOLVE_INTERVAL = 3.05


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
    inconclusive: int,
    rate_limited: int,
) -> Panel:
    percent = round(index * 100 / total) if total else 0
    lines = [
        Text(f"Progress   {index}/{total} ({percent}%)", style="bold cyan"),
        Text(f"Contact    {_mask_phone(phone) if phone else '—'}"),
        Text(f"Status     {state}", style="bold"),
        Text(f"Details    {detail or 'Waiting…'}"),
        Text(""),
        Text(
            f"Matched: {matched}    Inconclusive: {inconclusive}    Rate limited: {rate_limited}"
        ),
        Text("Completed results are saved locally after each contact.", style="dim"),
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
    matched = inconclusive = rate_limited = 0
    last_request_at = 0.0
    loop = asyncio.get_running_loop()
    paused = False
    pause_seconds = 0

    try:
        # Preserve the order in which records were first inserted/imported.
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
                saved_name = " ".join(
                    part for part in [contact["first_name"], contact["last_name"]] if part
                ).strip()
                if not saved_name and contact["username"]:
                    saved_name = f"@{contact['username']}"

                state = "CHECKING"
                detail = "Resolving this number with Telegram"
                if saved_name:
                    detail += f" · saved as {saved_name}"

                if live_enabled:
                    live.update(_panel(index, total, phone, state, detail,
                                        matched, inconclusive, rate_limited))

                wait = _RESOLVE_INTERVAL - (loop.time() - last_request_at)
                if last_request_at and wait > 0:
                    state = "WAITING"
                    detail = f"Local pacing: {wait:.1f}s before the next Telegram request."
                    if live_enabled:
                        live.update(_panel(index, total, phone, state, detail,
                                            matched, inconclusive, rate_limited))
                    await asyncio.sleep(wait)

                last_request_at = loop.time()
                try:
                    resolved = await account.client(ResolvePhoneRequest(phone=phone))
                    entity = next(
                        (user for user in resolved.users if isinstance(user, User)),
                        None,
                    )
                    if entity is None:
                        inconclusive += 1
                        state = "INCONCLUSIVE"
                        detail = "Telegram returned no user details for this number."
                        record = {
                            "phone": phone,
                            "status": "INCONCLUSIVE",
                            "telegram_id": "",
                            "first_name": "",
                            "last_name": "",
                            "username": "",
                            "detail": detail,
                        }
                    else:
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

                except PhoneNotOccupiedError:
                    # Telegram uses this both for unregistered numbers and privacy-hidden users.
                    inconclusive += 1
                    state = "INCONCLUSIVE"
                    detail = "Not resolved: may be unregistered OR hidden by phone-lookup privacy."
                    record = {
                        "phone": phone,
                        "status": "INCONCLUSIVE",
                        "telegram_id": "",
                        "first_name": "",
                        "last_name": "",
                        "username": "",
                        "detail": detail,
                    }

                except FloodWaitError as exc:
                    # Never sleep for a server-imposed multi-minute/hour wait or retry in a loop.
                    rate_limited += 1
                    paused = True
                    pause_seconds = int(exc.seconds)
                    state = "PAUSED · TELEGRAM FLOOD WAIT"
                    detail = (
                        f"Telegram requires a {pause_seconds}s cooldown. "
                        "Stopped safely; rerun after the cooldown."
                    )
                    record = {
                        "phone": phone,
                        "status": "RATE_LIMITED",
                        "telegram_id": "",
                        "first_name": "",
                        "last_name": "",
                        "username": "",
                        "detail": detail,
                    }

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

                results.append(record)
                _write_results(output_path, results)
                if live_enabled:
                    live.update(_panel(index, total, phone, state, detail,
                                        matched, inconclusive, rate_limited))

                if paused:
                    break

            processed = len(results)
            if live_enabled:
                final_state = "PAUSED" if paused else "COMPLETE"
                final_detail = (
                    f"Telegram cooldown: {pause_seconds}s. Partial report saved to {output_path}. "
                    "Unprocessed contacts remain in the database."
                    if paused
                    else f"All contacts processed. Results saved to {output_path}."
                )
                live.update(_panel(
                    processed, total, "", final_state, final_detail,
                    matched, inconclusive, rate_limited,
                ))
            else:
                console.print(
                    f"Processed {processed}/{total}: {matched} matched, "
                    f"{inconclusive} inconclusive, {rate_limited} rate limited."
                )
                console.print(f"Results saved to {output_path}")
                if paused:
                    console.print(
                        f"Telegram requested a {pause_seconds}s cooldown. "
                        "Wait for it to expire before rerunning."
                    )

        finally:
            if live_enabled:
                live.stop()

        return {
            "total": total,
            "processed": len(results),
            "matched": matched,
            "inconclusive": inconclusive,
            "rate_limited": rate_limited,
            "paused": paused,
            "pause_seconds": pause_seconds,
            "output": output_path,
        }
    finally:
        if account.client.is_connected():
            await account.client.disconnect()
        db.close()


def run_check_contacts(
    db_path: str = "data/telenuker.sqlite3",
    output_path: str = "exports/telegram-results.csv",
) -> dict[str, Any]:
    try:
        return asyncio.run(_check_contacts(db_path, output_path))
    except KeyboardInterrupt:
        print("\nInterrupted. Any completed results have already been saved.")
        return {
            "total": 0,
            "processed": 0,
            "matched": 0,
            "inconclusive": 0,
            "rate_limited": 0,
            "paused": True,
            "interrupted": True,
            "pause_seconds": 0,
            "output": output_path,
        }
