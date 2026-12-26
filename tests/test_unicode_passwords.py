from pathlib import Path

import pytest
from sqlce import SqlceDatabase

from tests.infrastructure.sdf_factory import (
    ENGINE_DEFAULT_MODE,
    PLATFORM_DEFAULT_MODE,
    SDF_VERSION_35,
    SDF_VERSION_40,
    create_password_protected_database,
    execute_non_query,
    open_connection,
)


@pytest.mark.parametrize("version", [SDF_VERSION_35, SDF_VERSION_40])
@pytest.mark.parametrize("mode", [ENGINE_DEFAULT_MODE, PLATFORM_DEFAULT_MODE])
@pytest.mark.parametrize("password", ["Tést密码", "é" * 40, "a" * 38 + "😀"])
def test_unicode_password(sdf_dir: Path, version: str, mode: str, password: str) -> None:
    path = create_password_protected_database(sdf_dir, password, mode, version=version)
    with open_connection(path, password, version) as connection:
        execute_non_query(connection, "CREATE TABLE Items (Id int)")
        execute_non_query(connection, "INSERT INTO Items VALUES (1)")

    db = SqlceDatabase(str(path), password)
    assert db.read_table("Items") == [{"Id": 1}]
    assert SqlceDatabase.verify_password(str(path), password)
    assert not SqlceDatabase.verify_password(str(path), "wrong")
