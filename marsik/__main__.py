"""Marsik: a mouse indicator, a pointer trail and a desktop cat in the tray."""
import os
import sys

from pathlib import Path

from PySide6.QtCore import QDir, QLibraryInfo, QLocale, QLockFile, QTranslator
from PySide6.QtWidgets import QApplication

WAYLAND_NOTE = """marsik: this is a Wayland session.
Wayland does not let applications see the pointer and the mouse buttons over
other windows, or place windows freely. The application runs through XWayland
instead, where it only sees the pointer over X11 windows. On GNOME use the
Eye and Mouse Extended shell extension, which does the same from inside the
shell: https://extensions.gnome.org/extension/3139/eye-extended/"""


def install_translations(application, locale=None):
    """Shows the interface in the language of the system, when there is one.

    Returns the translators; they have to be kept alive.
    """
    locale = locale or QLocale.system()
    translators = []
    for name, folder in (
            # Qt's own texts, such as the buttons of dialogs
            ("qtbase", QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)),
            ("marsik", str(Path(__file__).with_name("translations")))):
        translator = QTranslator(application)
        if translator.load(locale, name, "_", folder):
            application.installTranslator(translator)
            translators.append(translator)
    return translators


def main():
    # Qt would pick Wayland, where none of this can work; XWayland is the
    # closest there is
    if (sys.platform.startswith("linux") and "QT_QPA_PLATFORM" not in os.environ
            and os.environ.get("XDG_SESSION_TYPE") == "wayland" and os.environ.get("DISPLAY")):
        os.environ["QT_QPA_PLATFORM"] = "xcb"
        print(WAYLAND_NOTE, file=sys.stderr)

    application = QApplication(sys.argv)
    application.setOrganizationName("Marsik")
    application.setApplicationName("Marsik")
    application.setQuitOnLastWindowClosed(False)
    install_translations(application)

    lock = QLockFile(QDir.temp().filePath("marsik.lock"))
    if not lock.tryLock(100):
        print("marsik: already running", file=sys.stderr)
        return 1

    from .app import Marsik

    marsik = Marsik()
    application.setWindowIcon(marsik.icon)
    application.aboutToQuit.connect(marsik.shutdown)
    # Without a tray icon the settings window is the only way to reach the
    # application, and closing it is the only way to quit
    if not marsik.has_tray:
        application.setQuitOnLastWindowClosed(True)
        marsik.show_prefs()
    return application.exec()


if __name__ == "__main__":
    sys.exit(main())
