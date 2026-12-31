"""Fictional, temporary HTTP checks for automatic insights."""
import unittest
from tests import test_analytics, test_uploads, test_trends, test_screening


class InsightTests(unittest.TestCase):
    start = test_uploads.start_server
    setUp = test_uploads.UploadTests.setUp
    http = test_uploads.UploadTests.http
    upload = test_uploads.UploadTests.upload
    import_data = test_analytics.AnalyticsTests.import_data
    revision = test_analytics.AnalyticsTests.revision
    get = test_analytics.AnalyticsTests.get
    threshold = test_analytics.AnalyticsTests.threshold

    def test_subjects_correlation_and_screening(self):
        self.import_data()
        data = self.get("insights")
        self.assertEqual(data, self.get("insights"))
        evidence = {f["topic"]: f["evidence"] for f in data["findings"]}
        self.assertIn("Music 85.0% (2 scored)", evidence["Strongest subjects"])
        self.assertIn("Drawing 25.0% (2 scored)", evidence["Weakest subjects"])
        self.assertIn("3 complete pairs", evidence["Attendance and marks"])
        self.assertIn("r = 1.0", evidence["Attendance and marks"])
        self.assertIn("1 lack marks", evidence["Evidence coverage"])
        self.assertEqual(data["summary"]["pass_rate"], 75)
        self.assertEqual(data["distribution"]["Insufficient Data"], 1)
        self.threshold(90)
        self.assertEqual(self.get("insights")["summary"]["pass_rate"], 25)

    def test_history_missing_and_isolation(self):
        self.import_data(test_trends.DATA)
        evidence = {f["topic"]: f["evidence"] for f in self.get("insights")["findings"]}
        self.assertIn("+20.0 pp", evidence["Improving"])
        self.assertIn("-40.0 pp", evidence["Declining"])
        self.assertIn("+0.0 pp", evidence["Unchanged"])
        selected = self.get("insights", filters="&student_id=1&period_id=1")
        self.assertEqual(selected["summary"]["average_marks"], 0)
        self.assertIn("Insufficient history", [f["topic"] for f in selected["findings"]])
        self.assertIn("At least two", str(selected["findings"]))
        empty = self.get("insights", filters="&subject_id=2&student_id=1")
        self.assertEqual(empty["findings"][0]["topic"], "No evidence")
        rev = self.revision(1, exclude=[1])
        self.assertEqual(self.get("insights", rev)["summary"]["observations"], 4)
        other = self.import_data(test_screening.DATA)
        self.get("insights", (1, other[1]), status=404)
        self.get("insights", other, "&student_id=1", status=404)
        self.get("insights", filters="&student_id=0", status=422)
