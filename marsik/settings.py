"""Settings of the application, stored with QSettings."""
from PySide6.QtCore import QObject, QSettings, Signal

# Every setting and its default value; the type of the default is the type
# of the setting
DEFAULTS = {
    "indicator/active": False,
    "indicator/show_shape": True,
    "indicator/shape": 1,
    "indicator/size": 60,
    "indicator/opacity": 180,
    "indicator/color": "#99c1f1",
    "indicator/left_enabled": True,
    "indicator/middle_enabled": True,
    "indicator/right_enabled": True,
    "indicator/left_color": "#f66151",
    "indicator/middle_color": "#f9f06b",
    "indicator/right_color": "#8ff0a4",
    "trail/enabled": True,
    "trail/trigger": "ctrl",
    "trail/effect": "line",
    "trail/shape": 0,
    "trail/size": 60,
    "trail/line_width": 15.0,
    "trail/duration": 400,
    "trail/color": "#99c1f1",
    "cat/enabled": True,
    "cat/size": 190,
    "cat/stop_distance": 150,
}

# Allowed values: (minimum, maximum) for numbers, a tuple of names for choices
LIMITS = {
    "indicator/shape": (1, 19),
    "indicator/size": (1, 500),
    "indicator/opacity": (1, 255),
    "trail/trigger": ("ctrl", "always"),
    "trail/effect": ("ripples", "line", "comet", "sparkles"),
    "trail/shape": (0, 19),
    "trail/size": (1, 500),
    "trail/line_width": (1.0, 30.0),
    "trail/duration": (100, 5000),
    "cat/size": (48, 384),
    "cat/stop_distance": (0, 500),
}


def _convert(key, value):
    """Brings a stored value to the type and range of the setting."""
    default = DEFAULTS[key]
    try:
        if isinstance(default, bool):
            if isinstance(value, str):
                value = value.strip().lower() in ("true", "1", "yes")
            value = bool(value)
        elif isinstance(default, int):
            value = int(float(value))
        elif isinstance(default, float):
            value = float(value)
        else:
            value = str(value)
    except (TypeError, ValueError):
        return default

    limits = LIMITS.get(key)
    if limits is None:
        return value
    if isinstance(default, str):
        return value if value in limits else default
    return min(limits[1], max(limits[0], value))


class Settings(QObject):
    """Typed access to the settings; emits changed(key) on every change."""

    changed = Signal(str)

    def __init__(self, store=None, parent=None):
        super().__init__(parent)
        self._store = store if store is not None else QSettings()
        self._values = {key: _convert(key, self._store.value(key, default))
                        for key, default in DEFAULTS.items()}

    def get(self, key):
        return self._values[key]

    def set(self, key, value):
        value = _convert(key, value)
        if value == self._values[key]:
            return
        self._values[key] = value
        self._store.setValue(key, value)
        self.changed.emit(key)

    def reset(self):
        for key, default in DEFAULTS.items():
            self.set(key, default)
