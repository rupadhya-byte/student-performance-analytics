"""Grouped descriptive trends over the revision's observed assessment calendar."""
from typing import Literal

import numpy as np
from pydantic import BaseModel

from .analytics import number


class PeriodResult(BaseModel):
    period_id: int
    period: str
    students: int
    observations: int
    valid_marks: int
    valid_attendance: int
    average_marks: float | None
    average_attendance: float | None
    passed: int
    pass_rate: float | None
    previous_period_id: int | None
    marks_change_pp: float | None
    attendance_change_pp: float | None
    pass_rate_change_pp: float | None
    marks_count_change: int | None
    attendance_count_change: int | None
    direction: Literal["Improving", "Declining", "Unchanged", "Insufficient history"]


def calculate(snapshot):
    frame = snapshot.rows
    ids = [key for key, _ in snapshot.calendar]
    grouped = frame.assign(passing=frame.score.ge(snapshot.threshold)).groupby("period_id").agg(
        students=("student_id", "nunique"), observations=("record_id", "size"),
        valid_marks=("score", "count"), valid_attendance=("attendance", "count"),
        average_marks=("score", "mean"), average_attendance=("attendance", "mean"),
        passed=("passing", "sum")
    ).reindex(ids)
    counts = ["students", "observations", "valid_marks", "valid_attendance", "passed"]
    grouped[counts] = grouped[counts].fillna(0).astype(int)
    grouped["pass_rate"] = grouped.passed * 100 / grouped.valid_marks.replace(0, np.nan)
    # Match the six-decimal API measurements. diff preserves gaps on both sides.
    grouped = grouped.round(6)
    for source, target in (("average_marks", "marks_change_pp"),
                           ("average_attendance", "attendance_change_pp"),
                           ("pass_rate", "pass_rate_change_pp")):
        grouped[target] = grouped[source].diff().round(6)
    points = []
    for (period_id, label), row in zip(snapshot.calendar, grouped.itertuples(index=False)):
        delta = number(row.marks_change_pp)
        previous = points[-1] if points else None
        if delta is None:
            direction = "Insufficient history"
        elif delta == 0:
            direction = "Unchanged"
        else:
            direction = "Improving" if delta > 0 else "Declining"
        points.append(PeriodResult(
            period_id=period_id, period=label, students=row.students, observations=row.observations,
            valid_marks=row.valid_marks, valid_attendance=row.valid_attendance,
            average_marks=number(row.average_marks), average_attendance=number(row.average_attendance),
            passed=row.passed, pass_rate=number(row.pass_rate), direction=direction,
            previous_period_id=previous.period_id if previous else None,
            marks_change_pp=delta, attendance_change_pp=number(row.attendance_change_pp),
            pass_rate_change_pp=number(row.pass_rate_change_pp),
            marks_count_change=row.valid_marks - previous.valid_marks if previous else None,
            attendance_count_change=row.valid_attendance - previous.valid_attendance if previous else None
        ))
    return dict(mode="single_assessment" if "period_id" in snapshot.scope else "history",
                observations=len(frame), periods=points)
