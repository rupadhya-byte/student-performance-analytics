from typing import Annotated

from pydantic import BaseModel, ConfigDict, Field

Id = Annotated[int, Field(gt=0, le=2**63 - 1)]


class Dataset(BaseModel):
    id: int
    filename: str
    imported_at: str
    mapping: dict


class Scoped(BaseModel):
    id: int
    dataset_id: int


class Named(Scoped):
    name: str


class ClassInfo(Named):
    department_id: int


class Section(Named):
    class_id: int


class Student(Named):
    identifier: str


class Period(Named):
    position: int


class Version(Scoped):
    revision: int
    review_notes: str
    created_at: str


class RecordQuery(BaseModel):
    model_config = ConfigDict(extra="forbid")
    version_id: Id
    department_id: Id | None = None
    class_id: Id | None = None
    section_id: Id | None = None
    student_id: Id | None = None
    subject_id: Id | None = None
    period_id: Id | None = None
    page: int = Field(default=1, ge=1, le=10**9)
    page_size: int = Field(default=50, ge=1, le=100)


class Record(Scoped):
    version_id: int
    original_id: int
    department_id: int
    class_id: int
    section_id: int
    student_id: int
    subject_id: int
    period_id: int
    marks: float | None
    maximum: float | None
    attendance: float | None


class Page(BaseModel):
    page: int
    page_size: int
    total: int
    items: list[Record]


class ThresholdInput(BaseModel):
    model_config = ConfigDict(extra="forbid")
    percentage: float = Field(strict=True, ge=0, le=100, allow_inf_nan=False)


class Threshold(Scoped):
    criterion: str
    percentage: float
