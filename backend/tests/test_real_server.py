"""Runs a real uvicorn server and sends concurrent requests. TestClient hides thread
problems (connections shared between threads, pool exhaustion); this does not."""
import socket
import tempfile
import threading
import time
import unittest
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx
import uvicorn

from backend.config import Settings
from backend.main import create_app
from backend.tests import dbtest


def free_port():
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


class TestRealServer(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        url = dbtest.reset_database()
        cls._folder = tempfile.TemporaryDirectory()
        settings = Settings(database_url=url, frontend_dir=str(Path(cls._folder.name) / "none"),
                            password_iterations=1000, db_pool_max=6)
        cls.port = free_port()
        cls.server = uvicorn.Server(uvicorn.Config(create_app(settings), port=cls.port,
                                                   log_level="error"))
        cls.thread = threading.Thread(target=cls.server.run, daemon=True)
        cls.thread.start()
        for _ in range(100):
            if cls.server.started:
                break
            time.sleep(0.05)
        cls.base = f"http://127.0.0.1:{cls.port}"

    @classmethod
    def tearDownClass(cls):
        cls.server.should_exit = True
        cls.thread.join(timeout=5)
        cls._folder.cleanup()

    def test_many_concurrent_requests_all_succeed(self):
        with httpx.Client(base_url=self.base) as client:
            self.assertEqual(client.post("/api/auth/register", json={
                "username": "racer", "password": "password1"}).status_code, 201)
            cookie = client.cookies.get("session")

        def work(i):
            with httpx.Client(base_url=self.base, cookies={"session": cookie}) as c:
                made = c.post("/api/tasks", json={"title": f"Task {i}"})
                listing = c.get("/api/tasks")
                board = c.get("/api/dashboard", params={"today": "2026-12-02"})
                return made.status_code, listing.status_code, board.status_code

        with ThreadPoolExecutor(max_workers=12) as pool:
            results = list(pool.map(work, range(60)))
        self.assertEqual(set(results), {(201, 200, 200)})
        with httpx.Client(base_url=self.base, cookies={"session": cookie}) as c:
            self.assertEqual(len(c.get("/api/tasks").json()), 60)


if __name__ == "__main__":
    unittest.main()
