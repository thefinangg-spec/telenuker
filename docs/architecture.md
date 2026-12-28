# Architecture

- `contacts.py`: E.164 validation and consent-gated CSV ingestion.
- `database.py`: local SQLite persistence, deduplication, and export.
- `testdata.py`: synthetic non-phone identifiers for exercising large-file workflows.
- `cli.py`: command-line interface.

Telegram identity fields are stored only when supplied in the source CSV. There is intentionally no phone-number enumeration or account-discovery module.
