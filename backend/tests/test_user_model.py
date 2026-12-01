import unittest

from backend.models.task import ValidationError
from backend.models.user import validate_password, validate_username


class TestUsername(unittest.TestCase):
    def test_valid(self):
        for name in ("abc", "Ali_99", "a" * 30, "_x_"):
            with self.subTest(name=name):
                self.assertEqual(validate_username(name), name)

    def test_invalid(self):
        for name in ("", "ab", "a" * 31, "has space", "dash-name", "emoji😀x",
                     " ali", "ali\n", None, 5):
            with self.subTest(name=name):
                with self.assertRaises(ValidationError):
                    validate_username(name)


class TestPassword(unittest.TestCase):
    def test_valid(self):
        for password in ("12345678", "a" * 128, "pass word with spaces"):
            with self.subTest(length=len(password)):
                self.assertEqual(validate_password(password), password)

    def test_invalid(self):
        for password in ("", "1234567", "a" * 129, None, 12345678, "bad\ud800pass"):
            with self.subTest(password=password):
                with self.assertRaises(ValidationError):
                    validate_password(password)


if __name__ == "__main__":
    unittest.main()