# Telenuker

A local Telegram account utility and consent-based contact-list manager.

This application can authorize **your own Telegram account** using Telegram's official client API credentials. It does not enumerate arbitrary phone-number ranges, discover accounts by guessing numbers, scrape identities, or automate unsolicited group additions.

## Features

- Sign in to your own Telegram account with your Telegram API ID and API hash.
- Keep the Telethon authorization session locally on your computer.
- Check connection status and view your own account profile.
- Log out and revoke the local authorization.
- Import an existing CSV of consented contacts.
- Normalize and validate international phone numbers (E.164).
- Store records locally in SQLite, deduplicate, and export to CSV.
- Generate finite synthetic identifiers from TEST-prefixed patterns.

## Requirements

- Windows, macOS, or Linux
- Python 3.11+
- Telegram API credentials from https://my.telegram.org

## Windows setup

```powershell
git clone https://github.com/thefinangg-spec/telenuker.git
cd telenuker
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -e .
telenuker init
```

If PowerShell blocks activation:

```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\.venv\Scripts\Activate.ps1
```

## Connect your Telegram account

1. Open https://my.telegram.org and sign in with your own Telegram phone number.
2. Open **API development tools** and create an application if you have not already.
3. Copy the numeric **api_id** and **api_hash**.
4. In the same PowerShell window where you will run Telenuker, set them as environment variables:

```powershell
$env:TELEGRAM_API_ID = "YOUR_API_ID"
$env:TELEGRAM_API_HASH = "YOUR_API_HASH"
```

5. Start the interactive login:

```powershell
telenuker telegram login
```

Enter your phone number in international format. Enter the login code Telegram sends you (it may arrive inside Telegram rather than by SMS). If two-step verification is enabled, enter its password when prompted.

After successful login, Telethon saves a local session at `data/telegram.session`. Keep this file private: anyone who obtains it may be able to access your Telegram account. It is ignored by Git and must never be uploaded or shared. Do not enter your API hash or login code into source files, commits, screenshots, or chat messages.

## Telegram commands

```powershell
telenuker telegram status
telenuker telegram me
telenuker telegram logout
telenuker telegram check-contacts
```

- `login`: authorize your account and save a local session.
- `status`: check whether the local session is authorized.
- `me`: display your own Telegram profile.
- `logout`: log out and revoke the local session.
- `check-contacts`: resolve only the consented contacts already stored in the local database against Telegram. It uses a single updating terminal panel (rather than printing a new line for every contact), masks phone numbers in that panel, and saves a detailed CSV report to `exports/telegram-results.csv`.

To choose a different report path:

```powershell
telenuker telegram check-contacts --output exports/my-telegram-check.csv
```

A successful resolution stores the returned Telegram ID and available profile fields in the local database. Unresolved numbers are reported as `INCONCLUSIVE`, because Telegram intentionally returns the same `PHONE_NOT_OCCUPIED` error both when a number has no account and when the account's privacy settings prevent lookup. The command therefore never claims that an unresolved person has no Telegram account. It follows Telegram's documented limit of at most one phone-resolution request every three seconds. Telegram may additionally impose a longer server-side flood wait; if that happens, the command stops immediately, records the current contact as `RATE_LIMITED`, saves a partial CSV, and leaves later contacts for a future run. It does not sleep for the full server wait or retry in a loop. Contacts are checked in their original database insertion/import order. The command does not add contacts, send messages, or send invitations. The report contains full phone numbers, so keep it private.

The API credentials must be set in the current PowerShell session whenever you run Telegram commands. To set them persistently for your Windows user, use Windows Environment Variables rather than putting secrets in the repository.

## Contact CSV format

Required columns: `phone`, `consent`.

Optional columns: `telegram_id`, `first_name`, `last_name`, `username`.

```csv
phone,consent,telegram_id,first_name,last_name,username
+4915112345678,true,123456789,Ada,Lovelace,ada_example
```

Only import contact records you are authorized to maintain. A missing Telegram ID is left blank during CSV import; the separate `telegram check-contacts` command can resolve consented numbers using Telegram's `contacts.resolvePhone` API.

## Generate a Telenuker CSV

Create a text file with one international phone number (E.164 format) per line:

```text
+4915112345678
+447700900123
```

Generate a compatible CSV:

```powershell
telenuker csvgen numbers.txt --output exports/contacts.csv
```

By default, generated rows have `consent=false`. The normal importer intentionally skips those rows. Only if every person has explicitly agreed to be included, you can mark the rows as consented:

```powershell
telenuker csvgen numbers.txt --output exports/contacts.csv --consent-confirmed
telenuker import exports/contacts.csv
```

The generator also accepts an input CSV containing a `phone` column. It validates and normalizes numbers, removes duplicates, and leaves Telegram IDs and names blank. It does not generate arbitrary real phone-number ranges.

## Generate synthetic identifier lists

Use `listgen` with a TEST-prefixed pattern ending in one to six `x` placeholders. Each `x` represents one decimal digit. If `--count` is omitted, the command generates every combination. If supplied, it writes only the first N combinations.

```powershell
# All 1,000 combinations: TEST123000 through TEST123999
telenuker listgen "TEST123xxx" --output data/TEST123xxx-list.txt

# Only the first 25 combinations
telenuker listgen "TEST123xxx" --count 25 --output data/TEST123xxx-first25.txt
```

Only TEST-prefixed synthetic identifiers are accepted; phone-number patterns are rejected. At most six placeholders and one million output rows are allowed per run.

## Other commands

```powershell
telenuker import contacts.csv
telenuker export exports/contacts.csv
telenuker count
python -m unittest discover -s tests
```

## Data and security

The SQLite database and Telegram session are local to your machine. Back them up securely. Never commit `.session` files, API hashes, login codes, contact CSVs, or exports. If a session file is exposed, revoke it from Telegram **Settings → Devices**.
