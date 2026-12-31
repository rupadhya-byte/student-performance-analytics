import csv
import hashlib
import io
import json
import unicodedata
from pathlib import Path

from fastapi import APIRouter, Form, UploadFile
from fastapi.responses import FileResponse, Response
from pydantic import ValidationError

from .database import connection
from .intake import FIELDS, Mapping, parse, require
from .quality import Approval, Review, evaluate
from .repository import Repository, create_dataset
from .schemas import Id
from .services import scoped

SAMPLES = Path(__file__).resolve().parents[1] / "samples"


def persist(repo, plan):
    report = evaluate(repo, plan)
    require(plan.confirmed and plan.token == report["token"], "Review these decisions before confirming.", 409)
    require(report["retained"] and not report["blocked"], "Resolve all errors and retain at least one row.", 409)
    versions = repo.rows("clean_versions")
    require(not any(plan.token in v["review_notes"] for v in versions), "Revision already saved.", 409)
    revision = max((v["revision"] for v in versions), default=0) + 1
    version_id = repo.add("clean_versions", revision=revision, review_notes=plan.model_dump_json())
    originals = {r["row_number"]: r["id"] for r in repo.rows("original_records")}
    caches = {}
    for table, fields in {"departments": ("name",), "classes": ("department_id","name"),
                          "sections": ("class_id","name"), "students": ("identifier",),
                          "subjects": ("name",), "periods": ("name",)}.items():
        caches[table] = {tuple(row[k] for k in fields): row["id"] for row in repo.rows(table)}

    def lookup(table, **values):
        key = tuple(values.values())
        if key not in caches[table]:
            if table == "students":
                values["name"] = r["name"]
            if table == "periods":
                values["position"] = len(caches[table])
            caches[table][key] = repo.add(table, **values)
        return caches[table][key]

    for row in report["rows"]:
        if row["excluded"]:
            continue
        r = row["proposed"]
        dept = lookup("departments", name=r["department"])
        course = lookup("classes", department_id=dept, name=r["class"])
        record = repo.add("clean_records", version_id=version_id, original_id=originals[row["row"]],
                          student_id=lookup("students", identifier=r["student_id"]),
                          section_id=lookup("sections", class_id=course, name=r["section"]),
                          subject_id=lookup("subjects", name=r["subject"]),
                          period_id=lookup("periods", name=r["period"]),
                          marks=float(r["marks"]) if r["marks"].strip() else None,
                          maximum=float(r["maximum"]))
        if r["attendance"].strip():
            repo.add("attendance", record_id=record, percentage=float(r["attendance"]))
    return dict(version_id=version_id, revision=revision, retained=report["retained"])


def spreadsheet_cell(value):
    """Keep formula-like labels literal, including after invisible formatting."""
    if isinstance(value, str):
        for character in value:
            if character.isspace() or unicodedata.category(character) in ("Cf", "Cc"):
                continue
            if character in "=+-@＝＋－＠":
                return "'" + value
            break
    return value


def export(repo, version_id):
    require(repo.find("clean_versions", version_id), "Version not found.", 404)
    records = repo.db.execute("""
        SELECT st.identifier, st.name, d.name, c.name, sec.name, sub.name, p.name,
               r.marks, r.maximum, a.percentage
        FROM clean_records r
        JOIN students st ON st.id=r.student_id
        JOIN sections sec ON sec.id=r.section_id
        JOIN classes c ON c.id=sec.class_id
        JOIN departments d ON d.id=c.department_id
        JOIN subjects sub ON sub.id=r.subject_id
        JOIN periods p ON p.id=r.period_id
        LEFT JOIN attendance a ON a.record_id=r.id AND a.dataset_id=r.dataset_id
        WHERE r.dataset_id=? AND r.version_id=? ORDER BY r.id
    """, (repo.dataset_id, version_id))
    stream = io.StringIO()
    writer = csv.writer(stream)
    writer.writerow(FIELDS)
    for row in records:
        writer.writerow([spreadsheet_cell(x) for x in row])
    return Response(stream.getvalue().encode("utf-8-sig"), media_type="text/csv",
                    headers={"Content-Disposition": f'attachment; filename="clean-{version_id}.csv"'})


def upload_router(path):
    router = APIRouter(tags=["Upload and quality"])

    @router.get("/upload", include_in_schema=False)
    def page():
        return FileResponse(SAMPLES.parent / "frontend/upload.html")

    @router.get("/samples/{filename}", include_in_schema=False)
    def sample(filename: str):
        require(filename in {"clean.csv","clean.xlsx","imperfect.csv","imperfect.xlsx"}, "Sample not found", 404)
        return FileResponse(SAMPLES / filename, filename=filename)

    @router.post("/api/uploads/preview")
    def preview(file: UploadFile):
        name, data, headers, rows = parse(file)
        return dict(filename=name, headers=headers, total=len(rows), preview=rows[:10])

    @router.post("/api/uploads/import", status_code=201)
    def import_rows(file: UploadFile, mapping: str = Form(...)):
        name, data, headers, rows = parse(file)
        try:
            config = Mapping.model_validate_json(mapping)
        except ValidationError:
            require(False, "Provide mapping JSON with columns and defaults.")
        config.validate_headers(headers)
        fingerprint = hashlib.sha256(data).hexdigest()
        meta = config.model_dump() | {"sha256": fingerprint}
        with connection(path()) as db:
            for dataset, saved in db.execute("SELECT id,mapping FROM datasets"):
                if json.loads(saved) == meta:
                    require(False, f"Already imported as dataset {dataset}.", 409)
            dataset = create_dataset(db, name, meta, data)
            repo = Repository(db, dataset)
            for number, row in enumerate(rows, 1):
                repo.add("original_records", row_number=number, payload=row)
        return dict(dataset_id=dataset, total=len(rows))

    @router.get("/api/datasets/{dataset_id}/quality")
    def quality(dataset_id: Id):
        with connection(path(), readonly=True) as db:
            return evaluate(scoped(db, dataset_id), Review())

    @router.post("/api/datasets/{dataset_id}/review")
    def review(dataset_id: Id, plan: Review):
        with connection(path(), readonly=True) as db:
            return evaluate(scoped(db, dataset_id), plan)

    @router.post("/api/datasets/{dataset_id}/clean-versions", status_code=201)
    def save(dataset_id: Id, plan: Approval):
        with connection(path()) as db:
            return persist(scoped(db, dataset_id), plan)

    @router.get("/api/datasets/{dataset_id}/clean-versions/{version_id}/export")
    def download(dataset_id: Id, version_id: Id):
        with connection(path(), readonly=True) as db:
            return export(scoped(db, dataset_id), version_id)

    return router
