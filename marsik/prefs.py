"""The settings window."""
from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QColor, QDesktopServices
from PySide6.QtWidgets import (
    QCheckBox, QColorDialog, QComboBox, QDoubleSpinBox, QGridLayout, QGroupBox, QHBoxLayout,
    QLabel, QMessageBox, QPushButton, QSpinBox, QTabWidget, QVBoxLayout, QWidget)

from .autostart import autostart as system_autostart
from .settings import LIMITS

KOFI_URL = "https://ko-fi.com/alexeylovchikov"


class ColorButton(QPushButton):
    """Shows a color of the settings and lets the user pick another one."""

    def __init__(self, settings, key, tooltip=""):
        super().__init__()
        self._settings = settings
        self._key = key
        self.setFixedSize(44, 26)
        self.setToolTip(tooltip)
        self.clicked.connect(self._pick)
        self.sync()

    def sync(self):
        self.setStyleSheet(f"background-color: {self._settings.get(self._key)};"
                           "border: 1px solid rgba(128, 128, 128, 160); border-radius: 5px;")

    def _pick(self):
        color = QColorDialog.getColor(QColor(self._settings.get(self._key)), self)
        if color.isValid():
            self._settings.set(self._key, color.name())


class Page(QWidget):
    """A tab: rows with a title, an explanation and a control."""

    def __init__(self, settings, description=""):
        super().__init__()
        self._settings = settings
        self._syncs = {}
        self._layout = QVBoxLayout(self)
        if description:
            self._layout.addWidget(self._note(description))
        self._grid = None
        self.group("")

    @staticmethod
    def _note(text):
        label = QLabel(text)
        label.setWordWrap(True)
        label.setEnabled(False)
        return label

    def group(self, title, description=""):
        """Starts a new block of rows."""
        box = QGroupBox(title)
        self._grid = QGridLayout(box)
        self._grid.setColumnStretch(0, 1)
        if description:
            self._grid.addWidget(self._note(description), 0, 0, 1, 2)
        self._layout.addWidget(box)

    def finish(self):
        self._layout.addStretch(1)

    def row(self, title, subtitle, control):
        """Adds a row; control is a widget or a layout. Returns the title label."""
        text = QVBoxLayout()
        text.setSpacing(0)
        label = QLabel(title)
        text.addWidget(label)
        if subtitle:
            text.addWidget(self._note(subtitle))
        line = self._grid.rowCount()
        self._grid.addLayout(text, line, 0)
        if isinstance(control, QWidget):
            self._grid.addWidget(control, line, 1, Qt.AlignmentFlag.AlignRight)
        else:
            self._grid.addLayout(control, line, 1, Qt.AlignmentFlag.AlignRight)
        return label

    def _track(self, key, sync):
        self._syncs.setdefault(key, []).append(sync)
        sync()

    def sync(self, key):
        """A setting changed: show the new value."""
        for update in self._syncs.get(key, ()):
            update()

    def switch(self, key, title, subtitle=""):
        box = QCheckBox()
        box.toggled.connect(lambda value: self._settings.set(key, value))
        self._track(key, lambda: box.setChecked(self._settings.get(key)))
        self.row(title, subtitle, box)
        return box

    def number(self, key, title, subtitle="", step=1):
        low, high = LIMITS[key]
        if isinstance(low, float):
            box = QDoubleSpinBox()
            box.setDecimals(1)
        else:
            box = QSpinBox()
        box.setRange(low, high)
        box.setSingleStep(step)
        box.setMinimumWidth(90)
        box.valueChanged.connect(lambda value: self._settings.set(key, value))
        self._track(key, lambda: box.setValue(self._settings.get(key)))
        self.row(title, subtitle, box)
        return box

    def choice(self, key, title, items, subtitle=""):
        box = QComboBox()
        for value, text in items:
            box.addItem(text, value)
        box.activated.connect(lambda index: self._settings.set(key, box.itemData(index)))
        self._track(key, lambda: box.setCurrentIndex(box.findData(self._settings.get(key))))
        self.row(title, subtitle, box)
        return box

    def color(self, key, title, subtitle=""):
        button = ColorButton(self._settings, key)
        self._track(key, button.sync)
        self.row(title, subtitle, button)
        return button

    def colors(self, keys_and_tips, title, subtitle=""):
        """Several colors in one row."""
        line = QHBoxLayout()
        for key, tip in keys_and_tips:
            button = ColorButton(self._settings, key, tip)
            self._track(key, button.sync)
            line.addWidget(button)
        self.row(title, subtitle, line)


