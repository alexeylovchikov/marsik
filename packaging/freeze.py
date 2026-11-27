"""Builds the standalone application and its installers with cx_Freeze.

Run from the root of the repository, on the system the build is for:

    python packaging/freeze.py build_exe        the application in build/
    python packaging/freeze.py bdist_msi        Windows: the installer in dist/
    python packaging/freeze.py bdist_dmg        macOS: the disk image in build/
"""
import os
import sys
from pathlib import Path

from cx_Freeze import Executable, setup

ROOT = Path(__file__).resolve().parent.parent
os.chdir(ROOT)
sys.path.insert(0, str(ROOT))

from marsik import __version__  # noqa: E402

PACKAGE = ROOT / "marsik"
ICON = PACKAGE / "assets" / "icon.ico"
# Identifies Marsik for upgrades: a new version replaces the installed one.
# It must never change.
UPGRADE_CODE = "{6C0D6C5E-5F0B-4E0C-9C1B-7B1E4A3E2D11}"

build_exe = {
    "packages": ["marsik"],
    # The code looks for its sprites, shapes and translations next to itself,
    # so the packages are kept as folders rather than packed into a zip
    "zip_include_packages": [],
    "zip_exclude_packages": ["*"],
    "include_files": [
        (str(PACKAGE / "assets"), "lib/marsik/assets"),
        (str(PACKAGE / "translations"), "lib/marsik/translations"),
        (str(ROOT / "LICENSE"), "LICENSE"),
    ],
    "excludes": ["tkinter", "unittest", "pydoc", "test", "tests"],
    "include_msvcr": True,
}

bdist_msi = {
    "upgrade_code": UPGRADE_CODE,
    # Installs for the current user, without administrator rights
    "all_users": False,
    "initial_target_dir": r"[LocalAppDataFolder]\Programs\Marsik",
    "install_icon": str(ICON),
    "launch_on_finish": True,
    "summary_data": {
        "author": "Alexey Lovchikov",
        "comments": "A mouse indicator, a pointer trail and a desktop cat in the tray",
    },
}

bdist_mac = {
    "bundle_name": "Marsik",
    "iconfile": str(PACKAGE / "assets" / "icon.icns"),
    "plist_items": [
        ("CFBundleIdentifier", "kz.als.marsik"),
        ("CFBundleShortVersionString", __version__),
        # Lives in the menu bar, without an icon in the Dock
        ("LSUIElement", True),
        ("NSHighResolutionCapable", True),
    ],
}

bdist_dmg = {
    "volume_label": "Marsik",
    "applications_shortcut": True,
}

executable = Executable(
    script=str(ROOT / "packaging" / "launcher.py"),
    # No console window on Windows
    base="gui",
    target_name="Marsik",
    icon=str(ICON) if sys.platform == "win32" else str(PACKAGE / "assets" / "icon.png"),
    shortcut_name="Marsik",
    shortcut_dir="ProgramMenuFolder",
    copyright="GPL-3.0",
)

setup(
    name="Marsik",
    version=__version__,
    description="A mouse indicator, a pointer trail and a desktop cat in the tray",
    license="GPL-3.0-or-later",
    options={"build_exe": build_exe, "bdist_msi": bdist_msi, "bdist_mac": bdist_mac,
             "bdist_dmg": bdist_dmg},
    executables=[executable],
)
