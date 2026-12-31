"""Read-only, bounded heatmap tiles shared by the browser grid and PNG renderer."""
from typing import Annotated, Literal

from fastapi import APIRouter, HTTPException, Query, Response
from pydantic import BaseModel, Field
import numpy as np
import pandas as pd

from .analytics import load_snapshot, number
from .analytics_routes import Filters
from .schemas import Id

Kind = Literal["student-subject", "subject-period", "correlation"]
TITLES = {"student-subject": "Student × subject", "subject-period": "Subject × assessment",
          "correlation": "Academic correlation"}
PALETTES = {
    "percent": ["#eff6ff", "#bbddf7", "#70bfd6", "#16858d", "#11475f"],
    "pearson": ["#99452a", "#e99b68", "#f5f6f9", "#6ea7dc", "#194584"],
}


class Tile(Filters):
    row_page: int = Field(default=1, ge=1, le=10000)
    column_page: int = Field(default=1, ge=1, le=10000)


class Cell(BaseModel):
    value: float | None
    count: int
    reason: str | None = None


class Matrix(BaseModel):
    scope: dict[str, int]
    title: str
    unit: Literal["percent", "pearson"]
    description: str
    rows: list[str]
    columns: list[str]
    cells: list[list[Cell]]
    row_page: int
    column_page: int
    row_pages: int
    column_pages: int
    observations: int
    palette: list[str]


def page(items, index, size):
    pages = max(1, (len(items) + size - 1) // size)
    if index > pages:
        raise HTTPException(404, "Heatmap page outside this selection")
    return items[(index-1)*size:index*size], pages


def correlation(frame):
    variables = [(key, label) for key, label in (("score", "Marks (%)"), ("attendance", "Attendance (%)"))
                 if frame[key].notna().any()]
    labels = [name for _, name in variables]
    text = "Pearson r uses complete pairs per cell. A diagonal compares a variable with itself."
    if len(labels) < 2:
        text = "Fewer than two measured variables. No cross-variable correlation is available."
    cells = []
    for left, _ in variables:
        line = []
        for right, _ in variables:
            pairs = frame.dropna(subset=list({left, right}))
            n = len(pairs)
            value = reason = None
            if n < 2:
                reason = "At least two complete observations are required."
            elif pairs[left].nunique() < 2 or pairs[right].nunique() < 2:
                reason = "A constant variable has no defined correlation."
            else:
                value = number(np.corrcoef(pairs[left], pairs[right])[0, 1])
                if value is None:
                    reason = "Insufficient numerical variation."
            line.append(Cell(value=value, count=n, reason=reason))
        cells.append(line)
    if len(labels) == 2 and cells[0][1].reason:
        text += " " + cells[0][1].reason
    return labels, labels, cells, text + " Correlation does not establish causation."


def scores(frame, student_view, query):
    # Page both axes before building a rectangle, even for very sparse input.
    subjects = sorted(set(zip(frame.subject_id, frame.subject)), key=lambda item: item[1].casefold())
    if student_view:
        students = frame.drop_duplicates("student_id").sort_values(["name", "identifier"])
        row_items = [(s.student_id, f"{s.identifier} · {s.name}") for s in students.itertuples()]
        col_items = subjects
        keys = ["student_id", "subject_id"]
    else:
        row_items = subjects
        periods = frame.drop_duplicates("period_id").sort_values("position")
        col_items = [(p.period_id, p.period) for p in periods.itertuples()]
        keys = ["subject_id", "period_id"]
    rows, nr = page(row_items, query.row_page, 15)
    columns, nc = page(col_items, query.column_page, 6)
    values = frame.groupby(keys, sort=False).score.agg(["mean", "count"])
    lookup = {(a,b): Cell(value=number(avg), count=int(n),
                           reason=None if n else "No valid marks recorded.")
              for (a,b), avg,n in values.itertuples(name=None)}
    missing = Cell(value=None, count=0, reason="No result in this selection.")
    cells = [[lookup.get((i,j), missing) for j,_ in columns] for i,_ in rows]
    return [x[1] for x in rows], [x[1] for x in columns], cells, nr, nc


def matrix(path, dataset_id, kind, query):
    filters = Filters(**query.model_dump(exclude={"row_page", "column_page"}))
    snap = load_snapshot(path, dataset_id, filters)
    if kind == "correlation":
        if query.row_page != 1 or query.column_page != 1:
            raise HTTPException(404, "Correlation has only one page")
        rows, columns, cells, text = correlation(snap.rows)
        nr = nc = 1
        unit = "pearson"
    else:
        rows, columns, cells, nr, nc = scores(snap.rows, kind == "student-subject", query)
        unit = "percent"
        text = "Mean normalized marks across " + ("selected assessments." if kind == "student-subject"
                                                   else "students in each assessment.")
    if not len(snap.rows):
        text = "No academic records match this selection."
    return Matrix(scope=snap.scope, title=TITLES[kind], description=text, unit=unit,
                  rows=rows, columns=columns, cells=cells, row_page=query.row_page,
                  column_page=query.column_page, row_pages=nr, column_pages=nc,
                  observations=len(snap.rows), palette=PALETTES[unit])


TileQuery = Annotated[Tile, Query()]


def heatmap_router(path):
    router = APIRouter(prefix="/api/datasets/{dataset_id}/heatmaps", tags=["Heatmaps"])

    @router.get("/{kind}")
    def heatmap(dataset_id: Id, kind: Kind, query: TileQuery) -> Matrix:
        """Filtered values, valid counts and explanations. Pages contain up to 15 rows by 6 columns."""
        return matrix(path(), dataset_id, kind, query)

    @router.get("/{kind}/image", response_class=Response,
                responses={200: {"content": {"image/png": {}}}})
    def image(dataset_id: Id, kind: Kind, query: TileQuery):
        """Return a Seaborn PNG for the selected page. Gray cells indicate unavailable evidence."""
        from .heatmap_image import render
        data = matrix(path(), dataset_id, kind, query)
        name = f"{kind}-{dataset_id}-v{query.version_id}-{query.row_page}-{query.column_page}.png"
        return Response(render(data), media_type="image/png",
                        headers={"Content-Disposition": f'inline; filename="{name}"', "Cache-Control": "no-store"})

    return router
