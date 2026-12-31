"""Exercise the analytics API via real imports and a temporary database."""
import csv
import io
import json
from statistics import correlation, mean
import unittest
from urllib.request import Request

from backend import main
from backend.database import connection
from backend.intake import FIELDS
from backend.repository import Repository, create_dataset
from backend.uploads import SAMPLES
from tests import test_uploads

HEADER = b"ID,Name,Dept,Course,Section,Topic,Term,Result,Max,Attendance\n"
SMALL = HEADER + b"""001,Sam,Arts,Year A,North,Drawing,May,0,20,0
002,Sam,Arts,Year A,South,Drawing,May,10,20,50
001,Sam,Arts,Year A,North,Music,June,40,50,80
002,Sam,Arts,Year A,South,Music,June,9,10,
003,Jo,Arts,Year A,North,Music,June,,50,70
"""


class AnalyticsTests(unittest.TestCase):
    start = test_uploads.start_server
    setUp = test_uploads.UploadTests.setUp
    http = test_uploads.UploadTests.http
    upload = test_uploads.UploadTests.upload

    def import_data(self, data=SMALL, name="faculty.csv", **plan):
        headers = self.upload(data, name)["headers"]
        dataset = self.upload(data, name, {"columns": dict(zip(FIELDS, headers))})["dataset_id"]
        return self.revision(dataset, **plan)

    def revision(self, dataset, **plan):
        root = f"/api/datasets/{dataset}"
        token = self.http(root+"/review", plan)["token"]
        version = self.http(root+"/clean-versions", dict(**plan, token=token, confirmed=True), 201)
        return dataset, version["version_id"]

    def get(self, kind, scope=(1, 1), filters="", status=200):
        dataset, version = scope
        return self.http(f"/api/datasets/{dataset}/analytics/{kind}?version_id={version}"+filters,
                         status=status)

    def threshold(self, value):
        request = Request(self.base+"/api/datasets/1/thresholds/pass",
                          json.dumps({"percentage":value}).encode(), method="PUT",
                          headers={"Content-Type":"application/json"})
        with self.client.open(request, timeout=5) as r:
            self.assertEqual(r.status, 200)

    def test_profile_configured_pass_context(self):
        self.import_data()
        for limit, passed in [(80.5, 0), (80, 1), (0, 2)]:
            self.threshold(limit)
            profile = self.get("students/1")
            self.assertEqual(profile["threshold_source"], "configured")
            self.assertEqual(profile["pass_threshold"], limit)
            self.assertEqual(profile["summary"]["passed"], passed)

    def test_manual_class_and_thresholds(self):
        self.import_data()
        result = self.get("class")
        expected = dict(students=3, observations=5, valid_marks=4, valid_attendance=4,
                        average_marks=55, average_attendance=50, highest_marks=90, lowest_marks=0,
                        passed=3, pass_rate=75, threshold_source="demonstration_default", pass_threshold=40)
        for key, value in expected.items():
            self.assertEqual(result[key], value)
        self.assertEqual(list(result["marks_distribution"].values()), [1,0,1,0,2])
        self.threshold(80)
        self.assertEqual(self.get("class")["pass_rate"], 50)
        self.assertEqual(self.get("subjects")["subjects"][0]["pass_rate"], 0)
        self.assertEqual(self.get("students/1")["summary"]["passed"], 1)
        self.threshold(0)
        self.assertEqual(self.get("class")["pass_rate"], 100)
        self.assertEqual(self.get("class")["threshold_source"], "configured")

    def test_subjects_and_profile(self):
        self.import_data()
        report = self.get("subjects")
        self.assertEqual(report["strongest"], ["Music"])
        self.assertEqual(report["weakest"], ["Drawing"])
        self.assertEqual([s["average_marks"] for s in report["subjects"]], [25,85])
        self.assertEqual([s["pass_rate"] for s in report["subjects"]], [50,100])
        self.assertEqual(len(self.get("students",filters="&q=sAm")["students"]), 2)
        self.assertEqual(self.get("students",filters="&q=002")["students"][0]["student_id"], 2)
        self.assertEqual(self.get("students",filters="&q=.*")["students"], [])
        sam = self.get("students/1")
        self.assertEqual(sam["summary"]["average_marks"], 40)
        self.assertEqual(sam["strengths"], ["Music"])
        self.assertEqual(sam["weaknesses"], ["Drawing"])
        self.assertEqual([h["period"] for h in sam["history"]], ["May", "June"])
        self.assertEqual([h["difference_points"] for h in sam["history"]], [-25,-5])
        self.assertEqual(sam["history"][1]["class_average_attendance"], 75)
        self.assertIsNone(self.get("students/2")["history"][1]["attendance"])
        jo = self.get("students/3")
        self.assertIsNone(jo["history"][0]["score"])
        self.assertIsNone(jo["summary"]["pass_rate"])
        self.assertEqual(jo["class_summary"]["average_marks"], 85)
        self.assertEqual(jo["strengths"], [])

    def test_correlation_and_missing(self):
        self.import_data()
        data = self.get("attendance")
        self.assertEqual(data["pearson_r"], 1)
        self.assertEqual(data["valid_pairs"], 3)
        self.assertEqual(len(data["scatter"]), 3)
        self.assertEqual(sum(data["attendance_distribution"].values()),4)
        self.assertEqual(data["scatter"][0]["score"],0)
        one = self.get("attendance", filters="&period_id=2")
        self.assertIsNone(one["pearson_r"])
        self.assertIn("two",one["undefined_reason"])
        for values in [{"1":{"attendance":"50"},"3":{"attendance":"50"}},
                       {"1":{"marks":"10"},"3":{"marks":"25"}}]:
            scope = self.revision(1,edits=values)
            result = self.get("attendance",scope)
            self.assertIsNone(result["pearson_r"])
            self.assertIn("constant",result["undefined_reason"])
        scope = self.revision(1,edits={"1":{"attendance":"100"},"3":{"attendance":"20"}})
        self.assertEqual(self.get("attendance",scope)["pearson_r"],-1)

    def test_scope_and_empty(self):
        self.import_data(SMALL + b"004,Rae,Science,Year B,West,Optics,June,10,10,100\n")
        for name in ["department","class","section","subject","period"]:
            result = self.get("class",filters=f"&{name}_id=1")
            self.assertEqual(result["observations"],dict(section=3,subject=2,period=2).get(name,5))
        self.assertEqual(self.get("class",filters="&section_id=1&subject_id=1")["average_marks"],0)
        self.assertEqual(self.get("students/1")["class_summary"]["students"],3)
        self.get("students/1",filters="&section_id=2",status=404)
        old = self.get("class")
        next_scope = self.revision(1, exclude=[1])
        self.assertEqual(self.get("class",next_scope)["observations"],5)
        self.assertEqual(self.get("class"),old)
        other = self.import_data(SMALL)
        self.assertEqual(self.get("class",other)["students"],3)
        self.get("class",(1,other[1]),status=404)
        self.get("students/1",other,status=404)
        self.get("class",(999,1),status=404)
        self.get("class",filters="&class_id=-1",status=422)
        self.get("class",filters="&typo=2",status=422)
        self.http("/api/datasets/1/analytics/class",status=422)
        with connection(main.DATABASE) as db:
            dataset = create_dataset(db,"empty.csv")
            version = Repository(db,dataset).add("clean_versions", revision=1)
        for scope, filters in [((dataset,version),""), ((1,1),"&class_id=999")]:
            summary = self.get("class",scope,filters)
            self.assertEqual(summary["students"],0)
            self.assertIsNone(summary["average_marks"])
            self.assertIsNone(summary["average_attendance"])
            self.assertIsNone(summary["pass_rate"])
            self.assertEqual(self.get("subjects",scope,filters)["subjects"],[])
            self.assertEqual(self.get("students",scope,filters+"&q=Jo")["students"],[])
            self.assertEqual(self.get("attendance",scope,filters)["scatter"],[])

    def test_boundaries_and_ties(self):
        self.import_data(HEADER + b"""01,A,Arts,X,S,Viola,May,29,100,
01,A,Arts,X,S,Choir,May,58,200,
01,A,Arts,X,S,Bass,May,100,100,
01,A,Arts,X,S,Harp,May,100,100,
01,A,Arts,X,S,Piano,May,,100,
""")
        self.threshold(29)
        summary = self.get("class")
        self.assertEqual(summary["passed"],4)
        self.assertEqual(summary["marks_distribution"]["[80,100]"],2)
        self.assertEqual(summary["valid_attendance"],0)
        self.assertIsNone(summary["average_attendance"])
        report = self.get("subjects")
        self.assertCountEqual(report["strongest"], ["Bass","Harp"])
        self.assertCountEqual(report["weakest"], ["Viola","Choir"])
        self.assertEqual(self.get("attendance")["scatter"],[])
        self.assertEqual(self.get("subjects",filters="&subject_id=1")["strongest"],[])
        self.assertIsNone(self.get("students/1")["history"][0]["class_average_attendance"])

    def test_samples(self):
        for name in ["clean.csv","clean.xlsx","imperfect.csv","imperfect.xlsx"]:
            with self.subTest(name=name):
                plan = {}
                if name.startswith("imperfect"):
                    plan = dict(exclude=[901,902], edits={"3":{"marks":""},"4":{"attendance":""},"5":{"marks":"95"}})
                scope = self.import_data((SAMPLES/name).read_bytes(), name, **plan)
                rows = list(csv.DictReader(io.StringIO((SAMPLES/name.replace("xlsx","csv")).read_text())))
                rows = rows[:900]
                if plan:
                    rows[2]["Marks"],rows[3]["Attendance"],rows[4]["Marks"] = "","","95"
                marks = [int(r["Marks"]) for r in rows if r["Marks"]]
                pairs = [(int(r["Marks"]),int(r["Attendance"])) for r in rows if r["Marks"] and r["Attendance"]]
                summary = self.get("class",scope)
                self.assertEqual((summary["students"],summary["observations"]),(60,900))
                self.assertEqual(summary["valid_marks"],len(marks))
                self.assertAlmostEqual(summary["average_marks"],mean(marks),places=5)
                self.assertEqual(len(self.get("subjects",scope)["subjects"]),5)
                attendance = self.get("attendance",scope)
                self.assertEqual(attendance["valid_pairs"],len(pairs))
                self.assertAlmostEqual(attendance["pearson_r"],correlation(*zip(*pairs)),places=5)
                print(name, summary["average_marks"], summary["average_attendance"],
                      summary["pass_rate"], attendance["valid_pairs"],attendance["pearson_r"])
