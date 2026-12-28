"""Generate finite synthetic identifier lists from TEST-prefixed patterns."""

from __future__ import annotations

import re
from pathlib import Path

_PATTERN = re.compile(r"^(?P<prefix>[A-Za-z0-9_-]+)(?P<slots>[xX]{1,6})$",
                      re.ASCII | re.IGNORECASE)
_MAX_OUTPUT = 1_000_000


def generate(pattern: str, output: str | Path, count: int | None = None) -> int:
    """Expand trailing x placeholders into decimal digits.

    Only TEST-prefixed synthetic identifiers are accepted. With no count,
    every combination is written. A supplied count writes the first N.
    """
    value = pattern.strip()
    match = _PATTERN.fullmatch(value)
    if not match or not match.group("prefix").upper().startswith("TEST"):
        raise ValueError(
            "pattern must start with TEST and end with 1 to 6 x placeholders, "
            "for example TEST123xxx"
        )

    prefix = match.group("prefix")
    width = len(match.group("slots"))
    capacity = 10 ** width
    total = capacity if count is None else count

    if total < 1:
        raise ValueError("count must be at least 1")
    if total > capacity:
        raise ValueError(f"count cannot exceed this pattern's {capacity:,} combinations")
    if total > _MAX_OUTPUT:
        raise ValueError(f"refusing to write more than {_MAX_OUTPUT:,} identifiers at once")

    destination = Path(output)
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", encoding="utf-8", newline="\n") as handle:
        for number in range(total):
            handle.write(f"{prefix}{number:0{width}d}\n")

    return total
