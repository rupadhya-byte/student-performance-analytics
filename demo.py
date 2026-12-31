"""Run the existing app with a separate, persistent, fictional classroom."""
import hashlib
import io
import json
from datetime import date, timedelta

import pandas as pd
import uvicorn
from fastapi import UploadFile

from backend import main
from backend.database import connection, initialize
from backend.intake import FIELDS, Mapping, parse
from backend.interventions import PREFIX
from backend.quality import Approval, Review, evaluate
from backend.repository import create_dataset
from backend.services import scoped
from backend.uploads import SAMPLES, persist

DEMO = main.ROOT / "data" / "demonstration.sqlite3"


def reviewed(db, filename, content, review):
    file = UploadFile(io.BytesIO(content), filename=filename)
    _, raw, headers, rows = parse(file)
    mapping = Mapping(columns=dict(zip(FIELDS, headers, strict=True)))
    mapping.validate_headers(headers)
    meta = mapping.model_dump() | {"sha256": hashlib.sha256(raw).hexdigest()}
    repo = scoped(db, create_dataset(db, filename, meta, raw))
    for number, row in enumerate(rows, 1):
        repo.add("original_records", row_number=number, payload=row)
    result = evaluate(repo, review)
    if result["blocked"] or result["retained"] != 900:
        raise ValueError("Unexpected demo fixture. Review the fictional samples.")
    persist(repo, Approval(**review.model_dump(), token=result["token"], confirmed=True))
    return repo


def seed(db):
    # The bundled sample generator derives imperfect.xlsx from these same rows.
    source = pd.read_csv(SAMPLES / "clean.csv", dtype=str)
    fixes = {3: {"marks": source.at[2, "Marks"]},
             4: {"attendance": source.at[3, "Attendance"]},
             5: {"marks": source.at[4, "Marks"]}}
    # Keep the valid low score and missing evidence. Drop only the two added copies.
    reviewed(db, "imperfect.xlsx", (SAMPLES / "imperfect.xlsx").read_bytes(),
             Review(edits=fixes, exclude=[901, 902]))

    # Generate a second fictional source before import. No edits to saved results.
    cohort = source.copy()
    ids = cohort["Student ID"].astype(int)
    stage = cohort.Period.map({"Quiz 1": -1, "Midterm": 0, "Final": 1})
    shift = cohort.Subject.map({"Algebra": -6, "Botany": 2, "Poetry": 6,
                                "Geography": 0, "Robotics": 3})
    marks = cohort.Marks.astype(int) + shift + stage * 4
    marks -= ids.isin([1, 2, 3, 4, 5, 6, 7, 8, 9, 10]).astype(int) * 38
    cohort["Marks"] = marks.clip(0, 100)
    attendance = cohort.Attendance.astype(int)
    attendance -= ids.isin([1, 2, 3, 4, 5, 11, 12, 13, 14, 15]).astype(int) * 24
    cohort["Attendance"] = attendance.astype(str)
    cohort.loc[ids.isin([59, 60]), "Attendance"] = ""
    repo = reviewed(db, "Fictional seminar.csv", cohort.to_csv(index=False).encode(), Review())
    student = next(s for s in repo.rows("students") if s["identifier"] == "0001")
    notes = {"notes": "Fictional check-in. Reviewed recent work and attendance with Learner 01.",
             "recommended_action": "Offer a practice session and agree on a catch-up plan."}
    repo.add("interventions", student_id=student["id"], notes=PREFIX + json.dumps(notes),
             status="in_progress", follow_up=(date.today() + timedelta(days=7)).isoformat())


if __name__ == "__main__":
    if DEMO.resolve().parent != main.ROOT / "data" or DEMO.is_symlink() or (
        DEMO.exists() and main.DATABASE.exists() and DEMO.samefile(main.DATABASE)
    ):
        raise RuntimeError("Demo requires a separate local database.")
    main.DATABASE = DEMO
    initialize(DEMO)
    with connection(DEMO) as db:
        if not db.execute("SELECT 1 FROM datasets LIMIT 1").fetchone():
            seed(db)
    print("Student Tracker | Fictional demonstration |", DEMO, flush=True)
    uvicorn.run(main.app, host="127.0.0.1", port=0, access_log=False, proxy_headers=False)
