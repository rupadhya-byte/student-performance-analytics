"""Swagger contracts and read-only endpoints for faculty analytics."""
from typing import Annotated, Literal

from fastapi import APIRouter, Query
from pydantic import BaseModel, ConfigDict, Field

from . import analytics
from .schemas import Id
from .trends import PeriodResult, calculate


class Filters(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version_id: Id = Field(description="Cleaned version database ID, not revision number")
    department_id: Id | None = None
    class_id: Id | None = None
    section_id: Id | None = None
    subject_id: Id | None = None
    period_id: Id | None = None


class Search(Filters):
    q: str = Field(default="", max_length=200, description="Part of a name or external student ID")


class TrendFilters(Filters):
    student_id: Id | None = Field(default=None, description="Student database ID within the selected revision")


class Context(BaseModel):
    scope: dict[str, int]
    pass_threshold: float = Field(description="Inclusive percentage, 40 for the demonstration default")
    threshold_source: Literal["configured", "demonstration_default"]


class TrendReport(Context):
    mode: Literal["history", "single_assessment"]
    observations: int
    periods: list[PeriodResult]


class Summary(BaseModel):
    students: int
    observations: int
    valid_marks: int
    valid_attendance: int
    average_marks: float | None
    average_attendance: float | None
    highest_marks: float | None
    lowest_marks: float | None
    passed: int
    pass_rate: float | None
    marks_distribution: dict[str, int]


class ClassReport(Context, Summary):
    pass


class Subject(Summary):
    subject_id: int
    subject: str


class Comparison(Context):
    subjects: list[Subject]
    strongest: list[str]
    weakest: list[str]


class Point(BaseModel):
    record_id: int
    student_id: int
    subject_id: int
    period_id: int
    attendance: float
    score: float


class Attendance(Context):
    valid_attendance: int
    valid_pairs: int
    attendance_distribution: dict[str, int]
    pearson_r: float | None
    undefined_reason: str | None
    interpretation: str
    scatter: list[Point]


class Person(BaseModel):
    student_id: int
    identifier: str
    name: str


class Matches(Context):
    students: list[Person]


class History(BaseModel):
    record_id: int
    department_id: int
    department: str
    class_id: int
    class_name: str
    section_id: int
    section: str
    subject_id: int
    subject: str
    period_id: int
    period: str
    marks: float | None
    maximum: float | None
    score: float | None
    attendance: float | None
    class_average_marks: float | None
    class_average_attendance: float | None
    class_valid_marks: int
    class_valid_attendance: int
    difference_points: float | None


class Profile(Context):
    student: Person
    summary: Summary
    subjects: list[Subject]
    strengths: list[str]
    weaknesses: list[str]
    class_summary: Summary
    history: list[History]


Scope = Annotated[Filters, Query()]


def analytics_router(path):
    router = APIRouter(prefix="/api/datasets/{dataset_id}/analytics", tags=["Performance analytics"],
                       responses={404: {"description": "Dataset, cleaned version or student unavailable"}})

    @router.get("/trends")
    def trends(dataset_id: Id, filters: Annotated[TrendFilters, Query()]) -> TrendReport:
        """Ordered class results. Supply subject_id or student_id to narrow the series.
        period_id requests only that assessment. Changes compare adjacent means in percentage
        points. Null means missing evidence. Direction describes the change in mean marks.
        """
        snap = analytics.load_snapshot(path(), dataset_id, filters, include_calendar=True)
        return snap.context() | calculate(snap)

    @router.get("/class")
    def class_summary(dataset_id: Id, filters: Scope) -> ClassReport:
        """Count distinct students. Average normalized marks and attendance separately.
        Pass rate is the percentage of valid results at or above the inclusive threshold.
        Distribution intervals include the lower edge and include 100 in the final bin.
        """
        snap = analytics.load_snapshot(path(), dataset_id, filters)
        return snap.context() | analytics.summarize(snap.rows, snap.threshold)

    @router.get("/subjects")
    def subject_comparison(dataset_id: Id, filters: Scope) -> Comparison:
        """Compare means of valid percentages. Include ties, omit rankings without a contrast."""
        snap = analytics.load_snapshot(path(), dataset_id, filters)
        return snap.context() | analytics.by_subject(snap.rows, snap.threshold)

    @router.get("/attendance")
    def attendance(dataset_id: Id, filters: Scope) -> Attendance:
        """All valid attendance values feed the distribution. Pearson r uses complete pairs only.
        Null indicates insufficient evidence or constant values. Association cannot establish cause.
        """
        snap = analytics.load_snapshot(path(), dataset_id, filters)
        return snap.context() | analytics.attendance_analysis(snap.rows)

    @router.get("/students")
    def student_search(dataset_id: Id, filters: Annotated[Search, Query()]) -> Matches:
        """Search this revision by literal, case-insensitive name or identifier."""
        snap = analytics.load_snapshot(path(), dataset_id, filters)
        return snap.context() | {"students": analytics.search(snap.rows, filters.q)}

    @router.get("/students/{student_id}")
    def student_profile(dataset_id: Id, student_id: Id, filters: Scope) -> Profile:
        """Use the numeric student_id from search. Benchmarks include the student and match
        class, subject and period within the filters. Differences are in percentage points.
        """
        snap = analytics.load_snapshot(path(), dataset_id, filters)
        return snap.context() | analytics.profile(snap, student_id)

    return router
