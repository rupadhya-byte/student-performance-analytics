"""Read a single cleaned snapshot. All score statistics use percentages."""
from dataclasses import dataclass

from fastapi import HTTPException
import numpy as np
import pandas as pd

from .database import connection
from .services import scoped


@dataclass
class Snapshot:
    rows: pd.DataFrame
    scope: dict
    threshold: float
    threshold_source: str
    thresholds: dict[str, float]
    calendar: list[tuple[int, str]] | None = None

    def context(self):
        return {"scope": self.scope, "pass_threshold": self.threshold,
                "threshold_source": self.threshold_source}


def load_snapshot(path, dataset_id, query, *, include_calendar=False):
    filters = query.model_dump(exclude_none=True, exclude={"q"})
    with connection(path, readonly=True) as db:
        repo = scoped(db, dataset_id)
        if not repo.find("clean_versions", query.version_id):
            raise HTTPException(404, "Cleaned version not found in this dataset")
        calendar = None
        if include_calendar:
            # Keep the revision's ordered axis even if a student or subject lacks a result.
            calendar = [tuple(row) for row in db.execute("""
                SELECT DISTINCT p.id,p.name FROM periods p
                JOIN clean_records r ON r.dataset_id=p.dataset_id AND r.period_id=p.id
                WHERE r.dataset_id=? AND r.version_id=? ORDER BY p.position
            """, (dataset_id, query.version_id))]
            if query.period_id is not None:
                calendar = [item for item in calendar if item[0] == query.period_id]
                if not calendar:
                    raise HTTPException(404, "Assessment not found in this revision")
            if query.student_id is not None and not db.execute(
                "SELECT 1 FROM clean_records WHERE dataset_id=? AND version_id=? AND student_id=? LIMIT 1",
                (dataset_id, query.version_id, query.student_id)
            ).fetchone():
                raise HTTPException(404, "Student not found in this revision")
        thresholds = dict(db.execute(
            "SELECT criterion, percentage FROM thresholds WHERE dataset_id=?",
            (dataset_id,)
        ))
        # Join through the selected result, never through all students in a dataset.
        # Restrict rows before materializing a DataFrame. Only fixed SQL identifiers
        # are interpolated; every selected ID remains a bound parameter.
        columns = {"department_id": "d.id", "class_id": "c.id", "section_id": "s.id",
                   "subject_id": "r.subject_id", "period_id": "r.period_id", "student_id": "r.student_id"}
        selected = [key for key in columns if key in filters]
        where = "".join(f" AND {columns[key]}=?" for key in selected)
        params = [dataset_id, query.version_id, *(filters[key] for key in selected)]
        frame = pd.read_sql_query("""
            SELECT r.id AS record_id, r.student_id, st.identifier, st.name,
                   d.id AS department_id, d.name AS department,
                   c.id AS class_id, c.name AS class_name,
                   s.id AS section_id, s.name AS section,
                   r.subject_id, sub.name AS subject, r.period_id, p.name AS period,
                   p.position, r.marks, r.maximum, a.percentage AS attendance
            FROM clean_records r
            JOIN students st ON st.dataset_id=r.dataset_id AND st.id=r.student_id
            JOIN sections s ON s.dataset_id=r.dataset_id AND s.id=r.section_id
            JOIN classes c ON c.dataset_id=r.dataset_id AND c.id=s.class_id
            JOIN departments d ON d.dataset_id=r.dataset_id AND d.id=c.department_id
            JOIN subjects sub ON sub.dataset_id=r.dataset_id AND sub.id=r.subject_id
            JOIN periods p ON p.dataset_id=r.dataset_id AND p.id=r.period_id
            LEFT JOIN attendance a ON a.dataset_id=r.dataset_id AND a.record_id=r.id
            WHERE r.dataset_id=? AND r.version_id=?
        """ + where + " ORDER BY p.position, sub.name, r.id", db, params=params)
    for key in ("marks", "maximum", "attendance"):
        frame[key] = frame[key].astype(float)
    frame["score"] = (frame.marks / frame.maximum * 100).round(12)
    return Snapshot(frame, dict(dataset_id=dataset_id, **filters),
                    thresholds.get("pass", 40.0),
                    "configured" if "pass" in thresholds else "demonstration_default", thresholds, calendar)


