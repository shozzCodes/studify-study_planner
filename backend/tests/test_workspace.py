import unittest
from datetime import date

from backend.models.task import Task
from backend.services.workspace import Workspace


def make(task_id, subject="Math", day=1):
    return Task(id=task_id, user_id=1, title=f"t{task_id}", subject=subject,
                deadline=date(2026, 12, day), priority=3, est_hours=1)


def ids(array):
    return [t.id for t in array]


class TestWorkspace(unittest.TestCase):
    def test_add_and_get(self):
        ws = Workspace(1)
        task = make(5)
        ws.add(task)
        self.assertIs(ws.get(5), task)
        self.assertEqual(len(ws), 1)
        self.assertIsNone(ws.get(6))

    def test_add_requires_an_id_and_rejects_duplicates(self):
        ws = Workspace(1)
        with self.assertRaises(ValueError):
            ws.add(Task(user_id=1, title="x", subject="s", deadline=date(2026, 12, 1),
                        priority=1, est_hours=1))
        ws.add(make(1))
        with self.assertRaises(ValueError):
            ws.add(make(1))

    def test_master_array_stays_in_id_order(self):
        ws = Workspace(1)
        for task_id in (3, 1, 5):
            ws.add(make(task_id))
        ws.add(make(4))
        self.assertEqual(ids(ws.all_tasks()), [1, 3, 4, 5])

    def test_load_orders_by_id(self):
        ws = Workspace(1)
        ws.load([make(9), make(2), make(7)])
        self.assertEqual(ids(ws.all_tasks()), [2, 7, 9])

    def test_remove(self):
        ws = Workspace(1)
        for task_id in (1, 2, 3):
            ws.add(make(task_id))
        removed = ws.remove(2)
        self.assertEqual(removed.id, 2)
        self.assertEqual(ids(ws.all_tasks()), [1, 3])
        self.assertIsNone(ws.get(2))
        self.assertEqual(ids(ws.tasks_in_subject("math")), [1, 3])

    def test_remove_unknown_raises(self):
        with self.assertRaises(KeyError):
            Workspace(1).remove(1)

    def test_empty_subject_bucket_is_dropped(self):
        ws = Workspace(1)
        ws.add(make(1, subject="Physics"))
        ws.remove(1)
        self.assertIsNone(ws.tasks_in_subject("physics"))

    def test_subject_key_ignores_case_and_spacing(self):
        ws = Workspace(1)
        ws.add(make(1, subject="Data  Structures"))
        ws.add(make(2, subject=" data structures "))
        self.assertEqual(ids(ws.tasks_in_subject("data structures")), [1, 2])

    def test_update_moves_task_between_subject_buckets(self):
        ws = Workspace(1)
        task = make(1, subject="Math")
        ws.add(task)
        ws.update_task(task, {"subject": "Physics"})
        self.assertIsNone(ws.tasks_in_subject("math"))
        self.assertEqual(ids(ws.tasks_in_subject("physics")), [1])

    def test_update_with_same_key_keeps_bucket(self):
        ws = Workspace(1)
        task = make(1, subject="Math")
        ws.add(task)
        ws.update_task(task, {"subject": "MATH"})
        self.assertEqual(ids(ws.tasks_in_subject("math")), [1])
        self.assertEqual(task.subject, "MATH")

    def test_deadline_view_is_sorted_and_refreshed(self):
        ws = Workspace(1)
        ws.add(make(1, day=9))
        ws.add(make(2, day=3))
        self.assertEqual(ids(ws.deadline_sorted()), [2, 1])
        ws.add(make(3, day=5))
        self.assertEqual(ids(ws.deadline_sorted()), [2, 3, 1])
        ws.update_task(ws.get(2), {"deadline": date(2026, 12, 30)})
        self.assertEqual(ids(ws.deadline_sorted()), [3, 1, 2])
        ws.remove(3)
        self.assertEqual(ids(ws.deadline_sorted()), [1, 2])


if __name__ == "__main__":
    unittest.main()