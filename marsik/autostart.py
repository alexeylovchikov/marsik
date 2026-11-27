"""Starting Marsik when the user logs in.

The system keeps the switch, not the settings of Marsik: an entry in the
autostart folder on Linux, a value under the Run key of the registry on
Windows and a launch agent on macOS. So the state is always what the system
will actually do.
"""
import os
import plistlib
import subprocess
import sys
from pathlib import Path, PurePosixPath

NAME = "Marsik"
LABEL = "kz.als.marsik"
WINDOWS_RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
# The folder that holds the marsik package, for running from source
SOURCE_ROOT = Path(__file__).resolve().parent.parent


def launch_command(frozen=None, executable=None, platform=sys.platform):
    """The command that starts this copy of Marsik, as a list of arguments."""
    frozen = getattr(sys, "frozen", False) if frozen is None else frozen
    executable = executable or sys.executable
    if frozen:
        app = next((parent for parent in PurePosixPath(executable).parents
                    if parent.suffix == ".app"), None)
        if platform == "darwin" and app:
            # Through Launch Services, as if opened from the Finder
            return ["/usr/bin/open", "-a", str(app)]
        return [executable]
    if platform == "win32":
        # pythonw does not open a console window
        windowless = Path(executable).with_name("pythonw.exe")
        if windowless.exists():
            executable = str(windowless)
    # The package is found through the working directory where the system
    # can set one, and through this tiny start-up code on Windows
    if platform == "win32":
        code = (f"import runpy, sys; sys.path.insert(0, {str(SOURCE_ROOT)!r}); "
                "runpy.run_module('marsik', run_name='__main__', alter_sys=True)")
        return [executable, "-c", code]
    return [executable, "-m", "marsik"]


def _desktop_quote(argument):
    """An argument of the Exec key of a desktop entry."""
    if argument and not any(char in argument for char in ' \t\n"\'\\><~|&;$*?#()`%='):
        return argument
    for char in '\\"`$':
        argument = argument.replace(char, "\\" + char)
    # The value of a desktop entry key has escapes of its own, and % is a field code
    return ('"' + argument + '"').replace("\\", "\\\\").replace("%", "%%")


class _LinuxAutostart:
    """A desktop entry in the XDG autostart folder."""

    def __init__(self, command, config_home=None):
        config_home = config_home or os.environ.get("XDG_CONFIG_HOME") or Path.home() / ".config"
        self.path = Path(config_home) / "autostart" / "marsik.desktop"
        self._command = command

    def is_enabled(self):
        if not self.path.is_file():
            return False
        # A desktop entry can be switched off without being removed
        for line in self.path.read_text(encoding="utf-8", errors="replace").splitlines():
            key, _, value = line.partition("=")
            if key.strip() in ("Hidden", "X-GNOME-Autostart-enabled"):
                if value.strip().lower() == ("true" if key.strip() == "Hidden" else "false"):
                    return False
        return True

    def set_enabled(self, enabled):
        if not enabled:
            self.path.unlink(missing_ok=True)
            return
        working_dir = str(SOURCE_ROOT).replace("\\", "\\\\")
        lines = [
            "[Desktop Entry]",
            "Type=Application",
            f"Name={NAME}",
            "Comment=A mouse indicator, a pointer trail and a desktop cat",
            f"Exec={' '.join(_desktop_quote(argument) for argument in self._command)}",
            f"Path={working_dir}",
            f"Icon={Path(__file__).with_name('assets') / 'icon.png'}",
            "Terminal=false",
            "X-GNOME-Autostart-enabled=true",
        ]
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.path.write_text("\n".join(lines) + "\n", encoding="utf-8")


class _MacAutostart:
    """A launch agent of the user that runs once at login."""

    def __init__(self, command, home=None):
        self.path = Path(home or Path.home()) / "Library" / "LaunchAgents" / f"{LABEL}.plist"
        self._command = command

    def is_enabled(self):
        if not self.path.is_file():
            return False
        try:
            with self.path.open("rb") as file:
                agent = plistlib.load(file)
        except (OSError, plistlib.InvalidFileException, ValueError):
            return False
        return not agent.get("Disabled", False)

    def set_enabled(self, enabled):
        if not enabled:
            self.path.unlink(missing_ok=True)
            return
        agent = {
            "Label": LABEL,
            "ProgramArguments": self._command,
            "WorkingDirectory": str(SOURCE_ROOT),
            "RunAtLoad": True,
            "ProcessType": "Interactive",
        }
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("wb") as file:
            plistlib.dump(agent, file)


class _WindowsAutostart:
    """A value under the Run key of the current user."""

    def __init__(self, command, key=WINDOWS_RUN_KEY):
        import winreg
        self._winreg = winreg
        self._key = key
        self._command = command

    def is_enabled(self):
        winreg = self._winreg
        try:
            with winreg.OpenKey(winreg.HKEY_CURRENT_USER, self._key) as key:
                value, _ = winreg.QueryValueEx(key, NAME)
        except OSError:
            return False
        return bool(value)

    def set_enabled(self, enabled):
        winreg = self._winreg
        with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER, self._key, 0,
                                winreg.KEY_SET_VALUE) as key:
            if enabled:
                winreg.SetValueEx(key, NAME, 0, winreg.REG_SZ,
                                  subprocess.list2cmdline(self._command))
            else:
                try:
                    winreg.DeleteValue(key, NAME)
                except FileNotFoundError:
                    pass


def autostart(platform=sys.platform, command=None, **places):
    """The autostart of this system, or None where Marsik does not know it.

    places moves the entry elsewhere, for the tests: config_home on Linux,
    home on macOS, key on Windows.
    """
    command = command or launch_command(platform=platform)
    if platform == "win32":
        return _WindowsAutostart(command, **places)
    if platform == "darwin":
        return _MacAutostart(command, **places)
    if platform.startswith("linux") or "bsd" in platform:
        return _LinuxAutostart(command, **places)
    return None
