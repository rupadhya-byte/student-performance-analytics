"""Full-size imports and persisted selections on a disposable Student Tracker instance."""
import io
from time import perf_counter
import unittest

from openpyxl import Workbook

from backend import main
from backend.database import connection
from tests import test_analytics, test_uploads, test_screening


def large_csv():
    lines = []
    for period in ("Fall", "Spring"):
        for subject in range(5):
            for student in range(1000):
                maximum = 20 if student % 2 else 50
                marks = maximum if student % 2 else 0
                attendance = "75" if student % 5 else ""
                lines.append(f"{student:04},Learner {student},Engineering,Studio,A,Lab {subject},"
                             f"{period},{marks},{maximum},{attendance}\n")
    return test_analytics.HEADER + "".join(lines).encode()


def workbook():
    book = Workbook()
    sheet = book.active
    sheet.append(["Roll","Person","Faculty","Level","Division","Area","Exam","Raw","Possible","Present"])
    sheet.append(["001","Rowan","Design","Studio B","X","Textiles","Autumn",18,20,None])
    sheet.append(["002","River","Design","Studio B","X","Textiles","Autumn",30,50,80])
    sheet.append(["001","Rowan","Design","Studio B","Z","Clay","Winter",0,80,70])
    out = io.BytesIO()
    book.save(out)
    return out.getvalue()


class ReliabilityTests(unittest.TestCase):
    start = test_uploads.start_server
    setUp = test_uploads.UploadTests.setUp
    http = test_uploads.UploadTests.http
    upload = test_uploads.UploadTests.upload
    import_data = test_analytics.AnalyticsTests.import_data
    revision = test_analytics.AnalyticsTests.revision

    def test_upper_limit(self):
        data = large_csv()
        start = perf_counter()
        self.import_data(data)
        imported = perf_counter()
        root = "/api/datasets/1/"
        info = self.http(root+"workspace")
        self.assertEqual(len(info["options"]["subjects"]),5)
        self.assertEqual(info["versions"],[dict(id=1, revision=1)])
        def read(key, filters=""):
            return self.http(root+key+"?version_id=1"+filters)
        result = read("analytics/class")
        self.assertEqual((result["students"],result["valid_marks"],result["valid_attendance"]),
                         (1000,10000,8000))
        self.assertEqual((result["average_marks"],result["average_attendance"],result["pass_rate"]),
                         (50,75,50))
        self.assertEqual(read("analytics/attendance")["valid_pairs"],8000)
        self.assertEqual(read("risk")["total_students"],1000)
        self.assertEqual(len(read("analytics/subjects")["subjects"]),5)
        end = perf_counter()
        self.assertEqual(read("analytics/class","&subject_id=1&period_id=1")["observations"],1000)
        print(f"10,000 rows ({len(data)} bytes): preview/import/review/save {imported-start:.2f}s; "
              f"options and four sequential dashboard reads {end-imported:.2f}s; filtered class {perf_counter()-end:.3f}s")
        self.upload(data+b"01,X,X,X,X,X,X,0,1,0\n",status=413)
        self.assertEqual(len(self.http("/api/datasets")),1)

    def test_restart_and_revision_boundaries(self):
        self.import_data(test_screening.DATA)
        self.import_data(workbook(),"design.xlsx")
        self.revision(2,exclude=[3])
        self.http("/api/datasets/1/workspace?version_id=2",status=404)
        self.http("/api/datasets/2/workspace?version_id=0",status=422)
        root="/api/datasets/2/"
        self.assertEqual(len(self.http(root+"workspace?version_id=2")["options"]["subjects"]),2)
        self.assertEqual([s["name"] for s in self.http(root+"workspace")["options"]["subjects"]],["Textiles"])
        self.assertEqual(self.http(root+"analytics/class?version_id=3")["average_marks"],75)
        self.assertEqual(self.http(root+"analytics/class?version_id=2")["average_marks"],50)
        with connection(main.DATABASE,readonly=True) as db:
            before = db.execute("SELECT id,source_file FROM datasets ORDER BY id").fetchall()
        self.server.should_exit=True
        self.worker.join(10)
        self.assertFalse(self.worker.is_alive())
        self.start()
        self.assertEqual(len(self.http(root+"clean-versions")),2)
        self.assertEqual(self.http(root+"analytics/class?version_id=3")["valid_attendance"],1)
        with connection(main.DATABASE,readonly=True) as db:
            self.assertEqual(before,db.execute("SELECT id,source_file FROM datasets ORDER BY id").fetchall())
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(),[])
