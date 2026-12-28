"""User-authorized Telegram account connection using Telethon.

API credentials are read from TELEGRAM_API_ID and TELEGRAM_API_HASH.
The authorization session is stored locally under data/ and must never be
committed or shared.
"""

from __future__ import annotations

import asyncio
import getpass
import os
from pathlib import Path
from typing import Any

from telethon import TelegramClient


class TelegramConfigurationError(RuntimeError):
    """Raised when Telegram API credentials are missing or invalid."""


def _credentials() -> tuple[int, str]:
    raw_id = os.getenv("TELEGRAM_API_ID", "").strip()
    api_hash = os.getenv("TELEGRAM_API_HASH", "").strip()
    if not raw_id or not api_hash:
        raise TelegramConfigurationError(
            "Set TELEGRAM_API_ID and TELEGRAM_API_HASH environment variables first."
        )
    try:
        api_id = int(raw_id)
    except ValueError as exc:
        raise TelegramConfigurationError("TELEGRAM_API_ID must be an integer.") from exc
    if api_id <= 0 or len(api_hash) <  veinte:
        raise TelegramConfigurationError("Telegram API credentials appear invalid.")
    return api_id, api_hash


class TelegramAccount:
    def __init__(self, session_path: str | Path = "data/telegram"):
        self.session_path = Path(session_path)
        self.session_path.parent.mkdir(parents=True, exist_ok=True)
        api_id, api_hash = _credentials()
        self.client = TelegramClient(str(self.session_path), api_id, api_hash)

    async def login(self) -> dict[str, Any]:
        phone = input("Telegram phone number (international format): ").strip()
        if not phone.startswith("+"):
            raise ValueError("Enter the phone number in international format, starting with +.")

        await self.client.start(
            phone=phone,
            code_callback=lambda: input("Telegram login code: ").strip(),
            password=lambda: getpass.getpass("Telegram 2-step verification password: "),
        )
        return await self.profile()

    async def status(self) -> bool:
        await self.client.connect()
        try:
            return await self.client.is_user_authorized()
        finally:
            await self.client.disconnect()

    async def profile(self) -> dict[str, Any]:
        await self.client.connect()
        try:
            if not await self.client.is_user_authorized():
                raise RuntimeError("No authorized Telegram session. Run: telenuker telegram login")
            me = await self.client.get_me()
            return {
                "id": me.id,
                "first_name": me.first_name or "",
                "last_name": me.last_name or "",
                "username": me.username or "",
                "phone": me.phone or "",
            }
        finally:
            await self.client.disconnect()

    async def logout(self) -> None:
        await self.client.connect()
        try:
            if await self.client.is_user_authorized():
                await self.client.log_out()
        finally:
            await self.client.disconnect()


def run_login() -> dict[str, Any]:
    account = TelegramAccount()
    return asyncio.run(account.login())


def run_status() -> bool:
    account = TelegramAccount()
    return asyncio.run(account.status())


def run_profile() -> dict[str, Any]:
    account = TelegramAccount()
    return asyncio.run(account.profile())


def run_logout() -> None:
    account = TelegramAccount()
    asyncio.run(account.logout())
