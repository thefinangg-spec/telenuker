import tempfile
import unittest
from pathlib import Path

from telenuker.contacts import Contact, normalize_phone
from telenuker.database import ContactDatabase
from telenuker.testdata import generate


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

    def test_testdata_generator(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "ids.txt"
            self.assertEqual(generate("TEST-XXX", 3, output), 3)
            self.assertEqual(output.read_text().splitlines(),
                             ["TEST-000", "TEST-001", "TEST-002"])

    def test_testdata_rejects_phone_patterns(self):
        with tempfile.TemporaryDirectory() as tmp:
            with self.assertRaises(ValueError):
                generate("+9891XXXXXXX", 10, Path(tmp) / "out.txt")


if __name__ == "__main__":
    unittest.main()
