"""Use inside a database.connection context. The caller controls the transaction."""
import json


def create_dataset(db, filename, mapping=None, source_file=None):
    return db.execute(
        "INSERT INTO datasets(filename,mapping,source_file) VALUES(?,?,?)",
        (filename, json.dumps(mapping or {}), source_file)
    ).lastrowid


# Only these fixed SQL identifiers can be used by add() and rows().
_COLUMNS = {
    "departments": "name",
    "classes": "department_id name",
    "sections": "class_id name",
    "subjects": "name",
    "students": "identifier name",
    "periods": "name position",
    "original_records": "row_number payload",
    "clean_versions": "revision review_notes",
    "clean_records": "version_id original_id student_id section_id subject_id period_id marks maximum",
    "attendance": "record_id percentage",
    "interventions": "student_id notes follow_up status",
    "thresholds": "criterion percentage",
}


class Repository:
    def __init__(self, db, dataset_id):
        self.db = db
        self.dataset_id = dataset_id

    def add(self, table, **values):
        allowed = _COLUMNS[table].split()
        if not values or not values.keys() <= set(allowed):
            raise ValueError("Unknown or missing fields")
        if table == "original_records":
            values["payload"] = json.dumps(values["payload"], allow_nan=False)
        fields = [key for key in allowed if key in values]
        args = [self.dataset_id, *(values[key] for key in fields)]
        sql = f"INSERT INTO {table}(dataset_id,{','.join(fields)}) VALUES({','.join('?' for _ in args)})"
        return self.db.execute(sql, args).lastrowid

    def rows(self, table):
        if table not in _COLUMNS:
            raise ValueError("Unknown table")
        return self.db.execute(
            f"SELECT * FROM {table} WHERE dataset_id=? ORDER BY id", (self.dataset_id,)
        ).fetchall()

    def find(self, table, row_id):
        if table not in _COLUMNS:
            raise ValueError("Unknown table")
        return self.db.execute(
            f"SELECT * FROM {table} WHERE dataset_id=? AND id=?", (self.dataset_id, row_id)
        ).fetchone()

    def record_page(self, filters, page, page_size):
        columns = {
            "version_id": "r.version_id", "student_id": "r.student_id",
            "section_id": "r.section_id", "class_id": "s.class_id",
            "department_id": "c.department_id", "subject_id": "r.subject_id",
            "period_id": "r.period_id",
        }
        source = """
            FROM clean_records r
            JOIN sections s ON s.dataset_id=r.dataset_id AND s.id=r.section_id
            JOIN classes c ON c.dataset_id=r.dataset_id AND c.id=s.class_id
            LEFT JOIN attendance a ON a.dataset_id=r.dataset_id AND a.record_id=r.id
            WHERE r.dataset_id=?
        """
        source += "".join(f" AND {columns[key]}=?" for key in filters)
        args = [self.dataset_id, *filters.values()]
        total = self.db.execute("SELECT COUNT(*) " + source, args).fetchone()[0]
        fields = "SELECT r.*,s.class_id,c.department_id,a.percentage AS attendance "
        rows = self.db.execute(fields + source + " ORDER BY r.id LIMIT ? OFFSET ?",
                               [*args, page_size, (page - 1) * page_size])
        return total, [dict(row) for row in rows]

    def results(self, version_id):
        return self.db.execute("""
            SELECT s.identifier, s.name, sub.name, p.name, r.marks, r.maximum, a.percentage
            FROM clean_records r
            JOIN students s ON s.id=r.student_id AND s.dataset_id=r.dataset_id
            JOIN subjects sub ON sub.id=r.subject_id AND sub.dataset_id=r.dataset_id
            JOIN periods p ON p.id=r.period_id AND p.dataset_id=r.dataset_id
            LEFT JOIN attendance a ON a.record_id=r.id AND a.dataset_id=r.dataset_id
            WHERE r.dataset_id=? AND r.version_id=?
            ORDER BY p.position, s.identifier, sub.name
        """, (self.dataset_id, version_id)).fetchall()

    def set_threshold(self, criterion, percentage):
        self.db.execute("""
            INSERT INTO thresholds(dataset_id,criterion,percentage) VALUES(?,?,?)
            ON CONFLICT(dataset_id,criterion) DO UPDATE SET percentage=excluded.percentage
        """, (self.dataset_id, criterion, percentage))

    def update_follow_up(self, intervention_id, status, follow_up):
        return self.db.execute("""
            UPDATE interventions SET status=?, follow_up=? WHERE dataset_id=? AND id=?
        """, (status, follow_up, self.dataset_id, intervention_id)).rowcount
