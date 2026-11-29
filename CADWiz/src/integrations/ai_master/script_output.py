"""Bounded Python diagnostic output for a single isolated edit job."""
import contextlib


class ScriptOutput:
    LIMIT = 8192

    def __init__(self):
        self.text = ""
        self.truncated = False
        self._redirect = contextlib.redirect_stdout(self)

    def write(self, value):
        available = self.LIMIT - len(self.text)
        self.text += value[:available]
        self.truncated = self.truncated or len(value) > available
        return len(value)

    def flush(self):
        pass

    def __enter__(self):
        self._redirect.__enter__()
        return self

    def __exit__(self, *args):
        return self._redirect.__exit__(*args)
