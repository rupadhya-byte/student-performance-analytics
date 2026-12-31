from pathlib import Path
import sqlite3
import tempfile
import unittest

from backend.database import connection, initialize
from backend.repository import Repository, create_dataset


def seed(db):
    repo = Repository(db, create_dataset(db, "O'Brien.csv", {"id": "roll"}, b"raw"))
    add = repo.add
    dept = add("departments", name="Arts")
    course = add("classes", department_id=dept, name="Year 1")
    return repo, dict(
        section_id=add("sections", class_id=course, name="A"),
        student_id=add("students", identifier="001", name="Lee"),
        subject_id=add("subjects", name="History"),
        period_id=add("periods", name="Final", position=2),
        original_id=add("original_records", row_number=1, payload={"score": "invalid"}),
        version_id=add("clean_versions", revision=1),
    )


class DatabaseTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory(dir=Path(__file__).resolve().parents[1])
        self.addCleanup(folder.cleanup)
        self.path = Path(folder.name) / "test.sqlite3"

    def test_upgrade(self):
        with connection(self.path) as db:
            db.execute("CREATE TABLE app_metadata(key TEXT PRIMARY KEY,value TEXT NOT NULL)")
            db.execute("INSERT INTO app_metadata VALUES('custom','preserved')")
        initialize(self.path)
        initialize(self.path)
        with connection(self.path, readonly=True) as db:
            self.assertEqual(dict(db.execute("SELECT * FROM app_metadata")),
                             {"custom": "preserved", "application": "Student Tracker"})
            self.assertEqual(db.execute("PRAGMA user_version").fetchone(), (1,))

    def test_failed_upgrade_is_atomic(self):
        with connection(self.path) as db:
            db.execute("CREATE TABLE students(id INTEGER)")
        with self.assertRaises(sqlite3.OperationalError):
            initialize(self.path)
        with connection(self.path, readonly=True) as db:
            self.assertEqual(db.execute("SELECT name FROM sqlite_master").fetchall(), [("students",)])

    def test_rollback(self):
        initialize(self.path)
        with self.assertRaises(sqlite3.IntegrityError):
            with connection(self.path) as db:
                repo, keys = seed(db)
                repo.set_threshold("pass", 101)
        with connection(self.path, readonly=True) as db:
            self.assertEqual(db.execute("SELECT * FROM datasets").fetchall(), [])

    def test_versions_and_persistence(self):
        initialize(self.path)
        with connection(self.path) as db:
            repo, keys = seed(db)
            repo.add("clean_records", **keys)
            v2 = repo.add("clean_versions", revision=2, review_notes="Checked paper")
            rid = repo.add("clean_records", **dict(keys, version_id=v2), marks=20, maximum=25)
            repo.add("attendance", record_id=rid, percentage=85)
            repo.set_threshold("pass", 40)
            repo.set_threshold("pass", 45)
            note = repo.add("interventions", student_id=keys["student_id"], notes="Let's meet", status="open")
            self.assertEqual(repo.update_follow_up(note, "in_progress", "2027-02-28"), 1)
        initialize(self.path)
        with connection(self.path, readonly=True) as db:
            r = Repository(db, repo.dataset_id)
            self.assertEqual(r.results(v2), [("001","Lee","History","Final",20,25,85)])
            self.assertEqual(r.results(keys["version_id"])[0][-3:], (None,None,None))
            self.assertIn("invalid", r.rows("original_records")[0][-1])
            self.assertEqual(r.rows("thresholds")[0][-1], 45)
            self.assertEqual(r.rows("interventions")[0][3:6], ("Let's meet","2027-02-28","in_progress"))
            self.assertEqual(db.execute("PRAGMA foreign_key_check").fetchall(), [])

    def test_isolation(self):
        initialize(self.path)
        with connection(self.path) as db:
            a, keys = seed(db)
            b, other = seed(db)
            for key in keys:
                with self.subTest(key=key), self.assertRaises(sqlite3.IntegrityError):
                    a.add("clean_records", **dict(keys, **{key: other[key]}))
            rid = a.add("clean_records", **keys)
            with self.assertRaises(sqlite3.IntegrityError):
                b.add("attendance", record_id=rid, percentage=10)
            with self.assertRaises(sqlite3.IntegrityError):
                b.add("interventions", student_id=keys["student_id"], notes="Review", status="open")
            self.assertEqual(b.results(keys["version_id"]), [])
            self.assertEqual(b.rows("clean_records"), [])
            self.assertEqual(b.update_follow_up(999, "closed", None), 0)

    def test_constraints(self):
        initialize(self.path)
        with connection(self.path) as db:
            r, keys = seed(db)
            for score, maximum in [(-1,10),(11,10),(0,0),(1,None),("bad",10)]:
                with self.assertRaises(sqlite3.IntegrityError):
                    r.add("clean_records", **keys, marks=score, maximum=maximum)
            rid = r.add("clean_records", **keys, marks=0, maximum=10)
            with self.assertRaises(sqlite3.IntegrityError):
                r.add("clean_records", **keys)
            with self.assertRaises(sqlite3.IntegrityError):
                r.add("attendance", record_id=rid, percentage=101)
            for status, date in [("invalid",None),("open","2027-02-29")]:
                with self.assertRaises(sqlite3.IntegrityError):
                    r.add("interventions", student_id=keys["student_id"], notes="Review",
                          status=status, follow_up=date)
            for sql in ["DELETE FROM original_records", "UPDATE original_records SET payload='{}'",
                        "UPDATE datasets SET source_file=NULL"]:
                with self.assertRaises(sqlite3.IntegrityError):
                    db.execute(sql)
            with self.assertRaises(ValueError):
                r.add("subjects", **{"name) VALUES (?)": "bad"})
