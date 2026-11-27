"""Evens out the size of the cat across its sprites. A tool for developers.

The sprites were drawn at slightly different scales, so the cat can grow or
shrink when it switches from one to another. Pick a sprite, compare it with a
reference sprite and set its scale; Save writes the scales to
marsik/assets/cat/scales.json, which the application reads at start.

    python tools/sprite_sizer.py [scales.json]

The preview is drawn by the same code as the cat on the desktop.
"""
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from PySide6.QtCore import QPointF, QRectF, Qt, QTimer  # noqa: E402
from PySide6.QtGui import QColor, QImage, QKeySequence, QPainter, QPen, QShortcut  # noqa: E402
from PySide6.QtWidgets import (  # noqa: E402
    QApplication, QCheckBox, QComboBox, QDoubleSpinBox, QFormLayout, QHBoxLayout, QLabel,
    QListWidget, QMessageBox, QPushButton, QSlider, QSpinBox, QVBoxLayout, QWidget)

from marsik.cat_brain import SPRITES  # noqa: E402
from marsik.cat_window import (  # noqa: E402
    FLOOR, SCALE_LIMITS, SCALES_FILE, anchor_for, compose_frame, load_scales, load_strip)
from marsik.settings import DEFAULTS  # noqa: E402

REFERENCE = "sleep"
FPS = 6
STEP = 0.01


_heights = {}


def silhouette_height(frame):
    """Height in logical pixels of the opaque part of a frame, or 0."""
    if frame.cacheKey() in _heights:
        return _heights[frame.cacheKey()]
    image = frame.toImage().convertToFormat(QImage.Format.Format_ARGB32)
    rows = [y for y in range(image.height())
            if any(image.pixelColor(x, y).alpha() > 40 for x in range(0, image.width(), 2))]
    height = (rows[-1] - rows[0] + 1) / frame.devicePixelRatio() if rows else 0
    _heights[frame.cacheKey()] = height
    return height


class Preview(QWidget):
    """The reference sprite and the current one side by side, or one over the other."""

    def __init__(self, sizer):
        super().__init__()
        self._sizer = sizer
        self.setMinimumSize(560, 340)

    def paintEvent(self, event):
        sizer = self._sizer
        painter = QPainter(self)
        painter.fillRect(self.rect(), QColor("#3d4a57"))
        size = sizer.size_box.value()
        cell = size * SCALE_LIMITS[1] + 20
        overlay = sizer.overlay_box.isChecked()
        cells = 1 if overlay else 2
        left = (self.width() - cell * cells) / 2
        top = (self.height() - cell) / 2
        floor = top + (cell - size) / 2 + FLOOR * size

        painter.setPen(QPen(QColor(255, 255, 255, 90), 1, Qt.PenStyle.DashLine))
        painter.drawLine(QPointF(0, floor), QPointF(self.width(), floor))

        reference = sizer.frame_of(sizer.reference_box.currentText(), size)
        current = sizer.frame_of(sizer.current, size)
        place = []
        if overlay:
            place = [(reference, left, 0.45), (current, left, 1.0)]
        else:
            place = [(reference, left, 1.0), (current, left + cell, 1.0)]
        for frame, x, opacity in place:
            side = frame.width() / frame.devicePixelRatio()
            painter.setOpacity(opacity)
            painter.drawPixmap(QPointF(x + (cell - side) / 2, top + (cell - side) / 2), frame)
        painter.setOpacity(1.0)

        painter.setPen(QColor("#e8eef4"))
        labels = [(sizer.reference_box.currentText(), reference)] + (
            [] if overlay else [(sizer.current, current)])
        for index, (name, frame) in enumerate(labels):
            text = f"{name}: {sizer.scales[name]:.2f}, height {silhouette_height(frame):.0f} px"
            painter.drawText(QRectF(left + index * cell, top + cell - 18, cell, 18),
                             Qt.AlignmentFlag.AlignCenter, text)
        if overlay:
            painter.drawText(QRectF(left, top + cell, cell, 18), Qt.AlignmentFlag.AlignCenter,
                             f"{sizer.current}: {sizer.scales[sizer.current]:.2f}, "
                             f"height {silhouette_height(current):.0f} px")


