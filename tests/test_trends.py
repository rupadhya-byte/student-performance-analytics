"""Trend calculations on isolated imports."""
import unittest
from time import perf_counter

from tests import test_analytics, test_uploads

DATA = test_analytics.HEADER + b"""001,Sam,Arts,A,N,Music,Z start,0,20,0
002,Alex,Arts,A,N,Music,Z start,40,50,100
001,Sam,Arts,A,N,Music,A mid,30,50,75
002,Alex,Arts,A,N,Design,B next,6,10,
001,Sam,Arts,A,N,Music,Final,10,50,90
"""


class TrendTests(unittest.TestCase):
    start = test_uploads.start_server
    setUp = test_uploads.UploadTests.setUp
    http = test_uploads.UploadTests.http
    upload = test_uploads.UploadTests.upload
    import_data = test_analytics.AnalyticsTests.import_data
    revision = test_analytics.AnalyticsTests.revision
    get = test_analytics.AnalyticsTests.get
    threshold = test_analytics.AnalyticsTests.threshold

    def test_order_means_counts_and_changes(self):
        self.import_data(DATA)
        rows = self.get("trends")["periods"]
        for key, expected in {
            "period": ["Z start", "A mid", "B next", "Final"],
            "average_marks": [40, 60, 60, 20],
            "valid_marks": [2, 1, 1, 1],
            "marks_count_change": [None, -1, 0, 0],
            "average_attendance": [50, 75, None, 90],
            "attendance_change_pp": [None, 25, None, None],
            "marks_change_pp": [None, 20, 0, -40],
            "pass_rate": [50, 100, 100, 0],
            "pass_rate_change_pp": [None, 50, 0, -100],
            "direction": ["Insufficient history", "Improving", "Unchanged", "Declining"]
        }.items():
            self.assertEqual([r[key] for r in rows], expected, key)
        self.threshold(80)
        self.assertEqual([r["passed"] for r in self.get("trends")["periods"]], [1, 0, 0, 0])

    def test_scopes_and_gaps(self):
        self.import_data(DATA)
        for filters in ("&student_id=1", "&department_id=1&class_id=1&section_id=1&subject_id=1&student_id=1"):
            rows = self.get("trends", filters=filters)["periods"]
            self.assertEqual([r["average_marks"] for r in rows], [0, 60, None, 20])
            self.assertEqual(rows[-1]["direction"], "Insufficient history")
            self.assertEqual(rows[2]["valid_marks"], 0)
        self.assertEqual(self.get("trends", filters="&subject_id=2")["observations"], 1)
        self.assertEqual(self.get("trends", filters="&student_id=1&subject_id=2")["observations"], 0)
        result = self.get("trends", filters="&period_id=2")
        self.assertEqual(result["mode"], "single_assessment")
        self.assertEqual(len(result["periods"]), 1)
        self.assertIsNone(result["periods"][0]["marks_change_pp"])
        self.get("trends", filters="&student_id=999", status=404)
        self.get("trends", filters="&period_id=999", status=404)

    def test_single_missing_and_isolation(self):
        self.import_data()
        missing = self.get("trends", filters="&student_id=3")["periods"][-1]
        self.assertIsNone(missing["average_marks"])
        self.assertEqual(missing["average_attendance"], 70)
        revision = self.revision(1, exclude=[1])
        self.assertEqual(self.get("trends", revision)["observations"], 4)
        self.assertEqual(self.get("trends")["observations"], 5)
        other = self.import_data(test_analytics.HEADER + DATA.splitlines()[1] + b"\n")
        self.assertEqual(len(self.get("trends", other)["periods"]), 1)
        self.get("trends", (1, other[1]), status=404)
        self.get("trends", other, "&student_id=1", status=404)

    def test_many_periods(self):
        data = "".join(f"{s:03},Learner {s},Arts,A,N,Music,Exam {p},{s},100,80\n"
                       for p in range(100) for s in range(100))
        scope = self.import_data(test_analytics.HEADER + data.encode())
        start = perf_counter()
        result = self.get("trends", scope)
        print(f"10k rows, 100 periods, grouped HTTP read {perf_counter()-start:.3f}s")
        self.assertEqual(len(result["periods"]), 100)
        self.assertTrue(all(r["average_marks"] == 49.5 and r["passed"] == 60 for r in result["periods"]))
