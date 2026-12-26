import base64
import datetime
import decimal
import json
import struct
import uuid


def encode(value):
    kind = type(value)
    if value is None:
        return ["null", None]
    if kind is bool:
        return ["bool", value]
    if kind is int:
        return ["int", str(value)]
    if kind is float:
        return ["float64", struct.pack(">d", value).hex()]
    if kind is decimal.Decimal:
        parts = value.as_tuple()
        return ["decimal", [parts.sign, list(parts.digits), parts.exponent]]
    if kind is datetime.datetime:
        return ["datetime", [value.isoformat(timespec="microseconds"), value.fold]]
    if kind is uuid.UUID:
        return ["uuid", value.hex]
    if kind is bytes:
        return ["bytes", base64.b64encode(value).decode("ascii")]
    if kind is str:
        return ["str", value]
    if kind in (list, tuple):
        return ["list" if kind is list else "tuple", [encode(item) for item in value]]
    if kind is dict:
        return ["dict", [[encode(key), encode(item)] for key, item in value.items()]]
    raise TypeError(f"unsupported reference type: {kind}")


def decode(node):
    if not isinstance(node, list) or len(node) != 2:
        raise ValueError("invalid typed value")
    tag, value = node
    if tag == "null" and value is None:
        return None
    if tag == "bool" and type(value) is bool:
        return value
    if tag == "int" and type(value) is str:
        return int(value)
    if tag == "float64" and type(value) is str and len(value) == 16:
        return struct.unpack(">d", bytes.fromhex(value))[0]
    if tag == "decimal":
        sign, digits, exponent = value
        return decimal.Decimal((sign, tuple(digits), exponent))
    if tag == "datetime":
        text, fold = value
        return datetime.datetime.fromisoformat(text).replace(fold=fold)
    if tag == "uuid":
        return uuid.UUID(hex=value)
    if tag == "bytes":
        return base64.b64decode(value, validate=True)
    if tag == "str" and type(value) is str:
        return value
    if tag in ("list", "tuple"):
        items = [decode(item) for item in value]
        return items if tag == "list" else tuple(items)
    if tag == "dict":
        result = {}
        for key, item in value:
            key = decode(key)
            if key in result:
                raise ValueError("duplicate reference key")
            result[key] = decode(item)
        return result
    raise ValueError(f"invalid reference tag or payload: {tag}")


def dumps(value):
    return json.dumps(
        encode(value), ensure_ascii=True, separators=(",", ":"), allow_nan=False
    )


def loads(text):
    return decode(json.loads(text))


def verify_roundtrip(value):
    serialized = dumps(value)
    if dumps(loads(serialized)) != serialized:
        raise AssertionError("reference serialization changed a typed value")
    return serialized
