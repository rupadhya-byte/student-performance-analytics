"""Local descriptive observations from a single filtered academic snapshot."""
from typing import Annotated, get_args

from fastapi import APIRouter, Query
from pydantic import BaseModel

from . import analytics, trends
from .analytics_routes import Context, Summary, TrendFilters
from .schemas import Id
from .screening import Category, Criterion, screen_snapshot


class Finding(BaseModel):
    topic: str
    evidence: str
    suggestion: str


class Insights(Context):
    thresholds: dict[str, Criterion]
    summary: Summary
    distribution: dict[str, int]
    findings: list[Finding]


def describe(snapshot):
    frame = snapshot.rows
    summary = analytics.summarize(frame, snapshot.threshold)
    context, students = screen_snapshot(snapshot)
    distribution = dict.fromkeys(get_args(Category), 0)
    for student in students:
        distribution[student.category] += 1
    findings = []

    def add(topic, evidence, suggestion):
        findings.append(Finding(topic=topic, evidence=evidence, suggestion=suggestion))

    if frame.empty:
        add("No evidence", "No academic results match the selection.", "Check the filters or revision.")
    else:
        comparison = analytics.by_subject(frame, snapshot.threshold)
        if comparison["strongest"]:
            for key, title, action in (
                ("strongest", "Strongest subjects", "Review successful work for examples to share."),
                ("weakest", "Weakest subjects", "Check assessment difficulty and review tasks for practice.")
            ):
                names = set(comparison[key])
                add(title, " · ".join(
                    f"{s['subject']} {s['average_marks']}% ({s['valid_marks']} scored)"
                    for s in comparison["subjects"] if s["subject"] in names), action)
        else:
            scored = [s for s in comparison["subjects"] if s["valid_marks"]]
            add("Subject comparison", f"{len(scored)} scored subjects. No distinct highest and lowest means.",
                "Compare at least two subjects with different means before ranking.")

        periods = trends.calculate(snapshot)["periods"]
        changes = [(a, b) for a, b in zip(periods, periods[1:]) if b.marks_change_pp is not None]
        if not changes:
            add("Insufficient history", f"{len(periods)} periods. No adjacent pair has two scored means.",
                "Check the assessment filter and missing scores.")
        for direction, action in (
            ("Improving", "Review work from both periods and reinforce effective practice."),
            ("Declining", "Check changes in participants and assessment content before offering revision."),
            ("Unchanged", "Compare individual results for differences hidden by the mean.")
        ):
            matches = [(a, b) for a, b in changes if b.direction == direction]
            if matches:
                a, b = matches[-1]
                add(direction, f"{len(matches)} of {len(changes)} comparable changes. Latest of this type: "
                    f"{a.period} {a.average_marks}% (n={a.valid_marks}) to "
                    f"{b.period} {b.average_marks}% (n={b.valid_marks}), {b.marks_change_pp:+} pp.", action)

        attendance = analytics.attendance_analysis(frame, include_points=False)
        r = attendance["pearson_r"]
        if r is None:
            association = attendance["undefined_reason"]
        else:
            sign = "positive" if r > 0 else "negative" if r < 0 else "zero"
            association = f"Pearson r = {r} ({sign} linear association)."
        add("Attendance and marks", f"{attendance['valid_pairs']} complete pairs. {association}",
            "Inspect the paired results and sample size. Correlation cannot establish cause.")

        high, attention = distribution["High Risk"], distribution["Needs Attention"]
        support = [s for s in students if s.category in ("High Risk", "Needs Attention")]
        examples = ", ".join(f"{s.name} ({s.identifier})" for s in support[:3])
        add("Academic support", f"{len(support)} of {len(students)} students flagged. "
            f"High Risk {high}, Needs Attention {attention}." + (f" Includes {examples}." if examples else ""),
            ("Review student evidence in Risk Monitoring before arranging support." if len(students) > 1
             else " ".join(students[0].suggestions)) if support else "Continue routine review and check missing evidence.")

        missing = frame[["score", "attendance"]].isna().sum()
        gaps = sum(not p.valid_marks for p in periods)
        add("Evidence coverage", f"Of {len(frame)} results, {missing.score} lack marks and "
            f"{missing.attendance} lack attendance. {gaps} periods without scores. "
            f"{distribution['Insufficient Data']} students lack screening evidence.",
            "Verify gaps against source records before deciding on support."
            if missing.sum() or gaps else "Maintain separate marks and attendance records.")

    return Insights(**snapshot.context(), thresholds=context.thresholds, summary=summary,
                    findings=findings, distribution=distribution)


def insight_router(path):
    router = APIRouter(prefix="/api/datasets/{dataset_id}/analytics", tags=["Academic insights"])

    @router.get("/insights")
    def insights(dataset_id: Id, filters: Annotated[TrendFilters, Query()]) -> Insights:
        """Scoped observations and faculty suggestions. Supply student_id for individual evidence."""
        return describe(analytics.load_snapshot(path(), dataset_id, filters, include_calendar=True))

    return router
