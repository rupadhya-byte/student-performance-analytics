"""Screen fictional, reviewed results over HTTP. Never write to the real database."""
import json
import unittest
from urllib.error import HTTPError
from urllib.request import Request

from backend import main
from backend.database import connection
from backend.repository import Repository
from tests import test_analytics, test_uploads

DATA = test_analytics.HEADER + b"""001,Alex,Arts,A,X,Music,May,0,20,0
001,Alex,Arts,A,X,Design,June,40,50,80
002,Alex,Arts,A,Y,Music,May,4,10,80
003,Ren,Arts,A,X,Music,May,12,20,74
004,Kim,Arts,A,Y,Music,May,4,10,70
004,Kim,Arts,A,Y,Design,June,30,50,80
005,Ari,Arts,A,Y,Music,May,,20,0
006,Bo,Science,B,Z,Physics,May,0,20,
"""
ROOT = "/api/datasets/1"
LIST = ROOT + "/students/1/interventions"
BODY = dict(notes="Discussed Kai's study plan.", recommended_action="Offer practice time.", follow_up="2028-02-29")


class ScreeningTests(unittest.TestCase):
    start = test_uploads.start_server
    http = test_uploads.UploadTests.http
    upload = test_uploads.UploadTests.upload
    import_data = test_analytics.AnalyticsTests.import_data
    revision = test_analytics.AnalyticsTests.revision

    def setUp(self):
        test_uploads.UploadTests.setUp(self)
        self.import_data(DATA)

    def write(self, method, path, body, expected=200):
        req = Request(self.base+path, data=json.dumps(body).encode(), method=method,
                      headers={"Content-Type":"application/json"})
        try:
            response = self.client.open(req, timeout=10)
        except HTTPError as exc:
            response = exc
        with response:
            result = json.load(response)
            self.assertEqual(response.status, expected, result)
            return result

    def risk(self, suffix=""):
        return self.http(ROOT+"/risk?version_id=1"+suffix)

    def test_evidence(self):
        report = self.risk()
        self.assertEqual(report["total_students"],6)
        self.assertEqual(report["requiring_support"],3)
        self.assertEqual(report["distribution"],{"High Risk":1,"Needs Attention":2,
                                                  "On Track":1,"Insufficient Data":2})
        people = {s["student_id"]:s for s in report["students"]}
        self.assertEqual(len(people),6)
        self.assertEqual(people[1]["average_marks"],40)
        self.assertEqual(people[1]["average_attendance"],40)
        self.assertEqual(people[1]["observations"],2)
        self.assertEqual(people[1]["category"],"High Risk")
        self.assertEqual(len(people[1]["suggestions"]),2)
        self.assertIn("practice", people[2]["suggestions"][0])
        self.assertIn("attendance", people[3]["suggestions"][0])
        self.assertEqual(people[4]["category"],"On Track")
        self.assertEqual((people[4]["average_marks"],people[4]["average_attendance"]),(50,75))
        self.assertIsNone(people[5]["average_marks"])
        self.assertEqual(people[5]["average_attendance"],0)
        self.assertEqual(people[6]["valid_attendance"],0)
        self.assertEqual(people[6]["valid_marks"],1)
        for key, person in people.items():
            single = self.http(ROOT+f"/risk/students/{key}?version_id=1")
            self.assertEqual(person,single["student"])
            self.assertEqual(len(person["reasons"]),2)
            self.assertTrue(person["suggestions"])
        self.assertEqual(self.http(LIST),[])

    def test_filters(self):
        self.assertEqual(self.risk("&q=ALex")["matched_students"],2)
        self.assertEqual(self.risk("&q=001&category=High%20Risk")["matched_students"],1)
        self.assertEqual(self.risk("&q=001&category=On%20Track")["matched_students"],0)
        self.assertEqual(self.risk("&q=nope")["total_students"],6)
        for key,count in dict(department=5, class_id=5, section=2, subject=5, period=6).items():
            field = key if key=="class_id" else key+"_id"
            self.assertEqual(self.risk("&"+field+"=1")["total_students"],count)
        one = self.risk("&section_id=1&period_id=2")
        self.assertEqual(one["total_students"],1)
        self.assertEqual(one["students"][0]["category"],"On Track")
        empty = self.risk("&section_id=999")
        self.assertEqual(sum(empty["distribution"].values()),0)
        self.assertEqual(empty["students"],[])
        self.http(ROOT+"/risk/students/1?version_id=1&section_id=2",status=404)
        self.http(ROOT+"/risk?version_id=1&category=Unknown",status=422)
        self.http(ROOT+"/risk",status=422)
        self.http(ROOT+"/risk?version_id=1&student_id=1",status=422)
        _,version = self.revision(1, exclude=[1])
        self.assertEqual(self.http(ROOT+f"/risk?version_id={version}")["distribution"]["High Risk"],0)
        self.assertEqual(self.risk()["distribution"]["High Risk"],1)

    def test_thresholds(self):
        original = self.risk()
        self.assertEqual(original["thresholds"]["risk_marks"]["source"],"demonstration_default")
        self.write("PUT",ROOT+"/thresholds/pass",{"percentage":90})
        self.assertEqual(self.risk(),original)
        self.write("PUT",ROOT+"/thresholds/risk_marks",{"percentage":40})
        self.assertEqual(self.risk()["distribution"]["High Risk"],0)
        self.write("PUT",ROOT+"/thresholds/risk_attendance",{"percentage":40})
        current = self.risk()
        self.assertEqual(current["distribution"]["On Track"],4)
        self.assertEqual(current["thresholds"]["risk_attendance"]["source"],"configured")
        self.write("PUT",ROOT+"/thresholds/risk_marks",{"percentage":0})
        self.assertEqual(self.risk()["distribution"]["Insufficient Data"],2)
        for bad in [-1,101,True,"50"]:
            self.write("PUT",ROOT+"/thresholds/risk_marks",{"percentage":bad},422)

    def test_follow_up_and_restart(self):
        initial = self.http(LIST,BODY,201)
        self.assertEqual(initial["status"],"open")
        self.assertEqual(initial["notes"],BODY["notes"])
        self.assertEqual(initial["recommended_action"],BODY["recommended_action"])
        url = LIST+"/1"
        changed = self.write("PATCH",url,dict(status="in_progress"))
        self.assertEqual(changed,initial | dict(status="in_progress"))
        changed = self.write("PATCH",url,dict(follow_up="2028-03-01"))
        self.assertEqual(changed["status"],"in_progress")
        closed = self.write("PATCH",url,dict(status="closed"))
        self.assertEqual(closed["follow_up"],"2028-03-01")
        second = self.http(LIST,BODY | dict(notes="Reviewed work."),201)
        self.write("PUT",ROOT+"/thresholds/risk_marks",dict(percentage=10))
        self.server.should_exit=True
        self.worker.join(10)
        self.assertFalse(self.worker.is_alive())
        self.start()
        self.assertEqual(self.http(LIST),[second,closed])
        self.assertEqual(self.risk()["thresholds"]["risk_marks"]["percentage"],10)

    def test_rejections_and_legacy_notes(self):
        with connection(main.DATABASE) as db:
            Repository(db,1).add("interventions",student_id=1,notes="Legacy text",status="open")
        old = self.http(LIST)[0]
        self.assertEqual(old["notes"],"Legacy text")
        self.assertIsNone(old["recommended_action"])
        for bad in [dict(status="pending"),dict(status=None),dict(follow_up="2027-02-29"),
                    dict(follow_up="2028-13-01"),dict(follow_up=0),dict(follow_up=None),
                    dict(follow_up="2028-W01-1"),dict(dataset_id=2)]:
            self.http(LIST,BODY | bad,422)
            self.write("PATCH",LIST+"/1",bad,422)
        for field in ["notes","recommended_action"]:
            self.http(LIST,BODY | {field:"  "},422)
        self.write("PATCH",LIST+"/1",{},422)
        self.write("PATCH",LIST+"/1",dict(notes="overwrite"),422)
        self.assertEqual(self.http(LIST),[old])

    def test_isolation(self):
        ds,version = self.import_data(DATA.replace(b"Music",b"Poetry"))
        other = f"/api/datasets/{ds}"
        self.http(ROOT+f"/risk?version_id={version}",status=404)
        self.http(other+f"/risk/students/1?version_id={version}",status=404)
        self.write("PUT",ROOT+"/thresholds/risk_marks",{"percentage":0})
        self.assertEqual(self.http(other+f"/risk?version_id={version}")["thresholds"]["risk_marks"]["percentage"],50)
        record = self.http(LIST,BODY,201)
        self.http(other+"/students/1/interventions",BODY,404)
        self.http(other+"/students/1/interventions",status=404)
        for url in [other+"/students/7/interventions",ROOT+"/students/2/interventions"]:
            self.assertEqual(self.http(url),[])
            self.write("PATCH",url+"/1",dict(status="closed"),404)
        self.assertEqual(self.http(LIST),[record])
