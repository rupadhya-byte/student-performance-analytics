CREATE TABLE IF NOT EXISTS app_metadata (key TEXT PRIMARY KEY, value TEXT NOT NULL);
INSERT OR IGNORE INTO app_metadata VALUES ('application', 'Student Tracker');

CREATE TABLE datasets (
    id INTEGER PRIMARY KEY,
    filename TEXT NOT NULL CHECK(length(trim(filename)) > 0),
    imported_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    mapping TEXT NOT NULL DEFAULT '{}' CHECK(json_valid(mapping) AND json_type(mapping)='object'),
    source_file BLOB
) STRICT;

CREATE TABLE departments (
    id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id),
    name TEXT NOT NULL CHECK(length(trim(name)) > 0),
    UNIQUE(dataset_id, id),
    UNIQUE(dataset_id, name)
) STRICT;

CREATE TABLE classes (
    id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id),
    department_id INTEGER NOT NULL,
    name TEXT NOT NULL CHECK(length(trim(name)) > 0),
    UNIQUE(dataset_id, id),
    UNIQUE(dataset_id, department_id, name),
    FOREIGN KEY(dataset_id, department_id) REFERENCES departments(dataset_id, id)
) STRICT;

CREATE TABLE sections (
    id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id),
    class_id INTEGER NOT NULL,
    name TEXT NOT NULL CHECK(length(trim(name)) > 0),
    UNIQUE(dataset_id, id),
    UNIQUE(dataset_id, class_id, name),
    FOREIGN KEY(dataset_id, class_id) REFERENCES classes(dataset_id, id)
) STRICT;

CREATE TABLE subjects (
    id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id),
    name TEXT NOT NULL CHECK(length(trim(name)) > 0),
    UNIQUE(dataset_id, id),
    UNIQUE(dataset_id, name)
) STRICT;

CREATE TABLE students (
    id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id),
    identifier TEXT NOT NULL CHECK(length(trim(identifier)) > 0),
    name TEXT NOT NULL CHECK(length(trim(name)) > 0),
    UNIQUE(dataset_id, id),
    UNIQUE(dataset_id, identifier)
) STRICT;

CREATE TABLE periods (
    id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id),
    name TEXT NOT NULL CHECK(length(trim(name)) > 0),
    position INTEGER NOT NULL CHECK(position >= 0),
    UNIQUE(dataset_id, id),
    UNIQUE(dataset_id, position)
) STRICT;

CREATE TABLE original_records (
    id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id),
    row_number INTEGER NOT NULL CHECK(row_number > 0),
    payload TEXT NOT NULL CHECK(json_valid(payload)),
    UNIQUE(dataset_id, id),
    UNIQUE(dataset_id, row_number)
) STRICT;

CREATE TABLE clean_versions (
    id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id),
    revision INTEGER NOT NULL CHECK(revision > 0),
    review_notes TEXT NOT NULL DEFAULT '',
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(dataset_id, id),
    UNIQUE(dataset_id, revision)
) STRICT;

CREATE TABLE clean_records (
    id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id),
    version_id INTEGER NOT NULL,
    original_id INTEGER NOT NULL,
    student_id INTEGER NOT NULL,
    section_id INTEGER NOT NULL,
    subject_id INTEGER NOT NULL,
    period_id INTEGER NOT NULL,
    marks REAL,
    maximum REAL CHECK(maximum > 0),
    CHECK(marks IS NULL OR (maximum IS NOT NULL AND marks BETWEEN 0 AND maximum)),
    UNIQUE(dataset_id, id),
    UNIQUE(dataset_id, version_id, student_id, subject_id, period_id),
    FOREIGN KEY(dataset_id, version_id) REFERENCES clean_versions(dataset_id, id),
    FOREIGN KEY(dataset_id, original_id) REFERENCES original_records(dataset_id, id),
    FOREIGN KEY(dataset_id, student_id) REFERENCES students(dataset_id, id),
    FOREIGN KEY(dataset_id, section_id) REFERENCES sections(dataset_id, id),
    FOREIGN KEY(dataset_id, subject_id) REFERENCES subjects(dataset_id, id),
    FOREIGN KEY(dataset_id, period_id) REFERENCES periods(dataset_id, id)
) STRICT;

CREATE TABLE attendance (
    id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id),
    record_id INTEGER NOT NULL,
    percentage REAL NOT NULL CHECK(percentage BETWEEN 0 AND 100),
    UNIQUE(dataset_id, id),
    UNIQUE(dataset_id, record_id),
    FOREIGN KEY(dataset_id, record_id) REFERENCES clean_records(dataset_id, id)
) STRICT;

CREATE TABLE thresholds (
    id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id),
    criterion TEXT NOT NULL CHECK(length(trim(criterion)) > 0),
    percentage REAL NOT NULL CHECK(percentage BETWEEN 0 AND 100),
    UNIQUE(dataset_id, id),
    UNIQUE(dataset_id, criterion)
) STRICT;

CREATE TABLE interventions (
    id INTEGER PRIMARY KEY,
    dataset_id INTEGER NOT NULL REFERENCES datasets(id),
    student_id INTEGER NOT NULL,
    notes TEXT NOT NULL CHECK(length(trim(notes)) > 0),
    follow_up TEXT CHECK(follow_up IS NULL OR (length(follow_up)=10 AND date(follow_up,'+0 days') IS follow_up)),
    status TEXT NOT NULL CHECK(status IN ('open','in_progress','closed')),
    created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(dataset_id, id),
    FOREIGN KEY(dataset_id, student_id) REFERENCES students(dataset_id, id)
) STRICT;

CREATE INDEX intervention_history ON interventions(dataset_id, student_id, created_at);
CREATE INDEX subject_results ON clean_records(dataset_id, version_id, subject_id, period_id);

CREATE TRIGGER preserve_source BEFORE UPDATE OF source_file ON datasets
BEGIN
    SELECT RAISE(ABORT, 'Source file is immutable');
END;

CREATE TRIGGER prevent_original_update BEFORE UPDATE ON original_records
BEGIN
    SELECT RAISE(ABORT, 'Original rows are immutable');
END;

CREATE TRIGGER prevent_original_delete BEFORE DELETE ON original_records
BEGIN
    SELECT RAISE(ABORT, 'Original rows are immutable');
END;
