import datetime
import decimal
import json
import random
import struct
import uuid

import pytest

from tests.portable.codec import decode, dumps, encode, loads, verify_roundtrip


@pytest.mark.parametrize(
    "value, expected",
    [
        (None, ["null", None]),
        (False, ["bool", False]),
        (True, ["bool", True]),
        (0, ["int", "0"]),
        (-(2**63), ["int", "-9223372036854775808"]),
        (2**63 - 1, ["int", "9223372036854775807"]),
        (1.0, ["float64", "3ff0000000000000"]),
        (-0.0, ["float64", "8000000000000000"]),
        (float("inf"), ["float64", "7ff0000000000000"]),
        (float("-inf"), ["float64", "fff0000000000000"]),
        (decimal.Decimal("-123.4500"), ["decimal", [1, [1, 2, 3, 4, 5, 0, 0], -4]]),
        (decimal.Decimal("-0.00"), ["decimal", [1, [0], -2]]),
        ("", ["str", ""]),
        ("a\x00\U0001f600", ["str", "a\x00\U0001f600"]),
        (b"", ["bytes", ""]),
        (b"\x00\x01\xff", ["bytes", "AAH/"]),
        (
            uuid.UUID("00112233-4455-6677-8899-aabbccddeeff"),
            ["uuid", "00112233445566778899aabbccddeeff"],
        ),
        (
            datetime.datetime(1753, 1, 1),
            ["datetime", ["1753-01-01T00:00:00.000000", 0]],
        ),
        (
            datetime.datetime(9999, 12, 31, 23, 59, 59, 997000),
            ["datetime", ["9999-12-31T23:59:59.997000", 0]],
        ),
    ],
)
def test_wire_vectors(value, expected):
    assert encode(value) == expected
    assert json.loads(dumps(value)) == expected
    restored = decode(expected)
    assert type(restored) is type(value)
    assert restored == value
    assert encode(restored) == expected


def test_all_float_bits():
    generator = random.Random(147)
    patterns = [
        0,
        1,
        0x8000000000000000,
        0x7FF0000000000001,
        0x7FF8000000000042,
        0xFFF8000000000001,
    ]
    patterns += [generator.getrandbits(64) for _ in range(4096)]
    for bits in patterns:
        raw = bits.to_bytes(8, "big")
        value = struct.unpack(">d", raw)[0]
        assert encode(value) == ["float64", raw.hex()]
        assert struct.pack(">d", loads(dumps(value))) == raw


def test_decimal_precision_is_independent_of_context():
    values = [
        "9" * 38,
        "-" + "9" * 38,
        "0." + "0" * 36 + "1",
        "9." + "9" * 37,
        "100.0000",
    ]
    with decimal.localcontext() as context:
        context.prec = 2
        for text in values:
            original = decimal.Decimal(text)
            restored = loads(dumps(original))
            assert restored.as_tuple() == original.as_tuple()


def test_nested_types_and_empty_values():
    value = {
        "rows": [None, False, 0, "", b"", bytes(range(256))],
        "tuple": (1, "x"),
        "empty": {},
        "list": [],
    }
    restored = loads(verify_roundtrip(value))
    assert restored == value
    assert type(restored["tuple"]) is tuple
    assert type(restored["rows"][1]) is bool
    assert type(restored["rows"][2]) is int


def test_datetime_offset_and_fold():
    value = datetime.datetime(
        2020,
        11,
        1,
        1,
        30,
        0,
        123456,
        tzinfo=datetime.timezone(datetime.timedelta(hours=-4)),
        fold=1,
    )
    restored = loads(dumps(value))
    assert restored == value
    assert restored.fold == 1
    assert restored.utcoffset() == value.utcoffset()


@pytest.mark.parametrize(
    "node",
    [
        ["unknown", "x"],
        ["null", 0],
        ["bool", 1],
        ["str", 2],
        ["float64", "00"],
        ["bytes", "!"],
        ["dict", [[["str", "x"], ["int", "1"]], [["str", "x"], ["int", "2"]]]],
    ],
)
def test_invalid_payloads_fail(node):
    with pytest.raises((ValueError, TypeError)):
        decode(node)


def test_unsupported_values_fail():
    with pytest.raises(TypeError):
        dumps(object())
