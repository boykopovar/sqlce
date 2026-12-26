import argparse
import dataclasses
import datetime
import hashlib
import importlib
import json
import shutil
import sys
from collections import Counter
from pathlib import Path

from tests.portable.codec import verify_roundtrip


class RejectLibrary:
    def find_spec(self, fullname, path=None, target=None):
        if fullname == "sqlce" or fullname.startswith("sqlce."):
            raise RuntimeError("reference generation must not import sqlce")


def snapshot(scenario, output, label, lookups=()):
    from tests.infrastructure.sdf_factory import (
        identifier_lookup_via_runtime,
        list_tables_via_runtime,
        read_rows_via_runtime,
        row_count_via_runtime,
        table_schema_via_runtime,
    )

    target = output / (label + ".sdf")
    shutil.copyfile(scenario.path, target)
    tables = {}
    results = []
    with scenario.open_connection() as connection:
        for name in sorted(list_tables_via_runtime(connection)):
            rows = list(read_rows_via_runtime(connection, "[" + name + "]"))
            count = row_count_via_runtime(connection, "[" + name + "]")
            assert len(rows) == count
            tables[name] = {
                "schema": list(table_schema_via_runtime(connection, name)),
                "count": count,
                "rows": rows,
            }
        for table, column, table_lookup, column_lookup in lookups:
            assert identifier_lookup_via_runtime(connection, table, column)
            results.append(
                {
                    "table": table,
                    "column": column,
                    "table_lookup": table_lookup,
                    "column_lookup": column_lookup,
                    "table_found": identifier_lookup_via_runtime(
                        connection, table_lookup, column
                    ),
                    "column_found": identifier_lookup_via_runtime(
                        connection, table, column_lookup
                    ),
                }
            )
    return {
        "lookups": results,
        "file": target.name,
        "sha256": hashlib.sha256(target.read_bytes()).hexdigest(),
        "password": scenario.password,
        "version": scenario.version,
        "tables": tables,
    }


def generate(output):
    sys.meta_path.insert(0, RejectLibrary())
    from tests.infrastructure.scenarios import (
        ALL_SCENARIO_NAMES,
        SdfScenario,
        build_scenario,
    )
    from tests.infrastructure.sdf_factory import (
        create_password_protected_database,
        execute_non_query,
        read_rows_via_runtime,
    )
    from tests.infrastructure.table_spec import ColumnSpec, TableSpec, build_table

    output.mkdir(parents=True, exist_ok=False)
    working = output / "working"
    working.mkdir()
    specs = {}
    for module_name in (
        "sample_tables",
        "edge_case_tables",
        "catalog_continuation_tables",
    ):
        module = importlib.import_module("tests.tables." + module_name)
        for value in vars(module).values():
            values = value if isinstance(value, tuple) else (value,)
            for spec in values:
                if isinstance(spec, TableSpec):
                    specs[spec.name] = spec
    specs["WireEdges"] = TableSpec(
        name="WireEdges",
        columns=(
            ColumnSpec("Id", "int"),
            ColumnSpec("Label", "nvarchar(100)"),
            ColumnSpec("Body", "ntext"),
            ColumnSpec("Payload", "image"),
            ColumnSpec("Stamp", "datetime"),
        ),
        rows=(
            (
                1,
                "Text\U0001f600é",
                "Text\U0001f600é" * 1000,
                bytes(range(256)) * 30,
                datetime.datetime(2020, 1, 1, 0, 0, 0, 3000),
            ),
            (2, "", "", b"", datetime.datetime(2020, 1, 1, 0, 0, 0, 7000)),
            (3, None, None, None, datetime.datetime(2020, 1, 1, 23, 59, 59, 997000)),
        ),
    )
    all_types = specs["AllColumnTypes"]
    specs[all_types.name] = dataclasses.replace(
        all_types,
        rows=all_types.rows + ((None,) * len(all_types.columns),) + all_types.rows,
    )
    required_types = {
        "tinyint",
        "smallint",
        "int",
        "bigint",
        "nchar",
        "nvarchar",
        "ntext",
        "binary",
        "varbinary",
        "image",
        "datetime",
        "uniqueidentifier",
        "bit",
        "real",
        "float",
        "money",
        "numeric",
    }
    observed_types = {
        column.sql_type.split("(", 1)[0].lower()
        for spec in specs.values()
        for column in spec.columns
    }
    assert observed_types == required_types
    cases = []
    for name in ALL_SCENARIO_NAMES:
        scenario = build_scenario(name, working)
        with scenario.open_connection() as connection:
            for spec in specs.values():
                build_table(connection, spec, scenario.version)
                actual = read_rows_via_runtime(connection, "[" + spec.name + "]")
                assert Counter(
                    tuple(row[column.name] for column in spec.columns) for row in actual
                ) == Counter(spec.rows), spec.name
            execute_non_query(
                connection,
                "CREATE TABLE History (Id int, Label nvarchar(20), Body ntext, A int, B int, C int, D int, E int)",
            )
            execute_non_query(
                connection,
                "INSERT INTO History VALUES (1, N'old', N'"
                + "x" * 300
                + "', 2, 3, 4, 5, 6)",
            )
            execute_non_query(connection, "ALTER TABLE History ADD Extra int")
            execute_non_query(
                connection,
                "INSERT INTO History VALUES (2, N'new', NULL, 3, 4, 5, 6, 7, 8)",
            )
            lookups = []
            for index, (stored, lookup) in enumerate(
                [
                    ("Shippers", "SHIPPERS"),
                    ("Händler", "HÄNDLER"),
                    ("Straße", "STRASSE"),
                    ("Σ", "ς"),
                    ("I", "ı"),
                    ("İ", "i"),
                    ("é", "e"),
                    ("Ａ", "A"),
                    ("ﬀ", "ff"),
                    ("K", "K"),
                ]
            ):
                table, column = "T" + str(index) + stored, "C" + stored
                execute_non_query(
                    connection, f"CREATE TABLE [{table}] ([{column}] int)"
                )
                execute_non_query(connection, f"INSERT INTO [{table}] VALUES (1)")
                lookups.append((table, column, "T" + str(index) + lookup, "C" + lookup))
        cases.append(snapshot(scenario, output, name, lookups))
        scenario.compact()
        cases.append(snapshot(scenario, output, name + "_compact", lookups))
    for version in ("3.5", "4.0"):
        for mode in ("Engine Default", "Platform Default"):
            for index, password in enumerate(("Tést密码", "é" * 40, "a" * 38 + "😀")):
                path = create_password_protected_database(
                    working, password, mode, version=version
                )
                scenario = SdfScenario("unicode", path, password, version, mode)
                with scenario.open_connection() as connection:
                    build_table(connection, specs["AllColumnTypes"], version)
                cases.append(
                    snapshot(
                        scenario,
                        output,
                        f"unicode_{version}_{mode.replace(' ', '_')}_{index}",
                    )
                )
    (output / "reference.json").write_text(
        verify_roundtrip(
            {
                "format": 1,
                "sql_types": sorted(observed_types),
                "cases": cases,
            }
        ),
        encoding="utf-8",
    )
    shutil.rmtree(working)
    print(f"Generated {len(cases)} snapshots, {len(specs)} table specifications")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    generate(parser.parse_args().output)
