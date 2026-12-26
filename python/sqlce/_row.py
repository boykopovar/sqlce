class RowDict(dict):
    def __missing__(self, key):
        if isinstance(key, str):
            folded = key.casefold()
            for name, value in self.items():
                if name.casefold() == folded:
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
