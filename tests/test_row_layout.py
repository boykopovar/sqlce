import pytest

from tests.infrastructure.custom_sdf import assert_table_rows_match_runtime
from tests.infrastructure.scenarios import SdfScenario
from tests.infrastructure.sdf_factory import execute_non_query


@pytest.mark.parametrize("added_type", ["int", "bit", "nvarchar(20)"])
def test_rows_written_before_add_column(sdf_scenario: SdfScenario, added_type: str) -> None:
    with sdf_scenario.open_connection() as connection:
        execute_non_query(
            connection,
            "CREATE TABLE HistoryRows (Id int, Label nvarchar(20), Body ntext, "
            "A int, B int, C int, D int, E int)",
        )
        execute_non_query(connection, f"INSERT INTO HistoryRows VALUES (1, N'old', N'{'x' * 300}', 2, 3, 4, 5, 6)")
        execute_non_query(connection, f"ALTER TABLE HistoryRows ADD Extra {added_type}")
        execute_non_query(connection, "INSERT INTO HistoryRows VALUES (2, N'new', NULL, 3, 4, 5, 6, 7, 1)")

    db = sdf_scenario.open_database()
    with sdf_scenario.open_connection() as connection:
        assert_table_rows_match_runtime(connection, db, "HistoryRows")
