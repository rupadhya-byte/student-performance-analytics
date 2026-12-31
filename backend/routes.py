from typing import Annotated

from fastapi import APIRouter, Path, Query

from . import schemas as model, services
from .schemas import Id

Criterion = Annotated[str, Path(min_length=1, max_length=80, pattern=r"^[A-Za-z0-9][A-Za-z0-9_-]*$")]


def dataset_router(database_path):
    router = APIRouter(prefix="/api/datasets", tags=["Datasets"],
                       responses={404: {"description": "Resource not found in dataset"}})

    @router.get("")
    def datasets() -> list[model.Dataset]:
        return services.datasets(database_path())

    @router.get("/{dataset_id}")
    def dataset(dataset_id: Id) -> model.Dataset:
        return services.datasets(database_path(), dataset_id)

    @router.get("/{dataset_id}/workspace")
    def workspace(dataset_id: Id, version_id: Id | None = None):
        """Revision choices and scoped filter options. Defaults to the newest cleaned revision."""
        return services.workspace(database_path(), dataset_id, version_id)

    @router.get("/{dataset_id}/departments")
    def departments(dataset_id: Id) -> list[model.Named]:
        return services.collection(database_path(), dataset_id, "departments")

    @router.get("/{dataset_id}/classes")
    def classes(dataset_id: Id) -> list[model.ClassInfo]:
        return services.collection(database_path(), dataset_id, "classes")

    @router.get("/{dataset_id}/sections")
    def sections(dataset_id: Id) -> list[model.Section]:
        return services.collection(database_path(), dataset_id, "sections")

    @router.get("/{dataset_id}/students")
    def students(dataset_id: Id) -> list[model.Student]:
        return services.collection(database_path(), dataset_id, "students")

    @router.get("/{dataset_id}/subjects")
    def subjects(dataset_id: Id) -> list[model.Named]:
        return services.collection(database_path(), dataset_id, "subjects")

    @router.get("/{dataset_id}/periods")
    def periods(dataset_id: Id) -> list[model.Period]:
        return services.collection(database_path(), dataset_id, "periods")

    @router.get("/{dataset_id}/clean-versions")
    def clean_versions(dataset_id: Id) -> list[model.Version]:
        return services.collection(database_path(), dataset_id, "clean_versions")

    @router.get("/{dataset_id}/thresholds")
    def thresholds(dataset_id: Id) -> list[model.Threshold]:
        return services.collection(database_path(), dataset_id, "thresholds")

    @router.get("/{dataset_id}/students/{student_id}")
    def student(dataset_id: Id, student_id: Id) -> model.Student:
        return services.student(database_path(), dataset_id, student_id)

    @router.get("/{dataset_id}/records")
    def records(dataset_id: Id, filters: Annotated[model.RecordQuery, Query()]) -> model.Page:
        """Select one cleaned version. All supplied filters must match. Pages start at 1."""
        return services.records(database_path(), dataset_id, filters)

    @router.put("/{dataset_id}/thresholds/{criterion}")
    def set_threshold(dataset_id: Id, criterion: Criterion, body: model.ThresholdInput) -> model.Threshold:
        """Create or replace a named percentage for this dataset only."""
        return services.save_threshold(database_path(), dataset_id, criterion, body.percentage)

    return router
