import datetime
import decimal
import uuid
from typing import Dict, Union

from sqlce._sqlce_native import (
    ColumnSchema,
    EncryptionMode,
    FormatVersion,
    InvalidPasswordError,
    LazyLob,
    SqlceDatabase,
    TableRowIterator,
    UnsupportedEncryptionModeError,
)

ColumnValue = Union[
    None,
    int,
    float,
    bool,
    str,
    bytes,
    datetime.datetime,
    decimal.Decimal,
    uuid.UUID,
    LazyLob,
]
Row = Dict[str, ColumnValue]

__all__ = [
    "ColumnSchema",
    "ColumnValue",
    "EncryptionMode",
    "FormatVersion",
    "InvalidPasswordError",
    "LazyLob",
    "Row",
    "SqlceDatabase",
    "TableRowIterator",
    "UnsupportedEncryptionModeError",
]
