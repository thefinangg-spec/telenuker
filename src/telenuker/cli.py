"""Command-line interface."""

from __future__ import annotations

import argparse
import sys

from .contacts import read_contacts
from .database import ContactDatabase
from .csv_generator import generate_csv
from .listgen import generate as generate_list
from .telegram_client import (
    TelegramConfigurationError,
    run_login,
    run_logout,
    run_profile,
    run_status,
)
from .telegram_check import run_check_contacts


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

    tg = commands.add_parser("telegram", help="connect and manage your own Telegram account")
    tg_commands = tg.add_subparsers(dest="telegram_command", required=True)
    tg_commands.add_parser("login", help="authorize this app with your Telegram account")
    tg_commands.add_parser("status", help="check whether a local Telegram session is authorized")
    tg_commands.add_parser("me", help="show the profile of the connected Telegram account")
    tg_commands.add_parser("logout", help="revoke and remove this local Telegram session")
    check_contacts = tg_commands.add_parser(
        "check-contacts",
        help="check consented database contacts against Telegram",
    )
    check_contacts.add_argument(
        "--output",
        default="exports/telegram-results.csv",
        help="CSV path for the local results report",
    )

    csvgen = commands.add_parser("csvgen", help="build a Telenuker CSV from a supplied phone list")
    csvgen.add_argument("input", help="TXT list (one international number per line) or CSV with a phone column")
    csvgen.add_argument("--output", default="exports/contacts.csv")
    csvgen.add_argument("--consent-confirmed", action="store_true", help="mark consent true only if every person explicitly agreed")

    listgen = commands.add_parser("listgen", help="generate every combination for a synthetic TEST pattern")
    listgen.add_argument("pattern", help="TEST-prefixed pattern ending in 1 to 6 x placeholders, e.g. TEST123xxx")
    listgen.add_argument("--count", type=int, default=None, help="optional limit; by default every combination is generated")
    listgen.add_argument("--output", default="data/test-identifiers.txt")
    return parser


def main() -> None:
    args = build_parser().parse_args()

    try:
        if args.command == "telegram":
            if args.telegram_command == "login":
                profile = run_login()
                print(f"Connected as {profile['first_name']} {profile['last_name']}".strip())
                print(f"Telegram ID: {profile['id']}")
                print(f"Username: @{profile['username']}" if profile["username"] else "Username: (not set)")
            elif args.telegram_command == "status":
                print("Authorized Telegram session." if run_status() else "Not connected. Run: telenuker telegram login")
            elif args.telegram_command == "me":
                profile = run_profile()
                for key, value in profile.items():
                    print(f"{key}: {value}")
            elif args.telegram_command == "logout":
                run_logout()
                print("Telegram session logged out.")
            elif args.telegram_command == "check-contacts":
                summary = run_check_contacts(args.db, args.output)
                if summary.get("interrupted"):
                    print(f"Interrupted. Partial CSV report: {summary['output']}")
                else:
                    status = "Paused by Telegram rate limit" if summary["paused"] else "Finished"
                    print(
                        f"{status}: {summary['processed']}/{summary['total']} processed; "
                        f"{summary['matched']} matched, "
                        f"{summary['inconclusive']} inconclusive, "
                        f"{summary['rate_limited']} rate limited."
                    )
                    if summary["paused"]:
                        print(
                            f"Telegram cooldown: {summary['pause_seconds']} seconds. "
                            "Do not rerun until it expires."
                        )
                print(f"CSV report: {summary['output']}")
            return

        if args.command == "csvgen":
            total = generate_csv(args.input, args.output, consent_confirmed=args.consent_confirmed)
            consent_note = "consent=true" if args.consent_confirmed else "consent=false (not imported until consent is confirmed)"
            print(f"Wrote {total:,} unique phone numbers to {args.output}; {consent_note}")
            return

        if args.command == "listgen":
            total = generate_list(args.pattern, args.output, count=args.count)
            print(f"Wrote {total:,} synthetic identifiers to {args.output}")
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
                db.commit()
                print(f"Imported/updated {total:,} consented contacts. Database total: {db.count():,}")
            elif args.command == "export":
                total = db.export_csv(args.output)
                print(f"Exported {total:,} contacts to {args.output}")
            elif args.command == "count":
                print(f"{db.count():,} contacts")
        finally:
            db.close()
    except (ValueError, RuntimeError, TelegramConfigurationError, OSError) as exc:
        print(f"Error: {exc}", file=sys.stderr)
        raise SystemExit(2) from exc


if __name__ == "__main__":
    main()
