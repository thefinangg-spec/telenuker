"""Generate Telenuker-compatible CSV files from user-supplied phone lists."""

from __future__ import annotations

import csv
from pathlib import Path

from .contacts import normalize_phone

FIELDS = ["phone", "consent", "telegram_id", "first_name", "last_name", "username"]


def _read_numbers(source: Path):
    suffix = source.suffix.lower()
    if suffix == ".csv":
        with source.open("r", encoding="utf-8-sig", newline="") as handle:
            reader = csv.DictReader(handle)
            if not reader.fieldnames or "phone" not in reader.fieldnames:
                raise ValueError("Input CSV must contain a 'phone' column")
            for line, row in enumerate(reader, start=2):
                yield line, (row.get("phone") or "").strip()
    else:
        with source.open("r", encoding="utf-8-sig") as handle:
            for line, value in enumerate(handle, start=1):
                value = value.strip()
                if value and not value.startswith("#"):
                    yield line, value


def generate_csv(
    input_path: str | Path,
    output_path: str | Path,
    *,
    consent_confirmed: bool = False,
) -> int:
    """Convert a supplied TXT/CSV number list into Telenuker's contact CSV format.

    Consent defaults to false. Set consent_confirmed only when every listed
    person has explicitly agreed to be included as a contact.
    """
    source = Path(input_path)
    destination = Path(output_path)
    if not source.is_file():
        raise FileNotFoundError(f"input file not found: {source}")

    seen: set[str] = set()
    phones: list[str] = []
    for line, raw in _read_numbers(source):
        try:
            phone = normalize_phone(raw)
        except ValueError as exc:
            raise ValueError(f"Input line {line}: {exc}") from exc
        if phone not in seen:
            seen.add(phone)
            phones.append(phone)

    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8-sig", newline="") as handle:
        writer = csv.DictWriter(handle, fieldnames=FIELDS)
        writer.writeheader()
        for phone in phones:
            writer.writerow({
                "phone": phone,
                "consent": "true" if consent_confirmed else "false",
                "telegram_id": "",
                "first_name": "",
                "last_name": "",
                "username": "",
            })
    return len(phones)
