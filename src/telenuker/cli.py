"""Command-line interface."""

from __future__ import annotations

import argparse
import sys

from .contacts import read_contacts
from .database import ContactDatabase
from .testdata import generate


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="telenuker", description="Local consent-based contact manager")
    parser.add_argument("--db", default="data/telenuker.sqlite3", help="SQLite database path")
    commands = parser.add_subparsers(dest="command", required=True)

    commands.add_parser("init", help="create the local database")

    imp = commands.add_parser("import", help="import a consented contacts CSV")
    imp.add_argument("csv_file")

    exp = commands.add_parser("export", help="export contacts to CSV")
    exp.add_argument("output")

    commands.add_parser("count", help="show stored contact count")

    test = commands.add_parser("testdata", help="generate synthetic TEST- identifiers")
    test.add_argument("pattern", help="e.g. TEST-XXXX")
    test.add_argument("--count", type=int, default=20)
    test.add_argument("--output", default="data/test-identifiers.txt")
    return parser


def main() -> None:
    args = build_parser().parse_args()

    if args.command == "testdata":
        try:
            total = generate(args.pattern, args.count, args.output)
            print(f"Wrote {total:,} synthetic identifiers to {args.output}")
        except ValueError as exc:
            print(f"Error: {exc}", file=sys.stderr)
            raise SystemExit(2)
        return

    db = ContactDatabase(args.db)
    try:
        if args.command == "init":
            print(f"Database ready: {args.db}")
        elif args.command == "import":
            total = 0
            for contact in read_contacts(args.csv_file):
                db.upsert(contact)
                total += 1
            print(f"Imported/updated {total:,} consented contacts. Database total: {db.count():,}")
        elif args.command == "export":
            total = db.export_csv(args.output)
            print(f"Exported {total:,} contacts to {args.output}")
        elif args.command == "count":
            print(f"{db.count():,} contacts")
    finally:
        db.close()


if __name__ == "__main__":
    main()
