import pytest

from tests.infrastructure.scenarios import SdfScenario
from tests.infrastructure.sdf_factory import execute_non_query, read_rows_via_runtime


@pytest.fixture(params=[("Shippers", "CompanyName"), ("Händler", "Kürzel")])
def named_table(sdf_scenario: SdfScenario, request):
    table, column = request.param
    with sdf_scenario.open_connection() as connection:
        execute_non_query(connection, f"CREATE TABLE [{table}] ([{column}] nvarchar(20))")
        execute_non_query(connection, f"INSERT INTO [{table}] VALUES (N'ABC')")
        expected = read_rows_via_runtime(connection, f"[{table}]")
    return sdf_scenario.open_database(), expected, table, column


def test_table_name_case(named_table) -> None:
    db, expected, table, column = named_table
    assert db.list_tables() == [table]
    assert db.row_count(table.lower()) == len(expected)
    assert db.table_schema(table.upper())[0].name == column
    assert db.read_table(table.upper()) == expected
    assert list(db.iterate_table(table.lower())) == expected


def test_column_name_case(named_table) -> None:
    db, expected, table, column = named_table
    for row in (db.read_table(table)[0], next(db.iterate_table(table))):
        assert list(row) == [column]
        assert row[column.upper()] == expected[0][column]
        assert row.get(column.lower()) == expected[0][column]
        assert column.upper() in row
        assert "missing" not in row
        with pytest.raises(KeyError):
            row["missing"]

@pytest.mark.parametrize("stored, lookup", [
    ("Straße", "STRASSE"),
    ("ẞ", "ß"),
    ("Σ", "ς"),
    ("Σ", "σ"),
    ("I", "ı"),
    ("I", "i"),
    ("İ", "i"),
    ("é", "e"),
    ("Ａ", "A"),
    ("ﬀ", "ff"),
    ("K", "K"),
])
def test_identifier_edge_cases_match_engine(sdf_scenario: SdfScenario, stored: str, lookup: str) -> None:
    from tests.infrastructure.sdf_factory import identifier_lookup_via_runtime

    table, column = "T" + stored, "C" + stored
    table_lookup, column_lookup = "T" + lookup, "C" + lookup
    with sdf_scenario.open_connection() as connection:
        execute_non_query(connection, f"CREATE TABLE [{table}] ([{column}] int)")
        execute_non_query(connection, f"INSERT INTO [{table}] VALUES (1)")
        assert identifier_lookup_via_runtime(connection, table, column)
        table_found = identifier_lookup_via_runtime(connection, table_lookup, column)
        column_found = identifier_lookup_via_runtime(connection, table, column_lookup)

    db = sdf_scenario.open_database()
    try:
        db.read_table(table_lookup)
        native_table_found = True
    except IndexError:
        native_table_found = False
    row = db.read_table(table)[0]
    assert (native_table_found, column_lookup in row) == (table_found, column_found)
    if column_found:
        assert row[column_lookup] == 1
        assert row.get(column_lookup) == 1
    else:
        with pytest.raises(KeyError):
            row[column_lookup]
        assert row.get(column_lookup) is None