class SpriteSizer(QWidget):
    def __init__(self, path=SCALES_FILE):
        super().__init__()
        self.path = Path(path)
        self.strips = {name: load_strip(name) for name in SPRITES}
        self.scales = load_scales(self.path)
        self.saved = dict(self.scales)
        self.current = next(iter(SPRITES))
        self.tick = 0
        self._cache = {}

        self.sprite_list = QListWidget()
        self.sprite_list.setFixedWidth(210)
        for name in SPRITES:
            self.sprite_list.addItem(name)
        self.sprite_list.currentRowChanged.connect(self._select)

        self.scale_box = QDoubleSpinBox()
        self.scale_box.setRange(*SCALE_LIMITS)
        self.scale_box.setSingleStep(STEP)
        self.scale_box.setDecimals(2)
        self.scale_slider = QSlider(Qt.Orientation.Horizontal)
        self.scale_slider.setRange(round(SCALE_LIMITS[0] * 100), round(SCALE_LIMITS[1] * 100))
        self.scale_box.valueChanged.connect(self._set_scale)
        self.scale_slider.valueChanged.connect(lambda value: self.scale_box.setValue(value / 100))

        self.reference_box = QComboBox()
        self.reference_box.addItems(list(SPRITES))
        self.reference_box.setCurrentText(REFERENCE)
        self.reference_box.currentTextChanged.connect(self._redraw)
        self.overlay_box = QCheckBox("One over the other")
        self.overlay_box.toggled.connect(self._redraw)
        self.size_box = QSpinBox()
        self.size_box.setRange(48, 384)
        self.size_box.setValue(DEFAULTS["cat/size"])
        self.size_box.valueChanged.connect(self._redraw)
        self.play_box = QCheckBox("Play")
        self.play_box.setChecked(True)
        self.frame_label = QLabel()
        # Shows every sprite in turn, so a jump in size is easy to see
        self.play_all_button = QPushButton("Play all in order")
        self.play_all_button.setCheckable(True)
        self.play_all_button.toggled.connect(self._play_all)
        self._all_ticks = 0
        # A click in the list takes over from the playback
        self.sprite_list.itemClicked.connect(lambda _: self.play_all_button.setChecked(False))

        reset = QPushButton("Scale 1.00")
        reset.clicked.connect(lambda: self.scale_box.setValue(1.0))
        revert = QPushButton("Revert")
        revert.clicked.connect(self.revert)
        self.save_button = QPushButton("Save")
        self.save_button.clicked.connect(self.save)

        self.preview = Preview(self)

        scale_row = QHBoxLayout()
        scale_row.addWidget(self.scale_box)
        scale_row.addWidget(self.scale_slider, 1)
        scale_row.addWidget(reset)
        play_row = QHBoxLayout()
        play_row.addWidget(self.play_box)
        play_row.addWidget(self.frame_label, 1)
        play_row.addWidget(self.play_all_button)
        form = QFormLayout()
        form.addRow("Scale ( [ and ] )", scale_row)
        form.addRow("Compare with", self.reference_box)
        form.addRow("", self.overlay_box)
        form.addRow("Cat size, px", self.size_box)
        form.addRow("Frames", play_row)
        buttons = QHBoxLayout()
        buttons.addWidget(QLabel(f"Saved to {self._shown_path()}"), 1)
        buttons.addWidget(revert)
        buttons.addWidget(self.save_button)

        right = QVBoxLayout()
        right.addWidget(self.preview, 1)
        right.addLayout(form)
        right.addLayout(buttons)
        layout = QHBoxLayout(self)
        layout.addWidget(self.sprite_list)
        layout.addLayout(right, 1)

        QShortcut(QKeySequence("["), self, lambda: self.scale_box.stepBy(-1))
        QShortcut(QKeySequence("]"), self, lambda: self.scale_box.stepBy(1))
        QShortcut(QKeySequence.StandardKey.Save, self, self.save)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._advance)
        self._timer.start(1000 // FPS)
        self.sprite_list.setCurrentRow(0)
        self._refresh_titles()

    def _shown_path(self):
        try:
            return self.path.resolve().relative_to(ROOT)
        except ValueError:
            return self.path

    def frame_of(self, name, size):
        """The frame of name shown now, as the cat on the desktop would draw it."""
        index = self.tick % SPRITES[name]
        key = (name, index, size, self.scales[name])
        if key not in self._cache:
            ratio = self.devicePixelRatioF()
            self._cache[key] = compose_frame(self.strips[name][index], size, self.scales[name],
                                             anchor_for(name), 0, ratio)
        return self._cache[key]

    def _select(self, row):
        if row < 0:
            return
        self.current = list(SPRITES)[row]
        self.scale_box.blockSignals(True)
        self.scale_box.setValue(self.scales[self.current])
        self.scale_box.blockSignals(False)
        self.scale_slider.blockSignals(True)
        self.scale_slider.setValue(round(self.scales[self.current] * 100))
        self.scale_slider.blockSignals(False)
        self._redraw()

    def _set_scale(self, value):
        value = round(value, 2)
        self.scales[self.current] = value
        self.scale_slider.blockSignals(True)
        self.scale_slider.setValue(round(value * 100))
        self.scale_slider.blockSignals(False)
        self._refresh_titles()
        self._redraw()

    def _play_all(self, playing):
        self.play_all_button.setText("Stop" if playing else "Play all in order")
        if playing:
            self._all_ticks = 0
            self.tick = 0
            self.sprite_list.setCurrentRow(0)

    def _advance(self):
        playing_all = self.play_all_button.isChecked()
        if not (playing_all or self.play_box.isChecked()):
            return
        self.tick += 1
        if playing_all:
            self._all_ticks += 1
            # Every sprite plays its frames at least once and for at least a second
            if self._all_ticks >= max(SPRITES[self.current], FPS):
                row = self.sprite_list.currentRow() + 1
                if row >= len(SPRITES):
                    self.play_all_button.setChecked(False)
                else:
                    self._all_ticks = 0
                    self.tick = 0
                    self.sprite_list.setCurrentRow(row)
        self._redraw()

    def _redraw(self, *_):
        self.frame_label.setText(f"frame {self.tick % SPRITES[self.current] + 1} "
                                 f"of {SPRITES[self.current]}")
        self.preview.update()

    @property
    def dirty(self):
        return self.scales != self.saved

    def _refresh_titles(self):
        for row, name in enumerate(SPRITES):
            item = self.sprite_list.item(row)
            changed = " *" if self.scales[name] != self.saved[name] else ""
            item.setText(f"{name}  {self.scales[name]:.2f}{changed}")
        self.setWindowTitle(("* " if self.dirty else "") + "Marsik sprite sizes")
        self.save_button.setEnabled(self.dirty)

    def save(self):
        data = {name: round(self.scales[name], 2) for name in SPRITES}
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text(json.dumps(data, indent=2) + "\n", encoding="utf-8")
        self.saved = dict(self.scales)
        self._refresh_titles()

    def revert(self):
        self.scales = load_scales(self.path)
        self.saved = dict(self.scales)
        self._select(self.sprite_list.currentRow())
        self._refresh_titles()

    def closeEvent(self, event):
        if self.dirty:
            answer = QMessageBox.question(
                self, "Unsaved scales", "Save the scales before closing?",
                QMessageBox.StandardButton.Save | QMessageBox.StandardButton.Discard
                | QMessageBox.StandardButton.Cancel)
            if answer == QMessageBox.StandardButton.Cancel:
                event.ignore()
                return
            if answer == QMessageBox.StandardButton.Save:
                self.save()
        event.accept()


def main():
    application = QApplication(sys.argv)
    sizer = SpriteSizer(sys.argv[1] if len(sys.argv) > 1 else SCALES_FILE)
    sizer.resize(900, 620)
    sizer.show()
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
