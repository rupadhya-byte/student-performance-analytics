"""Run the full workspace after real browser sign-in."""
from pathlib import Path
import unittest

from backend import main
from tests import test_analytics, test_uploads, test_screening, test_reliability
from tests.auth_client import browser_session


class WorkspaceTest(unittest.TestCase):
    start = test_uploads.start_server
    setUp = test_uploads.UploadTests.setUp
    http = test_uploads.UploadTests.http
    upload = test_uploads.UploadTests.upload
    import_data = test_analytics.AnalyticsTests.import_data
    revision = test_analytics.AnalyticsTests.revision

    def test_navigation(self):
        self.exercise("C:/Program Files/Google/Chrome/Application/chrome.exe")

    def test_edge(self):
        edge = Path("C:/Program Files (x86)/Microsoft/Edge/Application/msedge.exe")
        if not edge.is_file():
            self.skipTest("Edge unavailable")
        self.exercise(str(edge))

    def exercise(self, browser):
        with browser_session(self.base, self.account, browser) as (run, profile):
            run("empty")
            self.import_data(test_screening.DATA)
            self.revision(1, exclude=[1])
            self.import_data(test_analytics.SMALL)
            self.import_data(test_reliability.workbook(),"design.xlsx")
            self.revision(3,exclude=[3])
            run("loaded", str(profile))
            big_file = main.DATABASE.parent / "large.csv"
            big_file.write_bytes(test_reliability.large_csv())
            sample = main.ROOT / "samples" / "clean.xlsx"
            run("files", str(big_file), str(sample))
            self.server.should_exit = True
            self.worker.join(10)
            self.assertFalse(self.worker.is_alive())
            self.start()
            root = "/api/datasets/1"
            self.assertEqual(len(self.http("/api/datasets")), 5)
            self.assertEqual(self.http("/api/datasets/4/analytics/class?version_id=6")["observations"],10000)
            self.assertEqual(self.http("/api/datasets/5/analytics/class?version_id=7")["observations"],900)
            self.assertEqual(len(self.http(root+"/clean-versions")), 2)
            self.assertEqual(self.http(root+"/analytics/class?version_id=1")["pass_threshold"],51)
            history = self.http(root+"/students/1/interventions")
            self.assertEqual(len(history),1)
            self.assertEqual(history[0]["notes"],"Fictional review")
            self.assertEqual(history[0]["recommended_action"],"=Practice <b>fictional</b>")
            self.assertEqual(history[0]["status"],"closed")
            self.assertEqual(self.http("/api/datasets/3/analytics/class?version_id=5")["average_marks"],75)
