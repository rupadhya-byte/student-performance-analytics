"""Keep each dataset lookup and its dependent queries in one transaction."""
import json
import sqlite3

from fastapi import HTTPException

from .database import connection
from .repository import Repository


def datasets(path, dataset_id=None):
    sql = "SELECT id,filename,imported_at,mapping FROM datasets"
    with connection(path, readonly=True) as db:
        db.row_factory = sqlite3.Row
        if dataset_id is None:
            rows = db.execute(sql + " ORDER BY id")
        else:
            rows = db.execute(sql + " WHERE id=?", (dataset_id,))
        result = [dict(row) | {"mapping": json.loads(row["mapping"])} for row in rows]
        if dataset_id is None:
            return result
        if not result:
            raise HTTPException(404, "Dataset not found")
        return result[0]


def scoped(db, dataset_id):
    db.row_factory = sqlite3.Row
    if not db.execute("SELECT 1 FROM datasets WHERE id=?", (dataset_id,)).fetchone():
        raise HTTPException(404, "Dataset not found")
    return Repository(db, dataset_id)


def collection(path, dataset_id, table):
    with connection(path, readonly=True) as db:
        rows = [dict(row) for row in scoped(db, dataset_id).rows(table)]
        if table == "periods":
            rows.sort(key=lambda row: row["position"])
        return rows


def workspace(path, dataset_id, version_id):
    """Only offer academic options represented by this revision's cleaned rows."""
    with connection(path, readonly=True) as db:
        scoped(db, dataset_id)
        versions = [dict(row) for row in db.execute(
            "SELECT id,revision FROM clean_versions WHERE dataset_id=? ORDER BY revision", (dataset_id,)
        )]
        if version_id is None and versions:
            version_id = versions[-1]["id"]
        if version_id is not None and not any(v["id"] == version_id for v in versions):
            raise HTTPException(404, "Cleaned version not found in dataset")
        options = {name: {} for name in ("departments", "classes", "sections", "subjects", "periods")}
        rows = db.execute("""
            SELECT DISTINCT d.id,d.name,c.id,c.name,s.id,s.name,b.id,b.name,p.id,p.name,p.position
            FROM clean_records r
            JOIN sections s ON s.id=r.section_id AND s.dataset_id=r.dataset_id
            JOIN classes c ON c.id=s.class_id AND c.dataset_id=r.dataset_id
            JOIN departments d ON d.id=c.department_id AND d.dataset_id=r.dataset_id
            JOIN subjects b ON b.id=r.subject_id AND b.dataset_id=r.dataset_id
            JOIN periods p ON p.id=r.period_id AND p.dataset_id=r.dataset_id
            WHERE r.dataset_id=? AND r.version_id=? ORDER BY p.position,d.name,c.name,s.name,b.name
        """, (dataset_id, version_id))
        for dept, dn, course, cn, section, sn, subject, bn, period, pn, _ in rows:
            options["departments"][dept] = dict(id=dept, name=dn)
            options["classes"][course] = dict(id=course, name=cn, department_id=dept)
            options["sections"][section] = dict(id=section, name=sn, class_id=course, department_id=dept)
            options["subjects"][subject] = dict(id=subject, name=bn)
            options["periods"][period] = dict(id=period, name=pn)
        return dict(versions=versions, version_id=version_id,
                    options={key: list(items.values()) for key, items in options.items()})


def student(path, dataset_id, student_id):
    with connection(path, readonly=True) as db:
        repo = scoped(db, dataset_id)
        row = repo.find("students", student_id)
        if not row:
            raise HTTPException(404, "Student not found in dataset")
        return dict(row)


def records(path, dataset_id, query):
    with connection(path, readonly=True) as db:
        repo = scoped(db, dataset_id)
        if not repo.find("clean_versions", query.version_id):
            raise HTTPException(404, "Cleaned version not found in dataset")
        filters = query.model_dump(exclude_none=True, exclude={"page", "page_size"})
        total, items = repo.record_page(filters, query.page, query.page_size)
        return dict(page=query.page, page_size=query.page_size, total=total, items=items)


def save_threshold(path, dataset_id, criterion, percentage):
    with connection(path) as db:
        repo = scoped(db, dataset_id)
        repo.set_threshold(criterion, percentage)
        return dict(db.execute(
            "SELECT * FROM thresholds WHERE dataset_id=? AND criterion=?",
            (dataset_id, criterion)
        ).fetchone())
