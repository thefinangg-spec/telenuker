"""Synthetic test identifiers; deliberately not phone-number generation."""

from __future__ import annotations

import re
from pathlib import Path


_ALLOWED = re.compile(r"^TEST-(X{1,8})$")


def generate(pattern: str, count: int, output: str | Path) -> int:
    match = _ALLOWED.fullmatch(pattern.strip().upper())
    if not match:
        raise ValueError("test pattern must be TEST- followed by 1 to 8 X characters")
    if count < 1 or count > 100_000:
        raise ValueError("count must be between 1 and 100000")

    width = len(match.group(1))
    capacity = 10 ** width
    if count > capacity:
        raise ValueError(f"pattern capacity is {capacity}")

    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="\n") as handle:
        for value in range(count):
            handle.write(f"TEST-{value:0{width}d}\n")
    return count
