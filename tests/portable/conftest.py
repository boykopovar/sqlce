from pathlib import Path

import pytest

from tests.portable.codec import loads


def pytest_addoption(parser):
    parser.addoption("--reference-dir", type=Path)


def pytest_generate_tests(metafunc):
    if "reference_case" not in metafunc.fixturenames:
        return
    directory = metafunc.config.getoption("--reference-dir")
    if directory is None:
        pytest.skip("--reference-dir is required")
    document = loads((directory / "reference.json").read_text(encoding="utf-8"))
    if document["format"] != 1 or not document["cases"]:
        raise pytest.UsageError("invalid or empty reference corpus")
    required = {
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
    if set(document["sql_types"]) != required:
        raise pytest.UsageError("reference does not cover every supported SQL type")
    metafunc.parametrize(
        "reference_case",
        [(directory, case) for case in document["cases"]],
        ids=[case["file"] for case in document["cases"]],
    )
