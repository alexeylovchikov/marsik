"""Shared pieces of the tests: an offscreen application and fake input."""
import os
import tempfile

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

from PySide6.QtCore import QSettings  # noqa: E402
from PySide6.QtWidgets import QApplication  # noqa: E402

from marsik.inputs import InputState  # noqa: E402
from marsik.settings import Settings  # noqa: E402

_application = None


def application():
    global _application
    if _application is None:
        _application = QApplication.instance() or QApplication([])
    return _application


def temporary_settings():
    """Settings in a throwaway file, so the tests never touch the real ones."""
    application()
    handle, path = tempfile.mkstemp(suffix=".ini")
    os.close(handle)
    return Settings(QSettings(path, QSettings.Format.IniFormat)), path


def state(x=0, y=0, left=False, middle=False, right=False, ctrl=False):
    return InputState(x, y, left, middle, right, ctrl)


class FakeInputs:
    backend = "fake"

    def __init__(self):
        self.state = state()

    def poll(self):
        return self.state
