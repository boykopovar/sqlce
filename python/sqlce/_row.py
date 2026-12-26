def _fold_column_name(value):
    return "".join(
        chr(ord(char) - 0xFEE0) if "！" <= char <= "～" else char
        for char in value
    ).casefold()


class RowDict(dict):
    def __missing__(self, key):
        if isinstance(key, str):
            folded = _fold_column_name(key)
            for name, value in self.items():
                if _fold_column_name(name) == folded:
                    return value
        raise KeyError(key)

    def get(self, key, default=None):
        try:
            return self[key]
        except KeyError:
            return default

    def __contains__(self, key):
        try:
            self[key]
            return True
        except KeyError:
            return False
