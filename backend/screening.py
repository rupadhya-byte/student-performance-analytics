"""Descriptive screening of one filtered revision, with no automatic interventions."""
from typing import Annotated, Literal, get_args

from fastapi import APIRouter, HTTPException, Query
import pandas as pd
from pydantic import BaseModel

from .analytics import load_snapshot
from .analytics_routes import Filters, Person, Scope, Search
from .schemas import Id

Category = Literal["High Risk", "Needs Attention", "On Track", "Insufficient Data"]
DEFAULTS = {"risk_marks": 50.0, "risk_attendance": 75.0}


class ScreeningQuery(Search):
    category: Category | None = None


class Criterion(BaseModel):
    percentage: float
    source: Literal["configured", "demonstration_default"]


class Result(Person):
    observations: int
    valid_marks: int
    valid_attendance: int
    average_marks: float | None
    average_attendance: float | None
    category: Category
    reasons: list[str]
    suggestions: list[str]


class Context(BaseModel):
    scope: dict[str, int]
    thresholds: dict[str, Criterion]
    guidance: str = "Faculty decide on support. Screening describes recorded results only."


class Report(Context):
    total_students: int
    requiring_support: int
    distribution: dict[str, int]
    matched_students: int
    students: list[Result]


class Individual(Context):
    student: Result


def classify(row, thresholds):
    reasons, missing, below = [], [], []
    for key, value, count in (("marks", row.average_marks, row.valid_marks),
                              ("attendance", row.average_attendance, row.valid_attendance)):
        limit = thresholds["risk_" + key].percentage
        if pd.isna(value):
            missing.append(key)
            reasons.append(f"No valid {key} observations. Cannot assess the {limit}% threshold.")
            continue
        if value < limit:
            below.append(key)
        relation = "below" if value < limit else "meets or exceeds"
        reasons.append(f"Mean {key} {value}% ({count} observations) {relation} {limit}%.")

    suggestions = []
    if missing:
        category = "Insufficient Data"
        suggestions.append("Verify missing " + " and ".join(missing) + " records before deciding on support.")
    elif len(below) == 2:
        category = "High Risk"
    elif below:
        category = "Needs Attention"
    else:
        category = "On Track"
        suggestions.append("Continue routine feedback and review the next assessment.")
    if "marks" in below:
        suggestions.append("Review assessed work with the student and offer targeted practice.")
    if "attendance" in below:
        suggestions.append("Check attendance entries and discuss participation and catch-up options with the student.")
    return Result(student_id=row.student_id, identifier=row.identifier, name=row.name,
                  observations=row.observations, valid_marks=row.valid_marks,
                  valid_attendance=row.valid_attendance,
                  average_marks=None if pd.isna(row.average_marks) else row.average_marks,
                  average_attendance=None if pd.isna(row.average_attendance) else row.average_attendance,
                  category=category, reasons=reasons, suggestions=suggestions)


def screen(path, dataset_id, filters, student_id=None):
    snapshot = load_snapshot(path, dataset_id, filters)
    return screen_snapshot(snapshot, student_id)


def screen_snapshot(snapshot, student_id=None):
    thresholds = {
        key: Criterion(percentage=snapshot.thresholds.get(key, default),
                       source="configured" if key in snapshot.thresholds else "demonstration_default")
        for key, default in DEFAULTS.items()
    }
    rows = snapshot.rows
    if student_id is not None:
        rows = rows.loc[rows.student_id == student_id]
    grouped = rows.groupby("student_id", as_index=False).agg(
        name=("name", "first"), identifier=("identifier", "first"),
        observations=("record_id", "size"), valid_marks=("score", "count"),
        valid_attendance=("attendance", "count"), average_marks=("score", "mean"),
        average_attendance=("attendance", "mean")
    ).round(12).sort_values(["name", "identifier"])
    students = [classify(row, thresholds) for row in grouped.itertuples(index=False)]
    return Context(scope=snapshot.scope, thresholds=thresholds), students


def screening_router(path):
    router = APIRouter(prefix="/api/datasets/{dataset_id}/risk", tags=["Academic screening"])

    @router.get("")
    def distribution(dataset_id: Id, query: Annotated[ScreeningQuery, Query()]) -> Report:
        """One result per student. Counts cover academic filters before name/ID and category search.
        Support count includes High Risk and Needs Attention. Requires a cleaned version ID.
        """
        filters = Filters(**query.model_dump(exclude={"q", "category"}))
        context, students = screen(path(), dataset_id, filters)
        counts = dict.fromkeys(get_args(Category), 0)
        matches = []
        term = query.q.strip().casefold()
        for result in students:
            counts[result.category] += 1
            if query.category and query.category != result.category:
                continue
            if term in result.name.casefold() or term in result.identifier.casefold():
                matches.append(result)
        return Report(**context.model_dump(), total_students=len(students), distribution=counts,
                      requiring_support=counts["High Risk"] + counts["Needs Attention"],
                      matched_students=len(matches), students=matches)

    @router.get("/students/{student_id}")
    def individual(dataset_id: Id, student_id: Id, filters: Scope) -> Individual:
        """Return the student's evidence, reasons and suggestions for the selected revision."""
        context, students = screen(path(), dataset_id, filters, student_id)
        if not students:
            raise HTTPException(404, "No student results in the selected scope")
        return Individual(**context.model_dump(), student=students[0])

    return router
