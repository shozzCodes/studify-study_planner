"""Every request makes a small, fixed number of database round trips. With a cloud database
each round trip costs network time, so the count must not grow with the amount of data."""
import threading
import unittest

import psycopg

from backend.tests.base import ApiTestCase, day


class CountStatements:
    """Counts non-empty statements sent through any psycopg connection while active."""

    def __enter__(self):
        self.count = 0
        self._lock = threading.Lock()
        self._original = psycopg.Connection.execute
        counter = self

        def counting(conn, query, *args, **kwargs):
            if str(query).strip():                     # ignore the pool's empty health check
                with counter._lock:
                    counter.count += 1
            return counter._original(conn, query, *args, **kwargs)

        psycopg.Connection.execute = counting
        return self

    def __exit__(self, *exc):
        psycopg.Connection.execute = self._original


class TestQueryCounts(ApiTestCase):
    def fill(self, subjects, tag):
        ids = [self.subject(name=f"{tag} subject {i}")["id"] for i in range(subjects)]
        for i in range(subjects * 2):
            task = self.task(subject_id=ids[i % subjects], due_date=day(i % 5))
            if i % 3 == 0:
                self.alice.patch(f"/api/tasks/{task['id']}", json={"completed": True})
            session = self.session(subject_id=ids[i % subjects])
            if i % 2 == 0:
                self.alice.patch(f"/api/sessions/{session['id']}", json={"status": "completed"})

    def count(self, path, **params):
        with CountStatements() as counter:
            response = self.alice.get(path, params=params)
        self.assertEqual(response.status_code, 200, response.text)
        return counter.count

    def test_simple_endpoints(self):
        self.assertEqual(self.count("/api/auth/me"), 1)
        self.assertEqual(self.count("/api/tasks"), 2)
        self.assertEqual(self.count("/api/subjects"), 2)
        self.assertEqual(self.count("/api/sessions"), 2)

    def test_dashboard_and_analytics_do_not_grow_with_the_number_of_subjects(self):
        self.fill(3, "small")
        small = (self.count("/api/dashboard", today=day()),
                 self.count("/api/analytics", days=30, today=day()))
        self.fill(15, "large")
        large = (self.count("/api/dashboard", today=day()),
                 self.count("/api/analytics", days=30, today=day()))
        self.assertEqual(small, large)
        self.assertLessEqual(large[0], 12)
        self.assertLessEqual(large[1], 12)


if __name__ == "__main__":
    unittest.main()
