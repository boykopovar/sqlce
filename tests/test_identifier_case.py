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
