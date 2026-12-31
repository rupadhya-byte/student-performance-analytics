"""Bounded, in-memory parsing. Never use an uploaded filename as a path."""
import csv
import io
import re
from zipfile import ZipFile

from fastapi import HTTPException
from openpyxl import load_workbook
from pydantic import BaseModel, ConfigDict, Field

LIMIT = 5 * 1024 * 1024
FIELDS = ("student_id", "name", "department", "class", "section", "subject",
          "period", "marks", "maximum", "attendance")
REQUIRED = {"student_id", "name", "marks"}
METADATA = set(FIELDS) - REQUIRED - {"attendance"}


def require(condition, message, code=422):
    if not condition:
        raise HTTPException(code, message)


class Mapping(BaseModel):
    model_config = ConfigDict(extra="forbid")
    columns: dict[str, str]
    defaults: dict[str, str] = Field(default_factory=dict)

    def validate_headers(self, headers):
        cols = self.columns
        require(REQUIRED <= cols.keys() <= set(FIELDS), "Map student_id, name and marks. Use only supported fields.")
        require(set(cols.values()) <= set(headers) and len(set(cols.values())) == len(cols),
                "Select distinct existing source columns.")
        require(self.defaults.keys() == METADATA - cols.keys(),
                "Supply one explicit default for each unmapped metadata field.")
        for key, value in self.defaults.items():
            require(value.strip() and value == value.strip() and len(value) <= 200,
                    f"Enter a default for {key} without surrounding spaces.")
        if "maximum" in self.defaults:
            try:
                maximum = float(self.defaults["maximum"])
            except ValueError:
                maximum = 0
            require(0 < maximum < float("inf"), "Default maximum must be positive.")


def excel_rows(data):
    with ZipFile(io.BytesIO(data)) as archive:
        files = archive.infolist()
        require(len(files) <= 200 and sum(f.file_size for f in files) <= 24*1024**2,
                "Workbook exceeds expanded size or entry limit.", 413)
        for entry in files:
            require(not entry.filename.lower().endswith(".bin"), "Macro-enabled files are unsupported.")
            if entry.filename.endswith((".xml", ".rels")):
                xml = archive.read(entry)
                require(b"\x00" not in xml and b"<!DOCTYPE" not in xml and b"<!ENTITY" not in xml,
                        "Unsupported workbook XML.")
    book = load_workbook(io.BytesIO(data), read_only=True, keep_links=False)
    try:
        require(len(book.worksheets) == 1, "Use one worksheet per file.")
        sheet = book.worksheets[0]
        sheet.reset_dimensions()
        for cells in sheet.iter_rows():
            row = []
            for cell in cells:
                require(cell.data_type not in ("f", "e"), "Replace Excel formulas and errors with values.")
                value = cell.value
                if isinstance(value, int) and re.fullmatch("0{2,32}", cell.number_format or ""):
                    value = str(value).zfill(len(cell.number_format))
                elif cell.data_type == "n" and cell.number_format and "%" in cell.number_format and value is not None:
                    value = round(value * 100, 10)
                row.append("" if value is None else str(value))
            yield row
    finally:
        book.close()


def parse(file):
    name = file.filename or ""
    ext = name.lower().split(".")[-1]
    require("." in name and ext in ("xlsx", "csv"), "Choose a CSV or XLSX file.", 415)
    require(len(name) <= 255 and not re.search(r"[/\\\x00-\x1f]", name), "Invalid filename.")
    data = file.file.read(LIMIT + 1)
    require(len(data) <= LIMIT, "File exceeds 5 MiB.", 413)
    require(data, "File is empty.")
    try:
        if ext == "csv":
            require(b"\x00" not in data, "Expected UTF-8 CSV.")
            rows = csv.reader(io.StringIO(data.decode("utf-8-sig"), newline=""), strict=True)
        else:
            rows = excel_rows(data)
        headers = next(rows, [])
        require(1 <= len(headers) <= 50 and all(h.strip() for h in headers)
                and len(set(headers)) == len(headers), "Provide 1–50 unique, nonblank headers.")
        require(all(len(h) <= 200 for h in headers), "Headers must be at most 200 characters.")
        records = []
        characters = 0
        for number, row in enumerate(rows, 1):
            require(number <= 10000, "Limit is 10,000 data rows.", 413)
            if ext == "xlsx" or not row:
                row += [""] * (len(headers) - len(row))
            require(len(row) == len(headers), f"Wrong column count on data row {number}.")
            characters += sum(map(len, row))
            require(characters <= LIMIT and all(len(v) <= 4096 for v in row),
                    "Decoded values exceed 5 Mi characters or 4,096 per cell.", 413)
            records.append(dict(zip(headers, row)))
        require(any(v.strip() for r in records for v in r.values()), "No data rows found.")
        return name, data, headers, records
    except HTTPException:
        raise
    except Exception as exc:
        raise HTTPException(422, "Malformed file. Use UTF-8 CSV or a valid XLSX workbook.") from exc
