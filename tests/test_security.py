"""No real accounts or academic records. All requests go through the live gateway."""
from http.client import HTTPConnection
from contextlib import closing
import json
import secrets
import sqlite3
import unittest
from unittest.mock import patch

from backend import main, faculty
from tests import test_uploads


class SecurityTests(unittest.TestCase):
    start = test_uploads.start_server
    setUp = test_uploads.UploadTests.setUp

    def request(self, method, path, expected, *, body=None, headers=None):
        conn = HTTPConnection(self.base.split("//")[1], timeout=20)
        try:
            conn.request(method, path, json.dumps(body) if body is not None else None,
                         {"Content-Type":"application/json", **(headers or {})})
            result = conn.getresponse()
            data = result.read()
            self.assertEqual(result.status, expected, (method, path, result.status))
            self.assertIn("no-store", result.getheader("Cache-Control"))
            self.assertEqual(result.getheader("X-Content-Type-Options"), "nosniff")
            self.assertNotIn("Access-Control-Allow-Origin", result.headers)
            return data, result.headers
        finally:
            conn.close()

    def signin(self, account=None, expected=200, old=""):
        data, headers = self.request("POST", "/auth/login", expected, body=account or self.account,
                                     headers={"Origin":self.base, "Cookie":old})
        if expected != 200:
            self.assertNotIn("Set-Cookie",headers)
            return data,headers
        cookie = headers["Set-Cookie"]
        self.assertIn("HttpOnly",cookie)
        self.assertIn("SameSite=strict",cookie)
        self.assertNotIn("Domain=",cookie)
        return cookie.split(";")[0]

    def test_all_private_routes(self):
        for where in ["/", "/upload", "/docs"]:
            _, headers = self.request("GET", where, 303)
            self.assertEqual(headers["Location"],"/login")
        for path, operations in main.app.openapi()["paths"].items():
            for method in operations:
                self.request(method.upper(), path.replace("{dataset_id}", "1"), 303 if path=="/" else 401)
        for where in ["/openapi.json", "/samples/clean.csv", "/api/datasets/1/clean-versions/1/export",
                      "/api/datasets/1/heatmaps/correlation/image?version_id=1", "/auth/session",
                      "/reports/class.pdf", "/static/app.js"]:
            self.request("GET",where,401)
        cookie = self.signin()
        for where in ["/static/../data/tracker.sqlite3","/static/%2e%2e/data/faculty.sqlite3",
                      "/static/index.html","/backups/source.zip","/data/faculty.sqlite3",
                      "/verification/delivery/Class.pdf","/redoc","/auth/register"]:
            self.request("GET",where,404,headers={"Cookie":cookie})

    def test_origin_csrf_logout_and_rotation(self):
        for h in [{},{"Origin":"https://example.invalid"},{"Origin":"null"},
                  {"Origin":self.base,"Host":"example.invalid"}]:
            self.request("POST","/auth/login",403,body=self.account,headers=h)
        old = self.signin()
        token = self.signin(old=old)
        self.assertFalse(old == token)
        self.request("GET","/api/datasets",401,headers={"Cookie":old})
        headers = {"Cookie":token,"Origin":self.base}
        data, _ = self.request("GET","/auth/session",200,headers=headers)
        csrf = json.loads(data)["csrf"]
        for method, path in [("POST","/api/uploads/import"),("PUT","/api/datasets/1/thresholds/pass"),
                             ("PATCH","/api/datasets/1/students/1/interventions/1"),("POST","/auth/logout")]:
            self.request(method,path,403,headers=headers)
            self.request(method,path,403,headers=headers|{"X-CSRF-Token":"invalid"})
        headers["X-CSRF-Token"] = csrf
        self.request("POST","/auth/logout",403,headers=headers|{"Origin":"https://example.invalid"})
        self.request("POST","/auth/logout",200,headers=headers)
        self.request("GET","/api/datasets",401,headers=headers)

    def test_hashes_and_reset(self):
        db = main.auth_path()
        name, password = self.account["username"], self.account["password"]
        cookie = self.signin()
        with self.assertRaises(ValueError):
            faculty.configure(db, name, "short", reset=True)
        with self.assertRaises(ValueError):
            faculty.configure(db, "other", password)
        with closing(sqlite3.connect(db)) as conn:
            stored = conn.execute("SELECT verifier FROM faculty").fetchone()[0]
            self.assertTrue(stored.startswith("$argon2id$"))
            self.assertTrue(faculty.HASHER.verify(stored,password))
            self.assertFalse(password in stored)
            self.assertTrue(faculty.digest(cookie.split("=")[1]) in
                            {r[0] for r in conn.execute("SELECT digest FROM sessions")})
            faculty.configure(db,name,password,reset=True)
            self.assertFalse(stored==conn.execute("SELECT verifier FROM faculty").fetchone()[0])
            self.assertEqual(conn.execute("SELECT count(*) FROM sessions").fetchone()[0],0)
        self.request("GET","/auth/session",401,headers={"Cookie":cookie})
        long = secrets.token_urlsafe(300)
        faculty.configure(db,name,long,reset=True)
        self.signin(self.account,401)
        self.signin(self.account|{"password":long[:-1]},401)
        self.signin(self.account|{"password":long})

    def test_cooldown(self):
        wrong = self.account|{"password":secrets.token_urlsafe(32)}
        other = self.account|{"username":"' OR 1=1 --"}
        msg,_ = self.signin(wrong,401)
        self.assertEqual(self.signin(other,401)[0],msg)
        for _ in range(faculty.LIMIT-3):
            self.signin(wrong,401)
        _,headers = self.signin(wrong,429)
        self.assertGreater(int(headers["Retry-After"]),0)
        self.signin(self.account,429)
        with closing(sqlite3.connect(main.auth_path())) as conn, conn:
            conn.execute("UPDATE attempts SET until=1")
        self.signin()

    def test_expiry(self):
        for field in ("IDLE","ABSOLUTE"):
            cookie = self.signin()
            with patch.object(faculty,field,1), closing(sqlite3.connect(main.auth_path())) as conn:
                column = "seen" if field=="IDLE" else "issued"
                conn.execute("UPDATE sessions SET "+column+"="+column+"-2")
                conn.commit()
                self.request("GET","/auth/session",401,headers={"Cookie":cookie})
            self.request("GET","/api/datasets",401,headers={"Cookie":cookie})

    def test_local_cli(self):
        from backend.faculty import cli
        target = main.DATABASE.parent / "cli.sqlite3"
        first, second = secrets.token_urlsafe(32), secrets.token_urlsafe(32)
        for operation, password in (("setup", first), ("reset", second)):
            with patch.object(faculty,"PRIVATE",target), patch("sys.argv",["faculty",operation]), \
                 patch("sys.stdin.isatty",return_value=True), patch("builtins.input",return_value="Lecturer"), \
                 patch("getpass.getpass",side_effect=[password,password]), patch("builtins.print"):
                cli()
            self.assertTrue(bool(faculty.sign_in(target,self.base,"Lecturer",password,"")[0]))
        self.assertFalse(faculty.sign_in(target,self.base,"Lecturer",first,"")[0])

    def test_host_and_upload_limits(self):
        self.request("GET","/login",403,headers={"Host":"example.invalid"})
        self.request("POST","/auth/login",413,body={"username":"x","password":"x"*17000},
                     headers={"Origin":self.base})
        self.request("POST","/auth/login",415,body={},headers={"Origin":self.base,"Content-Type":"text/plain"})
        body,headers = self.request("GET","/login",200)
        self.assertIn(b"Faculty sign in",body)
        self.assertIn("frame-ancestors 'none'",headers["Content-Security-Policy"])
