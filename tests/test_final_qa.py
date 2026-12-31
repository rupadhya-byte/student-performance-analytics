"""Independent fixture totals for both file types and defensive import checks."""
import csv
import io
import unittest

from openpyxl import Workbook

from tests import test_analytics, test_uploads

ROWS = [
    ["001", "Ada", "Arts", "Studio", "X", "Design", "First", 0, 20, 100],
    ["002", "Sam", "Arts", "Studio", "Y", "Design", "First", 10, 20, 0],
    ["001", "Ada", "Arts", "Studio", "X", "Design", "Next", 80, 80, 50],
    ["003", "Kai", "Arts", "Studio", "X", "Clay", "Next", None, 10, 50],
]


def excel(rows):
    book = Workbook()
    book.active.append("Roll Person Unit Group Batch Module Exam Raw Scale Present".split())
    for row in rows:
        book.active.append(row)
    buffer = io.BytesIO()
    book.save(buffer)
    return buffer.getvalue()


class FinalQA(unittest.TestCase):
    start = test_uploads.start_server
    setUp = test_uploads.UploadTests.setUp
    http = test_uploads.UploadTests.http
    upload = test_uploads.UploadTests.upload
    import_data = test_analytics.AnalyticsTests.import_data
    revision = test_analytics.AnalyticsTests.revision
    get = test_analytics.AnalyticsTests.get

    def test_manual_cross_format(self):
        source = io.StringIO()
        csv.writer(source).writerows(ROWS)
        first = self.import_data(test_analytics.HEADER + source.getvalue().encode())
        other = [[*r[:2], "Computing", "Year 2", r[4], "Logic" if r[5]=="Design" else "Networks",
                  "Exam 1" if r[6]=="First" else "Exam 2", *r[7:]] for r in ROWS]
        second = self.import_data(excel(other), "other.xlsx")
        for scope, topic in [(first, "Design"), (second, "Logic")]:
            c = self.get("class", scope)
            for key, expected in dict(students=3, observations=4, valid_marks=3, valid_attendance=4,
                                      average_marks=50, average_attendance=50, lowest_marks=0,
                                      highest_marks=100, passed=2, pass_rate=66.666667).items():
                self.assertEqual(c[key], expected, key)
            # Centered attendance [50,-50,0] and scores [-50,0,50]: -2500 / 5000.
            pairs = self.get("attendance", scope)
            self.assertEqual((pairs["valid_pairs"], pairs["pearson_r"]), (3, -0.5))
            self.assertEqual(self.get("subjects", scope)["subjects"][0]["subject"], topic)
            rows = self.get("trends", scope)["periods"]
            self.assertEqual([r["average_marks"] for r in rows], [25, 100])
            self.assertEqual(rows[1]["marks_change_pp"], 75)
            self.assertEqual(rows[1]["marks_count_change"], -1)
            risk = self.get("insights", scope)["distribution"]
            self.assertEqual(risk, {"High Risk":0,"Needs Attention":1,"On Track":1,"Insufficient Data":1})
            root = f"/api/datasets/{scope[0]}"
            matrix = self.http(root+f"/heatmaps/correlation?version_id={scope[1]}")
            self.assertEqual(matrix["cells"][0][1]["value"], -0.5)
            sid = self.get("students", scope, "&q=001")["students"][0]["student_id"]
            self.assertEqual(self.get(f"students/{sid}", scope)["summary"]["average_marks"], 50)
            path = root+f"/students/{sid}/interventions"
            self.http(path, {"notes":"Fictional review","recommended_action":"Discuss work",
                             "follow_up":"2030-05-01","status":"open"}, 201)
            self.assertEqual(len(self.http(path)), 1)
        self.get("class", (first[0], second[1]), status=404)

    def test_literal_labels_and_source(self):
        name = "\u200b=Example"
        data = test_analytics.HEADER + f"007,{name},Arts,A,X,＋Practice,May,10,20,80\n".encode()
        self.import_data(data)
        root = "/api/datasets/1"
        text = self.http(root+"/clean-versions/1/export", binary=True).decode("utf-8-sig")
        row = list(csv.reader(io.StringIO(text)))[1]
        self.assertEqual((row[0], row[1], row[5]), ("007", "'"+name, "'＋Practice"))
        self.assertEqual(self.http(root+"/quality")["rows"][0]["original"]["name"], name)

    def test_file_validation(self):
        self.upload(test_uploads.SIMPLE, "../fiction.csv", status=422)
        self.upload(excel([ROWS[0][:7]+["=1+1", 20, 80]]), "formula.xlsx", status=422)
        self.upload(b"ID,Name\n1,\x00", "invalid.csv", status=422)
        self.assertEqual(self.http("/api/datasets"), [])