def number(value):
    return None if pd.isna(value) else round(float(value), 6)


def distribution(series):
    counts, _ = np.histogram(series.dropna(), bins=[0, 20, 40, 60, 80, 100])
    return dict(zip(["[0,20)", "[20,40)", "[40,60)", "[60,80)", "[80,100]"], counts.tolist()))


def summarize(frame, threshold):
    scores = frame.score.dropna()
    attended = frame.attendance.dropna()
    passed = int((scores >= threshold).sum())
    return dict(students=int(frame.student_id.nunique()), observations=len(frame),
                valid_marks=len(scores), valid_attendance=len(attended),
                average_marks=number(scores.mean()), average_attendance=number(attended.mean()),
                highest_marks=number(scores.max()), lowest_marks=number(scores.min()),
                passed=passed, pass_rate=number(100 * passed / len(scores)) if len(scores) else None,
                marks_distribution=distribution(scores))


def by_subject(frame, threshold):
    results = []
    for (sid, name), group in frame.groupby(["subject_id", "subject"], sort=False):
        results.append(dict(subject_id=int(sid), subject=name, **summarize(group, threshold)))
    scored = [s for s in results if s["average_marks"] is not None]
    scored.sort(key=lambda s: -s["average_marks"])
    ranked = len(scored) > 1 and scored[0]["average_marks"] != scored[-1]["average_marks"]
    def leaders(index):
        if not ranked:
            return []
        return [s["subject"] for s in scored if s["average_marks"] == scored[index]["average_marks"]]
    return dict(subjects=results, strongest=leaders(0), weakest=leaders(-1))


def attendance_analysis(frame, *, include_points=True):
    pairs = frame.dropna(subset=["attendance", "score"])
    coefficient = reason = None
    if len(pairs) < 2:
        reason = "At least two complete pairs are required."
    elif pairs.attendance.nunique() < 2 or pairs.score.nunique() < 2:
        reason = "Attendance or normalized marks are constant."
    else:
        coefficient = number(np.corrcoef(pairs.attendance, pairs.score)[0, 1])
        if coefficient is None:
            reason = "Insufficient numerical variation."
    points = pairs[["record_id", "student_id", "subject_id", "period_id", "attendance", "score"]]
    return dict(valid_attendance=int(frame.attendance.count()), valid_pairs=len(pairs),
                attendance_distribution=distribution(frame.attendance),
                pearson_r=coefficient, undefined_reason=reason,
                interpretation="Association only. Correlation does not establish causation.",
                scatter=points.round(6).to_dict("records") if include_points else [])


def search(frame, q):
    people = frame[["student_id", "identifier", "name"]].drop_duplicates()
    term = q.strip().casefold()
    if term:
        people = people.loc[people.name.str.casefold().str.contains(term, regex=False) |
                            people.identifier.str.casefold().str.contains(term, regex=False)]
    return people.sort_values(["name", "identifier"]).to_dict("records")


def profile(snapshot, student_id):
    frame = snapshot.rows
    own = frame.loc[frame.student_id == student_id]
    if own.empty:
        raise HTTPException(404, "No student results in the selected scope")
    # Compare like assessments, including the student and honoring the section filter.
    keys = ["class_id", "subject_id", "period_id"]
    cohort = frame.merge(own[keys].drop_duplicates(), on=keys)
    benchmarks = cohort.groupby(keys).agg(
        class_average_marks=("score", "mean"), class_average_attendance=("attendance", "mean"),
        class_valid_marks=("score", "count"), class_valid_attendance=("attendance", "count")
    )
    history = own.join(benchmarks, on=keys).sort_values(["position", "subject"])
    history["difference_points"] = history.score - history.class_average_marks
    history = history.drop(columns=["name", "identifier", "student_id", "position"])
    decimals = ["score", "class_average_marks", "class_average_attendance", "difference_points"]
    history[decimals] = history[decimals].round(6)
    personal = by_subject(own, snapshot.threshold)
    return dict(student=search(own, "")[0], summary=summarize(own, snapshot.threshold),
                subjects=personal["subjects"], strengths=personal["strongest"],
                weaknesses=personal["weakest"], class_summary=summarize(cohort, snapshot.threshold),
                history=history.astype(object).where(history.notna(), None).to_dict("records"))
