"""Exercise the running API with a disposable database and the Swagger contract."""
import json
from pathlib import Path
from tests import auth_client
from tempfile import TemporaryDirectory
from threading import Thread
import time
import unittest
from urllib.error import HTTPError
from urllib.request import Request

import uvicorn

from backend import main
from backend.database import connection, initialize
from backend.repository import create_dataset
from tests.test_database import seed


class ApiTests(unittest.TestCase):
    def setUp(self):
        folder = TemporaryDirectory(dir=main.ROOT)
        self.addCleanup(folder.cleanup)
        self.addCleanup(setattr, main, "DATABASE", main.DATABASE)
        main.DATABASE = Path(folder.name) / "api.sqlite3"
        initialize(main.DATABASE)
        with connection(main.DATABASE) as db:
            a, keys = seed(db)
            b, other = seed(db)
            create_dataset(db, "empty.csv")
            rid = a.add("clean_records", **keys, marks=16, maximum=20)
            a.add("attendance", record_id=rid, percentage=85)
            first = a.add("periods", name="First", position=1)
            a.add("clean_records", **dict(keys, period_id=first))
            second = a.add("clean_versions", revision=2)
            a.add("clean_records", **dict(keys, version_id=second))
            b.add("clean_records", **other, marks=0, maximum=10)
        self.start()

    def start(self):
        if not hasattr(self, 'account'):
            self.account = auth_client.credentials()
        server = uvicorn.Server(uvicorn.Config(main.app, host="127.0.0.1", port=0, log_level="error"))
        worker = Thread(target=server.run, daemon=True)
        worker.start()
        self.server, self.worker = server, worker
        self.addCleanup(worker.join, 10)
        self.addCleanup(setattr, server, "should_exit", True)
        for _ in range(300):
            if server.started:
                break
            time.sleep(.05)
        self.assertTrue(server.started)
        self.base = "http://127.0.0.1:" + str(server.servers[0].sockets[0].getsockname()[1])

        self.client = auth_client.login(self.base, self.account)

    def call(self, path, body=None, status=200):
        req = Request(self.base + "/api/datasets" + path)
        if body is not None:
            req = Request(req.full_url, data=json.dumps(body).encode(), method="PUT",
                          headers={"Content-Type": "application/json"})
        try:
            response = self.client.open(req, timeout=5)
        except HTTPError as e:
            response = e
        with response:
            data = json.load(response)
            self.assertEqual(response.status, status, data)
            if status >= 400:
                self.assertTrue(data["detail"])
            return data

    def test_collections(self):
        self.assertEqual(len(self.call("")), 3)
        meta = self.call("/1")
        self.assertEqual(meta["mapping"], {"id": "roll"})
        self.assertNotIn("source_file", meta)
        for key in ["departments","classes","sections","students","subjects","periods","clean-versions"]:
            rows = self.call("/1/" + key)
            self.assertTrue(rows and all(row["dataset_id"] == 1 for row in rows))
            self.assertEqual(self.call("/3/" + key), [])
        self.assertEqual(self.call("/1/periods")[0]["name"], "First")
        self.assertEqual(self.call("/1/students/1")["identifier"], "001")
        self.call("/1/students/2", status=404)
        self.call("/999/subjects", status=404)
        self.call("/0", status=422)

    def test_pages(self):
        path = "/1/records?version_id=1"
        page = self.call(path + "&page_size=1")
        self.assertEqual((page["total"], len(page["items"])), (2, 1))
        self.assertEqual(page["items"][0]["attendance"], 85)
        self.assertIsNone(self.call(path + "&page_size=1&page=2")["items"][0]["marks"])
        self.assertEqual(self.call(path + "&page=5")["items"], [])
        for field in ["department","class","section","student","subject","period"]:
            self.assertEqual(self.call(path + "&" + field + "_id=2")["total"], 0)
        self.assertEqual(self.call(path + "&student_id=1&period_id=1")["total"], 1)
        self.call("/1/records?version_id=2", status=404)
        self.assertEqual(self.call("/1/records?version_id=3")["total"], 1)
        for bad in ["page=0","page_size=101","unknown=1","class_id=-1","student_id=abc"]:
            self.call(path + "&" + bad, status=422)
        self.call("/1/records", status=422)

    def test_thresholds(self):
        path = "/1/thresholds/pass"
        for bad in [-1, 101, "50", None, True]:
            self.call(path, {"percentage": bad}, 422)
        self.call(path, {"percentage": 50, "dataset_id": 2}, 422)
        self.call("/1/thresholds/bad%20key", {"percentage": 50}, 422)
        self.call("/999/thresholds/pass", {"percentage": 50}, 404)
        self.assertEqual(self.call("/1/thresholds"), [])
        self.call(path, {"percentage": 0})
        updated = self.call(path, {"percentage": 45})
        self.server.should_exit = True
        self.worker.join(10)
        self.assertFalse(self.worker.is_alive())
        self.start()
        self.assertEqual(self.call("/1/thresholds"), [updated])
        self.assertEqual(self.call("/2/thresholds"), [])

    def test_swagger(self):
        with self.client.open(self.base + "/openapi.json", timeout=5) as response:
            spec = json.load(response)
        routes = [(method, path) for path, methods in spec["paths"].items()
                  if path.startswith("/api/") for method in methods]
        self.assertEqual(len(routes), 35)
        html = auth_client.page(self.base, self.account, "/docs").decode("utf8")
        for method, path in routes:
            op = spec["paths"][path][method]
            created = method == "post" and path.endswith(("/import", "/clean-versions", "/interventions"))
            self.assertIn("201" if created else "200", op["responses"])
            self.assertTrue(op["operationId"] in html, "Swagger did not render " + path)
