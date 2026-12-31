"""Faculty decisions are stored independently of changing screening results."""
from datetime import date
import json
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel, ConfigDict, StringConstraints, field_validator, model_validator

from .database import connection
from .schemas import Id
from .services import scoped

Status = Literal["open", "in_progress", "closed"]
Text = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=4000)]
PREFIX = "student-tracker:intervention:v1:"


class FollowUp(BaseModel):
    model_config = ConfigDict(extra="forbid")
    follow_up: date | None = None
    status: Status | None = None

    @field_validator("follow_up", mode="before")
    @classmethod
    def calendar_date(cls, value):
        if not isinstance(value, str) or len(value) != 10 or value[4] != "-" or value[7] != "-":
            raise ValueError("Provide a calendar date as YYYY-MM-DD")
        parsed = date.fromisoformat(value)
        if parsed.isoformat() != value:
            raise ValueError("Provide a calendar date as YYYY-MM-DD")
        return parsed

    @model_validator(mode="after")
    def nonempty(self):
        if not self.model_fields_set or ("status" in self.model_fields_set and self.status is None):
            raise ValueError("Supply a valid status or follow-up date")
        return self


class Create(FollowUp):
    notes: Text
    recommended_action: Text
    follow_up: date
    status: Status = "open"


class Intervention(BaseModel):
    id: int
    dataset_id: int
    student_id: int
    notes: str
    recommended_action: str | None
    follow_up: date | None
    status: Status
    created_at: str


def unpack(row):
    record = dict(row)
    record["recommended_action"] = None
    text = row["notes"]
    if text.startswith(PREFIX):
        try:
            fields = json.loads(text[len(PREFIX):])
        except ValueError:
            fields = None
        if (isinstance(fields, dict) and fields.keys() == {"notes", "recommended_action"}
                and all(isinstance(v, str) for v in fields.values())):
            record.update(fields)
    return Intervention(**record)


def student_repo(db, dataset_id, student_id):
    repo = scoped(db, dataset_id)
    if not repo.find("students", student_id):
        raise HTTPException(404, "Student not found in dataset")
    return repo


def intervention_router(path):
    router = APIRouter(prefix="/api/datasets/{dataset_id}/students/{student_id}/interventions",
                       tags=["Faculty interventions"])

    @router.post("", status_code=201)
    def create(dataset_id: Id, student_id: Id, body: Create) -> Intervention:
        """Save faculty-entered notes and action. Use an ISO calendar date for follow-up."""
        text = PREFIX + json.dumps(dict(notes=body.notes, recommended_action=body.recommended_action))
        with connection(path()) as db:
            repo = student_repo(db, dataset_id, student_id)
            key = repo.add("interventions", student_id=student_id, notes=text,
                           status=body.status, follow_up=body.follow_up.isoformat())
            return unpack(repo.find("interventions", key))

    @router.get("")
    def history(dataset_id: Id, student_id: Id) -> list[Intervention]:
        """Return all faculty interventions for this dataset student, newest first."""
        with connection(path(), readonly=True) as db:
            student_repo(db, dataset_id, student_id)
            rows = db.execute("""
                SELECT * FROM interventions WHERE dataset_id=? AND student_id=?
                ORDER BY created_at DESC, id DESC
            """, (dataset_id, student_id))
            return [unpack(row) for row in rows]

    @router.patch("/{intervention_id}")
    def update(dataset_id: Id, student_id: Id, intervention_id: Id, body: FollowUp) -> Intervention:
        """Change status, follow-up date or both. Omit unchanged fields. Nulls are rejected."""
        with connection(path()) as db:
            repo = student_repo(db, dataset_id, student_id)
            row = repo.find("interventions", intervention_id)
            if not row or row["student_id"] != student_id:
                raise HTTPException(404, "Intervention not found for this student")
            repo.update_follow_up(intervention_id, body.status or row["status"],
                                  body.follow_up.isoformat() if body.follow_up else row["follow_up"])
            return unpack(repo.find("interventions", intervention_id))

    return router
