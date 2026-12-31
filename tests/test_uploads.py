"""Real HTTP requests against a private Uvicorn server and temporary SQLite file."""
import csv
import io
import json
from pathlib import Path
from tests import auth_client
import tempfile
import unittest
from urllib.error import HTTPError
from urllib.request import Request

from openpyxl import Workbook

from backend import main
from backend.database import connection, initialize
from backend.intake import FIELDS, LIMIT
from backend.uploads import SAMPLES
from tests.test_api import ApiTests as _Server

start_server = _Server.start
del _Server

SIMPLE = b"Roll,Person,Result,Topic\n007,Ada,0,Weaving\n008,Sam,,Weaving\n"
CONFIG = dict(columns=dict(student_id="Roll", name="Person", marks="Result", subject="Topic"),
              defaults={"department":"Design","section":"East","class":"Studio","period":"May","maximum":"25"})


class UploadTests(unittest.TestCase):
    start = start_server

    def setUp(self):
        root = tempfile.TemporaryDirectory(dir=main.ROOT)
        self.addCleanup(root.cleanup)
        self.addCleanup(setattr, main, "DATABASE", main.DATABASE)
        main.DATABASE = Path(root.name) / "test.sqlite3"
        initialize(main.DATABASE)
        self.start()

    def http(self, path, body=None, status=200, content_type="application/json", binary=False):
        if isinstance(body, dict):
            body = json.dumps(body).encode()
        try:
            response = self.client.open(Request(self.base + path, body, {"Content-Type":content_type}), timeout=40)
        except HTTPError as exc:
            response = exc
        with response:
            data = response.read()
            self.assertEqual(status, response.status, data[:300])
            return data if binary else json.loads(data)

    def upload(self, data, name="custom.csv", config=None, status=None):
        body = (f'--boundary\r\nContent-Disposition: form-data; name="file"; filename="{name}"\r\n'
                'Content-Type: application/octet-stream\r\n\r\n').encode() + data
        if config is not None:
            body += b'\r\n--boundary\r\nContent-Disposition: form-data; name="mapping"\r\n\r\n'
            body += json.dumps(config).encode()
        body += b"\r\n--boundary--\r\n"
        return self.http("/api/uploads/" + ("preview" if config is None else "import"), body,
                         status or (200 if config is None else 201), "multipart/form-data; boundary=boundary")

    def test_rejections(self):
        for data, name, code in [(b"", "a.csv",422), (b"X,Y\n", "a.csv",422),
                                 (b"X,X\n1,2", "a.csv",422), (b"X,Y\n1", "a.csv",422),
                                 (b"bad", "b.xlsx",422), (SIMPLE, "x.exe",415),
                                 (b"x"*(LIMIT+1),"a.csv",413)]:
            self.upload(data, name, status=code)
        for config in [{}, dict(columns={"student_id":"Roll"}), CONFIG | {"defaults":{}},
                       CONFIG | {"columns":CONFIG["columns"] | {"marks":"Roll"}},
                       CONFIG | {"columns":CONFIG["columns"] | {"name":"unknown"}}]:
            self.upload(SIMPLE, config=config, status=422)
        self.assertEqual(self.http("/api/datasets"), [])

    def test_atomic_writes(self):
        # Simulate a constraint failure on the second row of each transaction.
        for table in ("original_records", "clean_records"):
            with connection(main.DATABASE) as db:
                db.execute(f"""CREATE TRIGGER reject_second BEFORE INSERT ON {table}
                    WHEN (SELECT count(*) FROM {table}) = 1
                    BEGIN SELECT RAISE(ABORT, 'fixture failure'); END""")
            if table == "original_records":
                self.upload(SIMPLE, config=CONFIG, status=409)
                self.assertEqual(self.http("/api/datasets"), [])
            else:
                path = "/api/datasets/1"
                token = self.http(path+"/quality")["token"]
                self.http(path+"/clean-versions", dict(token=token,confirmed=True),409)
                self.assertEqual(self.http(path+"/clean-versions"), [])
                self.assertEqual(self.http(path+"/students"), [])
            with connection(main.DATABASE) as db:
                db.execute("DROP TRIGGER reject_second")
            if table == "original_records":
                self.upload(SIMPLE, config=CONFIG)

    def test_versions(self):
        self.upload(SIMPLE, config=CONFIG)
        self.upload(SIMPLE, config=CONFIG, status=409)
        self.upload(SIMPLE.replace(b"Weaving", b"Ceramics"), config=CONFIG)
        path = "/api/datasets/1"
        quality = self.http(path+"/quality")
        self.assertEqual(quality["counts"], {"missing":1})
        plan = dict(confirmed=True, token=quality["token"])
        self.http(path+"/clean-versions", plan | {"confirmed":False},409)
        self.http("/api/datasets/2/clean-versions", plan,409)
        self.http(path+"/clean-versions", plan,201)
        self.http(path+"/clean-versions", plan,409)
        self.http(path+"/review", {"exclude":[999]},422)
        actions = {"edits":{"2":{"marks":"21"}}}
        self.http(path+"/clean-versions", plan | actions,409)
        reviewed = self.http(path+"/review", actions)
        self.http(path+"/clean-versions", actions | dict(confirmed=True,token=reviewed["token"]),201)
        self.server.should_exit = True
        self.worker.join(10)
        self.start()
        self.assertEqual(len(self.http(path+"/clean-versions")),2)
        for i, score in [(1,""),(2,"21.0")]:
            data = self.http(f"{path}/clean-versions/{i}/export",binary=True)
            rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
            self.assertEqual(rows[1]["marks"],score)
            self.assertEqual(rows[0]["student_id"],"007")
            self.assertEqual(rows[0]["subject"],"Weaving")
            self.assertEqual(rows[0]["marks"],"0.0")
            self.assertEqual(rows[0]["attendance"],"")
        self.http("/api/datasets/2/clean-versions/1/export", status=404)
        with connection(main.DATABASE, readonly=True) as db:
            self.assertEqual(db.execute("SELECT source_file FROM datasets WHERE id=1").fetchone()[0],SIMPLE)
            self.assertEqual(json.loads(db.execute("SELECT payload FROM original_records WHERE id=2").fetchone()[0])["Result"],"")

    def test_samples(self):
        for index, name in enumerate(["clean.csv","clean.xlsx","imperfect.csv","imperfect.xlsx"],1):
            data = self.http("/samples/"+name, binary=True)
            preview = self.upload(data,name)
            self.assertEqual(preview["preview"][0]["Student ID"], "0001")
            config = dict(columns=dict(zip(FIELDS,preview["headers"])))
            self.upload(data,name,config)
            path = f"/api/datasets/{index}"
            report = self.http(path+"/quality")
            actions = {}
            if index > 2:
                for issue in ["type","invalid_marks","invalid_attendance","outliers","conflicts","exact_duplicates","missing"]:
                    self.assertGreater(report["counts"][issue],0)
                self.http(path+"/clean-versions",dict(token=report["token"],confirmed=True),409)
                self.assertEqual(self.http(path+"/clean-versions"),[])
                actions = dict(exclude=[901,902],edits={"3":{"marks":""},"4":{"attendance":""},"5":{"marks":"95"}})
                report = self.http(path+"/review",actions)
                self.assertIn("outliers",report["counts"])
            self.assertEqual(report["blocked"],0)
            saved = self.http(path+"/clean-versions",actions | dict(token=report["token"],confirmed=True),201)
            self.assertEqual(saved["retained"],900)
            self.assertEqual(len(self.http(path+"/students")),60)
            self.assertEqual(len(self.http(path+"/sections")),2)
            self.assertEqual(len(self.http(path+"/subjects")),5)
            self.assertEqual(len(self.http(path+"/periods")),3)
            if index > 2:
                first = self.http(path+f"/records?version_id={saved['version_id']}")["items"]
                self.assertEqual(first[0]["marks"],1)
                self.assertIsNone(first[2]["marks"])
                self.assertIsNone(first[3]["attendance"])
            with connection(main.DATABASE,readonly=True) as db:
                self.assertEqual(db.execute("SELECT source_file FROM datasets WHERE id=?", (index,)).fetchone()[0],data)

    def test_custom_excel(self):
        book = Workbook()
        sheet = book.active
        sheet.append(["Roll","Person","Result","Topic"])
        sheet.append([7,"Fictional",14,"Architecture"])
        sheet["A2"].number_format="0000"
        stream = io.BytesIO()
        book.save(stream)
        self.upload(stream.getvalue(),"studio.xlsx",CONFIG)
        self.assertEqual(self.http("/api/datasets/1/quality")["rows"][0]["original"]["student_id"],"0007")
        sheet["C2"]="=1+1"
        stream=io.BytesIO()
        book.save(stream)
        self.upload(stream.getvalue(),"formula.xlsx",status=422)

    def test_browser(self):
        html = auth_client.page(self.base, self.account, "/upload").decode("utf8")
        self.assertIn("BROWSER_PASS",html.split("<body>")[-1].split("<script>")[0][-500:],html[-700:])
