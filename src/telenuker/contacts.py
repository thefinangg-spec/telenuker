"""Input validation and CSV parsing for authorized contact records."""

from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

import phonenumbers


@dataclass(slots=True)
class Contact:
    phone: str
    consent: bool
    telegram_id: str = ""
    first_name: str = ""
    last_name: str = ""
    username: str = ""


def normalize_phone(value: str) -> str:
    raw = value.strip()
    if not raw:
        raise ValueError("empty phone number")
    parsed = phonenumbers.parse(raw, None)
    if not phonenumbers.is_possible_number(parsed) or not phonenumbers.is_valid_number(parsed):
        raise ValueError(f"invalid phone number: {value!r}")
    if not raw.startswith("+"):
        raise ValueError("phone numbers must include the country code, e.g. +4915...")
    return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)


def parse_bool(value: str) -> bool:
    normalized = value.strip().lower()
    if normalized in {"1", "true", "yes", "y"}:
        return True
    if normalized in {"0", "false", "no", "n"}:
        return False
    raise ValueError(f"invalid consent value: {value!r}; use true or false")


def read_contacts(path: str | Path):
    """Yield validated contacts from CSV; rows without affirmative consent are rejected."""
    with Path(path).open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        required = {"phone", "consent"}
        if not reader.fieldnames or not required.issubset(set(reader.fieldnames)):
            raise ValueError("CSV must contain phone and consent columns")

        for line, row in enumerate(reader, start=2):
            try:
                if not parse_bool(row.get("consent", "")):
                    continue
                yield Contact(
                    phone=normalize_phone(row.get("phone", "")),
                    consent=True,
                    telegram_id=(row.get("telegram_id") or "").strip(),
                    first_name=(row.get("first_name") or "").strip(),
                    last_name=(row.get("last_name") or "").strip(),
                    username=(row.get("username") or "").strip().lstrip("@"),
                )
            except Exception as exc:
                raise ValueError(f"CSV line {line}: {exc}") from exc
