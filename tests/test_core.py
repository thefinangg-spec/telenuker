import tempfile
import unittest
from pathlib import Path

from telenuker.contacts import Contact, normalize_phone
from telenuker.database import ContactDatabase
from telenuker.listgen import generate
from telenuker.csv_generator import generate_csv


class CoreTests(unittest.TestCase):
    def test_normalize_phone(self):
        self.assertEqual(normalize_phone("+1 202-555-0123"), "+12025550123")

    def test_database_upsert_deduplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = ContactDatabase(Path(tmp) / "contacts.sqlite3")
            db.upsert(Contact(phone="+12025550123", consent=True, first_name="Ada"))
            db.upsert(Contact(phone="+12025550123", consent=True, username="ada"))
            self.assertEqual(db.count(), 1)
            db.close()

    def test_database_lists_consented_contacts_and_saves_telegram_match(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = ContactDatabase(Path(tmp) / "contacts.sqlite3")
            db.upsert(Contact(phone="+12025550123", consent=True, first_name="Ada"))
            db.commit()

            contacts = db.list_consented_contacts()
            self.assertEqual(len(contacts), 1)
            self.assertEqual(contacts[0]["phone"], "+12025550123")

            db.update_telegram_match(
                phone="+12025550123",
                telegram_id="123456",
                first_name="Ada",
                last_name="Lovelace",
                username="ada",
            )
            db.commit()
            updated = db.list_consented_contacts()[0]
            self.assertEqual(updated["telegram_id"], "123456")
            self.assertEqual(updated["last_name"], "Lovelace")
            self.assertEqual(updated["username"], "ada")
            db.close()

    def test_database_returns_contacts_in_import_order(self):
        with tempfile.TemporaryDirectory() as tmp:
            db = ContactDatabase(Path(tmp) / "contacts.sqlite3")
            db.upsert(Contact(phone="+12025550129", consent=True, first_name="Fourth"))
            db.upsert(Contact(phone="+12025550121", consent=True, first_name="First"))
            db.upsert(Contact(phone="+12025550125", consent=True, first_name="Second"))
            db.commit()

            contacts = db.list_consented_contacts()
            self.assertEqual(
                [row["phone"] for row in contacts],
                ["+12025550129", "+12025550121", "+12025550125"],
            )
            db.close()

    def test_csv_generator_normalizes_and_deduplicates(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "numbers.txt"
            output = Path(tmp) / "contacts.csv"
            source.write_text("+1 202-555-0123\n+12025550123\n", encoding="utf-8")
            self.assertEqual(generate_csv(source, output), 1)
            content = output.read_text(encoding="utf-8-sig")
            self.assertIn("phone,consent,telegram_id,first_name,last_name,username", content)
            self.assertIn("+12025550123,false", content)

    def test_csv_generator_requires_explicit_consent_flag(self):
        with tempfile.TemporaryDirectory() as tmp:
            source = Path(tmp) / "numbers.txt"
            output = Path(tmp) / "contacts.csv"
            source.write_text("+12025550123\n", encoding="utf-8")
            generate_csv(source, output, consent_confirmed=True)
            self.assertIn("+12025550123,true", output.read_text(encoding="utf-8-sig"))

    def test_listgen_expands_all_combinations_by_default(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "ids.txt"
            self.assertEqual(generate("TEST123xxx", output), 1000)
            lines = output.read_text(encoding="utf-8").splitlines()
            self.assertEqual(len(lines), 1000)
            self.assertEqual(lines[:3], ["TEST123000", "TEST123001", "TEST123002"])
            self.assertEqual(lines[-1], "TEST123999")

    def test_listgen_count_limits_output(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "ids.txt"
            self.assertEqual(generate("TEST12xx", output, count=3), 3)
            self.assertEqual(output.read_text(encoding="utf-8").splitlines(),
                             ["TEST1200", "TEST1201", "TEST1202"])

    def test_listgen_rejects_non_test_patterns(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                generate("+9891xxxxxxx", Path(tmp) / "out.txt")


if __name__ == "__main__":
    unittest.main()