class PrefsWindow(QWidget):
    """autostart: the autostart of the system; by default the real one."""

    def __init__(self, settings, autostart=None):
        super().__init__()
        self._settings = settings
        self._autostart = system_autostart() if autostart is None else autostart
        self.setWindowTitle(self.tr("Marsik settings"))
        self.setMinimumWidth(520)

        self._pages = [self._indicator_page(), self._trail_page(), self._cat_page()]
        tabs = QTabWidget()
        for page, title in zip(self._pages, (self.tr("Mouse indicator"), self.tr("Pointer trail"),
                                             self.tr("Cat"))):
            page.finish()
            tabs.addTab(page, title)

        reset = QPushButton(self.tr("Reset to defaults"))
        reset.clicked.connect(self._confirm_reset)
        # The text is taken out of the f-string, or lupdate does not find it
        support_text = self.tr("Support the project on Ko-fi")
        support = QLabel(f'<a href="{KOFI_URL}">{support_text}</a>')
        support.linkActivated.connect(lambda url: QDesktopServices.openUrl(QUrl(url)))

        footer = QHBoxLayout()
        footer.addWidget(support)
        footer.addStretch(1)
        footer.addWidget(reset)

        layout = QVBoxLayout(self)
        layout.addWidget(tabs)
        # Kept by the system, so it is not on a tab and Reset to defaults leaves it alone
        self.start_at_login = QCheckBox(self.tr("Start at login"))
        if self._autostart:
            self._sync_start_at_login()
            self.start_at_login.toggled.connect(self._set_start_at_login)
            layout.addWidget(self.start_at_login)
        layout.addLayout(footer)

        settings.changed.connect(self._on_changed)
        self._sync_trail_shape()

    def _sync_start_at_login(self):
        self.start_at_login.blockSignals(True)
        self.start_at_login.setChecked(self._autostart.is_enabled())
        self.start_at_login.blockSignals(False)

    def _set_start_at_login(self, enabled):
        try:
            self._autostart.set_enabled(enabled)
        except OSError as error:
            QMessageBox.warning(self, self.tr("Start at login"), str(error))
        self._sync_start_at_login()

    def showEvent(self, event):
        # The entry may have been changed outside Marsik
        if self._autostart:
            self._sync_start_at_login()
        super().showEvent(event)

    def _on_changed(self, key):
        for page in self._pages:
            page.sync(key)
        if key == "trail/effect":
            self._sync_trail_shape()

    def _sync_trail_shape(self):
        # The line has no shape
        self._trail_shape.setEnabled(self._settings.get("trail/effect") != "line")

    def _confirm_reset(self):
        answer = QMessageBox.question(
            self, self.tr("Reset all settings?"),
            self.tr("All settings will be returned to their default values."),
            QMessageBox.StandardButton.Reset | QMessageBox.StandardButton.Cancel,
            QMessageBox.StandardButton.Cancel)
        if answer == QMessageBox.StandardButton.Reset:
            self._settings.reset()

    def _indicator_page(self):
        page = Page(self._settings, self.tr("A shape around the cursor that highlights clicks"))
        page.switch("indicator/active", self.tr("Enable"),
                    self.tr("The same switch is in the tray menu"))
        page.switch("indicator/show_shape", self.tr("Show the shape around the cursor"),
                    self.tr("When it is off, only clicks are highlighted"))
        page.number("indicator/shape", self.tr("Shape"), self.tr("One of the 19 shapes"))
        page.number("indicator/size", self.tr("Size"), self.tr("Shape size in pixels"), step=10)
        page.number("indicator/opacity", self.tr("Opacity"),
                    self.tr("From 1 (almost invisible) to 255 (opaque)"), step=10)
        page.color("indicator/color", self.tr("Color"),
                   self.tr("Shape color when no button is pressed"))

        page.group(self.tr("Clicks"), self.tr("The shape changes color and flashes on click"))
        page.switch("indicator/left_enabled", self.tr("Highlight left clicks"))
        page.switch("indicator/middle_enabled", self.tr("Highlight middle clicks"))
        page.switch("indicator/right_enabled", self.tr("Highlight right clicks"))
        page.colors((("indicator/left_color", self.tr("Left click")),
                     ("indicator/middle_color", self.tr("Middle click")),
                     ("indicator/right_color", self.tr("Right click"))),
                    self.tr("Click colors"), self.tr("Left, middle, right"))
        return page

    def _trail_page(self):
        page = Page(self._settings, self.tr("Animation that follows the mouse"))
        page.switch("trail/enabled", self.tr("Enable"),
                    self.tr("The same switch is in the tray menu"))
        page.choice("trail/trigger", self.tr("Show"),
                    (("ctrl", self.tr("While Ctrl is held")), ("always", self.tr("Always"))),
                    self.tr("When the trail is drawn as the mouse moves"))
        page.choice("trail/effect", self.tr("Animation"),
                    (("ripples", self.tr("Water ripples")), ("line", self.tr("Pointer line")),
                     ("comet", self.tr("Comet tail")), ("sparkles", self.tr("Sparkles"))))
        self._trail_shape = page.number(
            "trail/shape", self.tr("Shape"),
            self.tr("0 is a plain ring or dot, 1–19 are the mouse indicator shapes"))
        page.number("trail/size", self.tr("Size"),
                    self.tr("Size of each piece of the trail in pixels"), step=10)
        page.number("trail/line_width", self.tr("Line thickness"),
                    self.tr("Width of the ring outline and of the pointer line"))
        page.number("trail/duration", self.tr("Duration (ms)"),
                    self.tr("How long the trail takes to fade away"), step=100)
        page.color("trail/color", self.tr("Color"))
        return page

    def _cat_page(self):
        page = Page(self._settings, self.tr(
            "A cat that runs after the cursor, grooms itself and falls asleep next to it"))
        page.switch("cat/enabled", self.tr("Enable"),
                    self.tr("The same switch is in the tray menu"))
        page.number("cat/size", self.tr("Size"), self.tr("Size of the cat in pixels"), step=10)
        page.number("cat/stop_distance", self.tr("Distance to the cursor"),
                    self.tr("How far from the cursor the cat stops, in pixels"), step=5)

        page.group(self.tr("How to play"))
        for title, subtitle in (
                (self.tr("Click the cat"),
                 self.tr("It swipes a paw, tumbles, rolls over or jumps")),
                (self.tr("Hold the left button on the cat"),
                 self.tr("Pick it up by the scruff, carry it and throw it")),
                (self.tr("Shake the cursor next to the cat"),
                 self.tr("It runs away, sulks and avoids the cursor for a minute"))):
            page.row(title, subtitle, QLabel(""))
        return page
