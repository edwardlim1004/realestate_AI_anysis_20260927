import copy
import json
import sys
import unittest
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parent))
from validate_registry import validate, REGISTRY

class RegistryTests(unittest.TestCase):
    def setUp(self):
        self.data = json.loads(REGISTRY.read_text(encoding="utf-8"))
    def test_valid_inventory(self):
        self.assertEqual(validate(self.data), 10)
    def test_duplicate_rejected(self):
        x = copy.deepcopy(self.data)
        x["services"][1]["id"] = x["services"][0]["id"]
        with self.assertRaises(ValueError): validate(x)
    def test_expired_date_rejected(self):
        x = copy.deepcopy(self.data)
        x["services"][0]["expires_on"] = "2020-01-01"
        with self.assertRaises(ValueError): validate(x)
    def test_secret_rejected(self):
        x = copy.deepcopy(self.data)
        x["services"][0]["serviceKey"] = "example"
        with self.assertRaises(ValueError): validate(x)
    def test_unofficial_url_rejected(self):
        x = copy.deepcopy(self.data)
        x["services"][0]["base_url"] = "https://example.invalid"
        with self.assertRaises(ValueError): validate(x)

if __name__ == "__main__":
    unittest.main()
