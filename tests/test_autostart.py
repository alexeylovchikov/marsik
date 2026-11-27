"""Start at login: the entries are written to throwaway places, never the real ones."""
import plistlib
import sys
import tempfile
import unittest
from pathlib import Path

from marsik.autostart import SOURCE_ROOT, autostart as system_autostart, launch_command

COMMAND = ["/opt/My Apps/Marsik $HOME/50%", "--flag"]


def _desktop_exec(path):
    """The Exec arguments of a desktop entry, decoded as the specification says."""
    for line in path.read_text(encoding="utf-8").splitlines():
        if line.startswith("Exec="):
            # First the escapes of the value, then the quoting of the arguments
            value = line[len("Exec="):].replace("\\\\", "\\").replace("%%", "%")
            arguments, current, quoted, escaped, started = [], "", False, False, False
            for char in value:
                if escaped:
                    current += char
                    escaped = False
                elif quoted and char == "\\":
                    escaped = True
                elif char == '"':
                    quoted = not quoted
                    started = True
                elif char == " " and not quoted:
                    if started or current:
                        arguments.append(current)
                    current, started = "", False
                else:
                    current += char
            if started or current:
                arguments.append(current)
            return arguments
    raise AssertionError("no Exec line")


class CommandTest(unittest.TestCase):
    def test_frozen_application_starts_itself(self):
        self.assertEqual(launch_command(True, "/opt/Marsik/Marsik", "linux"), ["/opt/Marsik/Marsik"])
        self.assertEqual(launch_command(True, r"C:\Marsik\Marsik.exe", "win32"),
                         [r"C:\Marsik\Marsik.exe"])
        self.assertEqual(
            launch_command(True, "/Applications/Marsik.app/Contents/MacOS/Marsik", "darwin"),
            ["/usr/bin/open", "-a", "/Applications/Marsik.app"])

    def test_source_runs_the_package(self):
        self.assertEqual(launch_command(False, "/venv/bin/python", "linux"),
                         ["/venv/bin/python", "-m", "marsik"])
        command = launch_command(False, r"C:\Python\python.exe", "win32")
        self.assertEqual(command[1], "-c")
        self.assertIn(repr(str(SOURCE_ROOT)), command[2])


class LinuxTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.entry = system_autostart("linux", COMMAND, config_home=self.folder.name)

    def tearDown(self):
        self.folder.cleanup()

    def test_switch_writes_and_removes_the_desktop_entry(self):
        self.assertFalse(self.entry.is_enabled())
        self.entry.set_enabled(True)
        self.assertTrue(self.entry.is_enabled())
        path = Path(self.folder.name) / "autostart" / "marsik.desktop"
        self.assertEqual(_desktop_exec(path), COMMAND)
        # Backslashes are escaped in a desktop entry; they only show up when this runs on Windows
        escaped_root = str(SOURCE_ROOT).replace("\\", "\\\\")
        self.assertIn(f"Path={escaped_root}\n", path.read_text(encoding="utf-8"))

        self.entry.set_enabled(False)
        self.assertFalse(path.exists())
        self.assertFalse(self.entry.is_enabled())
        # Switching off twice is fine
        self.entry.set_enabled(False)

    def test_entry_switched_off_by_the_desktop_counts_as_off(self):
        self.entry.set_enabled(True)
        path = Path(self.folder.name) / "autostart" / "marsik.desktop"
        path.write_text(path.read_text(encoding="utf-8").replace(
            "X-GNOME-Autostart-enabled=true", "X-GNOME-Autostart-enabled=false"), encoding="utf-8")
        self.assertFalse(self.entry.is_enabled())
        path.write_text("[Desktop Entry]\nHidden=true\n", encoding="utf-8")
        self.assertFalse(self.entry.is_enabled())


class MacTest(unittest.TestCase):
    def test_switch_writes_and_removes_the_launch_agent(self):
        with tempfile.TemporaryDirectory() as home:
            entry = system_autostart("darwin", COMMAND, home=home)
            self.assertFalse(entry.is_enabled())
            entry.set_enabled(True)
            self.assertTrue(entry.is_enabled())
            path = Path(home) / "Library" / "LaunchAgents" / "kz.als.marsik.plist"
            with path.open("rb") as file:
                agent = plistlib.load(file)
            self.assertEqual(agent["ProgramArguments"], COMMAND)
            self.assertTrue(agent["RunAtLoad"])
            entry.set_enabled(False)
            self.assertFalse(path.exists())
            self.assertFalse(entry.is_enabled())


@unittest.skipUnless(sys.platform == "win32", "the registry is only on Windows")
class WindowsTest(unittest.TestCase):
    KEY = r"Software\Marsik tests\Run"

    def tearDown(self):
        import winreg
        for key in (self.KEY, r"Software\Marsik tests"):
            try:
                winreg.DeleteKey(winreg.HKEY_CURRENT_USER, key)
            except OSError:
                pass

    def test_switch_writes_and_removes_the_run_value(self):
        import winreg
        entry = system_autostart("win32", COMMAND, key=self.KEY)
        self.assertFalse(entry.is_enabled())
        entry.set_enabled(True)
        self.assertTrue(entry.is_enabled())
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self.KEY) as key:
            value, _ = winreg.QueryValueEx(key, "Marsik")
        self.assertEqual(value, '"/opt/My Apps/Marsik $HOME/50%" --flag')
        entry.set_enabled(False)
        self.assertFalse(entry.is_enabled())


class FakeAutostart:
    def __init__(self, enabled=False, error=None):
        self.enabled = enabled
        self.error = error

    def is_enabled(self):
        return self.enabled

    def set_enabled(self, enabled):
        if self.error:
            raise self.error
        self.enabled = enabled


class SettingsWindowTest(unittest.TestCase):
    def setUp(self):
        import os

        from tests.helpers import temporary_settings
        self.settings, path = temporary_settings()
        self.addCleanup(os.unlink, path)

    def test_checkbox_switches_the_autostart(self):
        from marsik.prefs import PrefsWindow
        fake = FakeAutostart(enabled=True)
        window = PrefsWindow(self.settings, fake)
        self.assertTrue(window.start_at_login.isChecked())
        window.start_at_login.setChecked(False)
        self.assertFalse(fake.enabled)
        # Reset to defaults leaves it alone
        self.settings.reset()
        self.assertFalse(fake.enabled)
        self.assertFalse(window.start_at_login.isChecked())
        window.close()

    def test_checkbox_shows_the_real_state_after_an_error(self):
        from unittest import mock

        from marsik.prefs import PrefsWindow
        fake = FakeAutostart(error=PermissionError("denied"))
        window = PrefsWindow(self.settings, fake)
        with mock.patch("marsik.prefs.QMessageBox.warning") as warning:
            window.start_at_login.setChecked(True)
        warning.assert_called_once()
        self.assertFalse(window.start_at_login.isChecked())
        window.close()

    def test_no_checkbox_where_the_system_is_unknown(self):
        from marsik.prefs import PrefsWindow
        window = PrefsWindow(self.settings, False)
        self.assertIsNone(window.start_at_login.parent())
        window.close()
        self.assertIsNone(system_autostart("sunos5", COMMAND))


if __name__ == "__main__":
    unittest.main()
