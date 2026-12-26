import collections
import datetime
import decimal
import uuid
import hashlib

from sqlce import LazyLob, SqlceDatabase

from tests.portable.codec import dumps


SQL_TYPES = {
    "tinyint": int,
    "smallint": int,
    "int": int,
    "bigint": int,
    "bit": bool,
    "real": float,
    "float": float,
    "money": decimal.Decimal,
    "numeric": decimal.Decimal,
    "datetime": datetime.datetime,
    "uniqueidentifier": uuid.UUID,
    "nchar": str,
    "nvarchar": str,
    "ntext": str,
    "binary": bytes,
    "varbinary": bytes,
    "image": bytes,
}


def canonical_rows(rows, schema, native=False):
    result = []
    for row in rows:
        cells = {}
        for column in schema:
            name = column["name"]
            value = row[name]
            if isinstance(value, LazyLob):
                value = value.read()
            expected_type = SQL_TYPES[column["type_name"]]
            if native and column["type_name"] == "money":
                expected_type = float
            if value is not None:
                assert type(value) is expected_type, (name, type(value), expected_type)
            if value is not None and column["type_name"] == "money":
                value = float(value)
            cells[name] = value
        result.append(dumps(dict(sorted(cells.items()))))
    return collections.Counter(result)


def test_reference(reference_case):
    directory, case = reference_case
    path = directory / case["file"]
    assert path.parent == directory and path.suffix == ".sdf"
    assert hashlib.sha256(path.read_bytes()).hexdigest() == case["sha256"]
    db = (
        SqlceDatabase(str(path), case["password"])
        if case["password"]
        else SqlceDatabase(str(path))
    )
    assert sorted(db.list_tables()) == sorted(case["tables"])
    for name, table in case["tables"].items():
        schema = table["schema"]
        native_schema = db.table_schema(name)
        assert len(native_schema) == len(schema)
        for actual, expected in zip(native_schema, schema):
            for field in ("name", "type_name", "declared_size", "precision", "scale"):
                assert getattr(actual, field) == expected[field], (name, field)
        assert db.row_count(name) == table["count"]
        expected = canonical_rows(table["rows"], schema)
        assert canonical_rows(db.read_table(name), schema, native=True) == expected, (
            name
        )
        assert (
            canonical_rows(list(db.iterate_table(name)), schema, native=True)
            == expected
        ), name


def test_identifier_reference(reference_case):
    directory, case = reference_case
    path = directory / case["file"]
    db = (
        SqlceDatabase(str(path), case["password"])
        if case["password"]
        else SqlceDatabase(str(path))
    )
    for lookup in case["lookups"]:
        try:
            db.read_table(lookup["table_lookup"])
            found = True
        except IndexError:
            found = False
        assert found is lookup["table_found"], lookup
        row = db.read_table(lookup["table"])[0]
        column = lookup["column_lookup"]
        assert (column in row) is lookup["column_found"], lookup
        if lookup["column_found"]:
            assert row[column] == row.get(column) == 1
        else:
            assert row.get(column) is None


def test_validation_does_not_load_engine():
    import sys

    assert "clr" not in sys.modules
    assert "tests.infrastructure.sqlce_runtime" not in sys.modules
