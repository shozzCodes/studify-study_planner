import unittest
from datetime import date, datetime

from backend.models.task import Task, ValidationError, normalize_subject, parse_date


def make_task(**overrides):
    data = dict(user_id=1, title="Read chapter 3", subject="Algebra",
                deadline=date(2026, 12, 15), priority=3, est_hours=2.5)
    data.update(overrides)
    return Task(**data)


class TestCreation(unittest.TestCase):
    def test_defaults(self):
        task = make_task()
        self.assertEqual(task.status, "pending")
        self.assertIsNone(task.id)
        self.assertEqual(task.created_at, date.today())

    def test_text_is_trimmed(self):
        self.assertEqual(make_task(title="  Essay  ").title, "Essay")

    def test_invalid_values_rejected(self):
        bad = [("title", ""), ("title", "   "), ("title", "x" * 101),
               ("subject", ""), ("subject", "x" * 101),
               ("priority", 0), ("priority", 6), ("priority", 3.5),
               ("priority", "3"), ("priority", True),
               ("est_hours", 0), ("est_hours", -1), ("est_hours", "abc"),
               ("est_hours", float("nan")), ("est_hours", float("inf")),
               ("status", "done"), ("status", "Pending"),
               ("deadline", "2026-12-15"), ("deadline", datetime(2026, 12, 15, 9, 0)),
               ("user_id", 0), ("user_id", True), ("user_id", "1"), ("id", 0)]
        for name, value in bad:
            with self.subTest(field=name, value=value):
                with self.assertRaises(ValidationError):
                    make_task(**{name: value})

    def test_boundary_values_accepted(self):
        make_task(title="x" * 100, priority=1, est_hours=0.1)
        make_task(priority=5)

    def test_integer_hours_become_float(self):
        self.assertIsInstance(make_task(est_hours=2).est_hours, float)


class TestSubject(unittest.TestCase):
    def test_display_text_kept_key_normalized(self):
        task = make_task(subject="  Data   Structures ")
        self.assertEqual(task.subject, "Data   Structures")
        self.assertEqual(task.subject_key, "data structures")

    def test_different_spellings_share_a_key(self):
        keys = {make_task(subject=s).subject_key for s in ("Math", "math", " MATH ")}
        self.assertEqual(keys, {"math"})

    def test_normalize_function(self):
        self.assertEqual(normalize_subject("  A \t B  "), "a b")


class TestOverdue(unittest.TestCase):
    TODAY = date(2026, 12, 1)

    def test_past_pending_is_overdue(self):
        self.assertTrue(make_task(deadline=date(2026, 11, 30)).is_overdue(self.TODAY))

    def test_due_today_is_not_overdue(self):
        self.assertFalse(make_task(deadline=self.TODAY).is_overdue(self.TODAY))

    def test_future_is_not_overdue(self):
        self.assertFalse(make_task(deadline=date(2026, 12, 2)).is_overdue(self.TODAY))

    def test_completed_is_never_overdue(self):
        task = make_task(deadline=date(2020, 1, 1), status="completed")
        self.assertFalse(task.is_overdue(self.TODAY))

    def test_past_deadline_is_allowed(self):
        make_task(deadline=date(2020, 1, 1))     # must not raise


class TestUpdateAndCopy(unittest.TestCase):
    def test_update_in_place(self):
        task = make_task()
        task.update(priority=5, subject="Physics", status="completed")
        self.assertEqual((task.priority, task.subject, task.status),
                         (5, "Physics", "completed"))

    def test_failed_update_changes_nothing(self):
        task = make_task()
        with self.assertRaises(ValidationError):
            task.update(title="New title", priority=99)
        self.assertEqual(task.title, "Read chapter 3")
        self.assertEqual(task.priority, 3)

    def test_protected_and_unknown_fields_cannot_be_edited(self):
        for name, value in [("id", 7), ("user_id", 2),
                            ("created_at", date(2020, 1, 1)), ("colour", "red")]:
            with self.subTest(field=name):
                with self.assertRaises(ValidationError):
                    make_task(id=4).update(**{name: value})

    def test_copy_is_independent_and_complete(self):
        original = make_task(id=4, user_id=9, status="completed")
        snapshot = original.copy()
        original.update(title="Changed")
        self.assertEqual(snapshot.title, "Read chapter 3")
        self.assertEqual((snapshot.id, snapshot.user_id, snapshot.status),
                         (4, 9, "completed"))


class TestParseDate(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(parse_date("2026-12-15"), date(2026, 12, 15))
        self.assertEqual(parse_date("2028-02-29"), date(2028, 2, 29))

    def test_invalid(self):
        for text in ["2026-13-01", "2026-1-5", "15/12/2026", "", None, "2026-02-30"]:
            with self.subTest(text=text):
                with self.assertRaises(ValidationError):
                    parse_date(text)


if __name__ == "__main__":
    unittest.main()