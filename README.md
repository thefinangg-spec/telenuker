# Telenuker

A local, consent-based Telegram contact-list manager.

> This project does not enumerate arbitrary phone-number ranges, discover Telegram accounts by guessing numbers, or scrape Telegram identities. It processes contact records you are authorized to manage. Telegram identity fields are optional and must come from the contact themselves or another authorized source.

## Features

- Import an existing CSV of consented contacts.
- Normalize and validate international phone numbers (E.164).
- Store records locally in SQLite.
- Deduplicate by normalized phone number.
- Track consent and optional Telegram details supplied by an authorized source.
- Export records to CSV.
- Generate **synthetic test identifiers** for testing the database and import pipeline. The test generator does not generate real phone numbers.

## Project layout

```
telenuker/
├── data/                 # Local database (created at runtime; not committed)
├── docs/
├── exports/              # CSV exports (created at runtime)
├── src/
│   └── telenuker/
│       ├── __init__.py
│       ├── cli.py
│       ├── contacts.py
│       ├── database.py
│       └── testdata.py
├── tests/
├── .gitignore
├── pyproject.toml
└── README.md
```

## Windows setup

```powershell
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -e .
telenuker init
```

## CSV format

Required columns: `phone`, `consent`.

Optional columns: `telegram_id`, `first_name`, `last_name`, `username`.

Example:

```csv
phone,consent,telegram_id,first_name,last_name,username
+4915112345678,true,123456789,Ada,Lovelace,ada_example
```

Only import numbers for which you have permission to maintain the record. A missing Telegram ID is left blank; this tool does not attempt phone-number discovery.

## Commands

```powershell
telenuker init
telenuker import contacts.csv
telenuker export exports/contacts.csv
telenuker count
telenuker testdata TEST-XXXX --count 20 --output data/test-identifiers.txt
```

The test-data pattern accepts only the literal `TEST-` prefix followed by `X` placeholders, for example `TEST-XXXX`. It emits synthetic identifiers, never telephone numbers.

## Data handling

The SQLite database is local to your machine. Back it up before making changes. Do not commit the database, contact CSVs, session files, or exports to Git.
