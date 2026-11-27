"""State of the mouse buttons and the Ctrl key, wherever the pointer is.

Qt only knows about the events its own windows receive, so the state is asked
from the system. The pointer position still comes from QCursor.pos(): it is in
Qt's logical coordinates, which is what the windows are placed in.
"""
import ctypes
import ctypes.util
import sys
from dataclasses import dataclass

from PySide6.QtCore import Qt
from PySide6.QtGui import QCursor, QGuiApplication


@dataclass(frozen=True)
class InputState:
    x: int
    y: int
    left: bool
    middle: bool
    right: bool
    ctrl: bool


class _QtBackend:
    """Fallback: sees buttons and keys only while a window of ours has them."""

    name = "qt"

    def buttons(self):
        buttons = QGuiApplication.mouseButtons()
        modifiers = QGuiApplication.queryKeyboardModifiers()
        return (bool(buttons & Qt.MouseButton.LeftButton),
                bool(buttons & Qt.MouseButton.MiddleButton),
                bool(buttons & Qt.MouseButton.RightButton),
                bool(modifiers & Qt.KeyboardModifier.ControlModifier))


class _X11Backend:
    name = "x11"

    _BUTTON1 = 1 << 8   # left
    _BUTTON2 = 1 << 9   # middle
    _BUTTON3 = 1 << 10  # right
    _CONTROL = 1 << 2

    def __init__(self):
        library = ctypes.util.find_library("X11")
        if not library:
            raise OSError("libX11 not found")
        self._x11 = ctypes.CDLL(library)
        self._x11.XOpenDisplay.restype = ctypes.c_void_p
        self._x11.XOpenDisplay.argtypes = [ctypes.c_char_p]
        self._x11.XDefaultRootWindow.restype = ctypes.c_ulong
        self._x11.XDefaultRootWindow.argtypes = [ctypes.c_void_p]
        self._x11.XQueryPointer.argtypes = [
            ctypes.c_void_p, ctypes.c_ulong,
            ctypes.POINTER(ctypes.c_ulong), ctypes.POINTER(ctypes.c_ulong),
            ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_int), ctypes.POINTER(ctypes.c_int),
            ctypes.POINTER(ctypes.c_uint)]
        self._display = self._x11.XOpenDisplay(None)
        if not self._display:
            raise OSError("cannot open the X display")
        self._root = self._x11.XDefaultRootWindow(self._display)

    def buttons(self):
        root = ctypes.c_ulong()
        child = ctypes.c_ulong()
        root_x, root_y, win_x, win_y = (ctypes.c_int() for _ in range(4))
        mask = ctypes.c_uint()
        self._x11.XQueryPointer(self._display, self._root, ctypes.byref(root), ctypes.byref(child),
                                ctypes.byref(root_x), ctypes.byref(root_y),
                                ctypes.byref(win_x), ctypes.byref(win_y), ctypes.byref(mask))
        value = mask.value
        return (bool(value & self._BUTTON1), bool(value & self._BUTTON2),
                bool(value & self._BUTTON3), bool(value & self._CONTROL))


class _WindowsBackend:
    name = "windows"

    _VK_LBUTTON = 0x01
    _VK_RBUTTON = 0x02
    _VK_MBUTTON = 0x04
    _VK_CONTROL = 0x11
    _SM_SWAPBUTTON = 23

    def __init__(self):
        self._user32 = ctypes.windll.user32
        self._user32.GetAsyncKeyState.restype = ctypes.c_short

    def _down(self, key):
        return bool(self._user32.GetAsyncKeyState(key) & 0x8000)

    def buttons(self):
        left = self._down(self._VK_LBUTTON)
        right = self._down(self._VK_RBUTTON)
        # GetAsyncKeyState reports the physical buttons
        if self._user32.GetSystemMetrics(self._SM_SWAPBUTTON):
            left, right = right, left
        return left, self._down(self._VK_MBUTTON), right, self._down(self._VK_CONTROL)


class _MacBackend:
    name = "macos"

    _COMBINED_SESSION_STATE = 0
    _CONTROL_FLAG = 1 << 18

    def __init__(self):
        library = ctypes.util.find_library("ApplicationServices")
        if not library:
            raise OSError("ApplicationServices not found")
        self._services = ctypes.CDLL(library)
        self._services.CGEventSourceButtonState.restype = ctypes.c_bool
        self._services.CGEventSourceButtonState.argtypes = [ctypes.c_int32, ctypes.c_uint32]
        self._services.CGEventSourceFlagsState.restype = ctypes.c_uint64
        self._services.CGEventSourceFlagsState.argtypes = [ctypes.c_int32]

    def buttons(self):
        state = self._COMBINED_SESSION_STATE
        pressed = self._services.CGEventSourceButtonState
        flags = self._services.CGEventSourceFlagsState(state)
        # Buttons: 0 left, 1 right, 2 center
        return (bool(pressed(state, 0)), bool(pressed(state, 2)), bool(pressed(state, 1)),
                bool(flags & self._CONTROL_FLAG))


def _create_backend():
    try:
        if sys.platform == "win32":
            return _WindowsBackend()
        if sys.platform == "darwin":
            return _MacBackend()
        if QGuiApplication.platformName() == "xcb":
            return _X11Backend()
    except (OSError, AttributeError) as error:
        print(f"marsik: system input is not available ({error}); "
              "clicks and Ctrl are seen only over the windows of the application", file=sys.stderr)
    return _QtBackend()


class Inputs:
    """Polls the pointer, the mouse buttons and Ctrl."""

    def __init__(self):
        self._backend = _create_backend()

    @property
    def backend(self):
        return self._backend.name

    def poll(self):
        position = QCursor.pos()
        left, middle, right, ctrl = self._backend.buttons()
        return InputState(position.x(), position.y(), left, middle, right, ctrl)
