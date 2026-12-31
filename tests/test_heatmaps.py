"""Exercise heatmaps using only disposable SQLite databases and fictional sources."""
from io import BytesIO
import unittest

from PIL import Image

from tests import test_analytics, test_reliability, test_uploads


class HeatmapTests(unittest.TestCase):
    start = test_uploads.start_server
    setUp = test_uploads.UploadTests.setUp
    http = test_uploads.UploadTests.http
    upload = test_uploads.UploadTests.upload
    import_data = test_analytics.AnalyticsTests.import_data
    revision = test_analytics.AnalyticsTests.revision

    def get(self, kind, dataset=1, version=1, filters="", png=False, status=200):
        url = f"/api/datasets/{dataset}/heatmaps/{kind}" + ("/image" if png else "")
        return self.http(url+f"?version_id={version}"+filters, binary=png, status=status)

    def test_means_and_filters(self):
        self.import_data(test_analytics.SMALL + b"001,Sam,Arts,Year A,North,Drawing,June,9,10,70\n")
        data = self.get("student-subject")
        self.assertEqual(data["rows"], ["003 · Jo","001 · Sam","002 · Sam"])
        self.assertEqual(data["columns"], ["Drawing","Music"])
        self.assertEqual(data["cells"][1][0]["value"],45)
        self.assertEqual(data["cells"][1][0]["count"],2)
        self.assertIsNone(data["cells"][0][1]["value"])
        self.assertEqual(data["cells"][0][1]["count"],0)
        periods = self.get("subject-period")
        self.assertEqual(periods["columns"],["May","June"])
        self.assertEqual(periods["cells"][0][0]["value"],25)
        self.assertEqual(periods["cells"][1][1]["value"],85)
        self.assertEqual(periods["cells"][1][1]["count"],2)
        self.assertIsNone(periods["cells"][1][0]["value"])
        filtered = self.get("student-subject", filters="&department_id=1&class_id=1&section_id=1&subject_id=1&period_id=1")
        self.assertEqual(filtered["cells"],[[dict(count=1,value=0,reason=None)]])
        self.assertEqual(self.get("subject-period",filters="&section_id=999")["cells"],[])
        self.get("student-subject",filters="&row_page=0",status=422)
        self.get("student-subject",filters="&row_page=2",status=404)

    def test_correlation_evidence(self):
        self.import_data()
        result = self.get("correlation")
        self.assertEqual(result["rows"],["Marks (%)","Attendance (%)"])
        self.assertEqual(result["cells"][0][1],dict(count=3,value=1,reason=None))
        self.assertEqual(result["cells"][0][0]["count"],4)
        self.assertEqual(result["cells"][1][1]["count"],4)
        single = self.get("correlation",filters="&period_id=2")["cells"][0][1]
        self.assertEqual(single["count"],1)
        self.assertIsNone(single["value"])
        self.assertIn("two",single["reason"])
        self.revision(1,edits={"1":{"attendance":"50"},"3":{"attendance":"50"}})
        constant = self.get("correlation",version=2)["cells"][0][1]
        self.assertIsNone(constant["value"])
        self.assertIn("constant",constant["reason"])
        self.revision(1,edits={str(n):{"attendance":""} for n in range(1,6)})
        only = self.get("correlation",version=3)
        self.assertEqual(only["rows"],["Marks (%)"])
        self.assertIn("Fewer",only["description"])
        self.revision(1,edits={"1":{"attendance":"100"},"3":{"attendance":"20"}})
        self.assertEqual(self.get("correlation",version=4)["cells"][0][1]["value"],-1)

    def test_isolation_and_pages(self):
        self.import_data()
        self.revision(1,exclude=[1])
        self.import_data(test_reliability.large_csv())
        for kind in ["student-subject","subject-period","correlation"]:
            self.get(kind,dataset=2,version=1,status=404)
            self.get(kind,dataset=1,version=3,png=True,status=404)
        self.assertEqual(self.get("subject-period",version=2)["cells"][0][0]["value"],50)
        first = self.get("student-subject",2,3)
        last = self.get("student-subject",2,3,"&row_page=67")
        self.assertEqual(first["row_pages"],67)
        self.assertEqual(len(last["rows"]),10)
        self.assertFalse(set(first["rows"]) & set(last["rows"]))

    def test_png(self):
        self.import_data()
        for kind,filters in [("student-subject",""),("subject-period",""),("correlation",""),
                             ("student-subject","&period_id=999"),("correlation","&section_id=2")]:
            with self.subTest(kind=kind,filters=filters):
                content = self.get(kind,filters=filters,png=True)
                with Image.open(BytesIO(content)) as img:
                    self.assertEqual(img.format,"PNG")
                    self.assertGreater(img.width,800)
                    self.assertGreater(len(img.convert("RGB").getcolors(500000)),100)
                    if kind=="student-subject" and not filters:
                        colors = {rgb for _,rgb in img.convert("RGB").getcolors(500000)}
                        self.assertIn((225,229,236),colors)  # missing
                        self.assertIn((239,246,255),colors)  # 0%
