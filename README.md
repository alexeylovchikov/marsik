# Marsik

A small tray application that keeps the cursor easy to find: a mouse indicator that
highlights clicks, a pointer trail for pointing at things on the screen, and a ginger cat
that runs after the cursor. Made for screen recordings, presentations and screen sharing.

It is the cross-platform sibling of the GNOME Shell extension
[Eye and Mouse Extended](https://github.com/alexeylovchikov/eye-extended-shell-extension),
without the eye in the panel. Written in Python with Qt 6 (PySide6).

## Features

- **Mouse indicator.** One of 19 shapes follows the cursor and changes color on left, middle
  and right clicks; every click also shows a short flash.
- **Pointer trail.** While <kbd>Ctrl</kbd> is held, or all the time: a smooth fading line,
  water ripples, a comet tail or sparkles.
- **Cat.** Runs after the cursor, sits down next to it, grooms itself and falls asleep.
  Click it for a reaction, hold the left button to pick it up and throw it, shake the cursor
  next to it to scare it away.
- **Tray menu** with a switch for each of the three, the settings window and Quit.

## Where it works

| System | Status |
|---|---|
| Linux, X11 | Works. Checked through XWayland with injected input: clicks pass through the overlay, all three buttons and <kbd>Ctrl</kbd> are seen, the cat can be clicked, carried and thrown. A native X11 session has not been tried yet. |
| Windows | Should work; the code for reading mouse buttons is written but **not tested**. |
| macOS | Should work after you allow input monitoring; **not tested**. |
| Linux, Wayland | Does not work. See below. |

Wayland does not let an application see the pointer and the mouse buttons over other
windows, or place a window wherever it wants. In a Wayland session Marsik starts through
XWayland and then only sees the pointer over X11 windows, and <kbd>Ctrl</kbd> only while
an X11 window has the keyboard focus. On GNOME use the shell extension instead: it does
the same from inside the shell.

## Run

1. Create an environment and install the only dependency:

   ```bash
   python3 -m venv .venv
   ```

   ```bash
   .venv/bin/pip install -r requirements.txt
   ```

2. Start the application:

   ```bash
   .venv/bin/python -m marsik
   ```

On Windows the paths are `.venv\Scripts\pip` and `.venv\Scripts\python`.

A cat icon appears in the tray; click it for the settings, right-click for the menu.
A right click on the cat opens the same menu.
If the desktop has no tray, the settings window opens instead and closing it quits.
The mouse indicator is off until you turn it on in the menu; the trail is drawn while
<kbd>Ctrl</kbd> is held.

## Settings

Changes apply immediately and are stored by Qt: in the registry on Windows, in
`~/Library/Preferences` on macOS and in `~/.config/Marsik/Marsik.conf` on Linux.
**Reset to defaults** in the settings window returns everything to the initial values.

| Tab | Settings |
|---|---|
| Mouse indicator | enable, show the shape, shape 1–19, size, opacity, color, highlight of each button, click colors |
| Pointer trail | enable, while Ctrl is held or always, animation, shape, size, line thickness, duration, color |
| Cat | enable, size, distance to the cursor |

## Packages

Ready-made packages are built on GitHub for every system Marsik works on. Nothing else is
needed on the computer: Python and Qt are inside.

| System | Package | How to use it |
|---|---|---|
| Windows | `Marsik-<version>-win64.msi` | Installs for the current user, without administrator rights, adds Marsik to the Start menu and can start it when the installation finishes. A newer installer replaces the installed version. |
| macOS, Apple Silicon | `Marsik-<version>-macos-arm64.dmg` | Open the image and drag Marsik to Applications. Marsik lives in the menu bar and has no icon in the Dock. Allow input monitoring when macOS asks, or clicks and <kbd>Ctrl</kbd> are not seen. |
| Linux with X11 | `Marsik-<version>-linux-x86_64.tar.gz` | Unpack it anywhere and run `Marsik/Marsik`. The system needs the usual X11 libraries of Qt, such as `libxcb-cursor0`. |

There is no package for Wayland, because Marsik cannot work there, and none for Intel Macs.

The packages are not signed. Windows SmartScreen warns about an unknown publisher, and
macOS refuses to open the application until you allow it in **System Settings → Privacy &
Security**. Signing needs paid certificates from Microsoft and Apple.

### Building them

Push a tag that matches the version in `marsik/__init__.py`, for example `v1.0.0`, or start
the **Build** workflow by hand in the Actions tab. The packages are attached to the workflow
run, and for a tag also to the release. The same workflow runs the tests on all three systems.

A package can only be built on its own system. To build one by hand:

```bash
python -m pip install -r requirements-build.txt
```

```bash
python packaging/freeze.py bdist_msi
```

Use `bdist_dmg` on macOS and `build_exe` on Linux instead of `bdist_msi`.

To release a new version, change `__version__` in `marsik/__init__.py`; the version of the
packages is taken from there. After replacing `marsik/assets/icon.png`, run
`python packaging/make_icon.py` to rebuild the Windows and macOS icons.

## Translations

The interface is shown in the language of the system: English, German, French, Dutch or
Russian. The texts are in `marsik/translations/marsik_<language>.ts`, the compiled `.qm`
files next to them are what the application loads. After changing the texts in the code or
in a `.ts` file, update and compile them:

```bash
.venv/bin/pyside6-lupdate marsik/app.py marsik/prefs.py -ts marsik/translations/marsik_ru.ts -no-obsolete
```

```bash
.venv/bin/pyside6-lrelease marsik/translations/marsik_ru.ts -qm marsik/translations/marsik_ru.qm
```

## Tests

```bash
QT_QPA_PLATFORM=offscreen .venv/bin/python -m unittest discover -s tests -t .
```

The cat's behaviour is checked against a recording of the original desktop cat: 6644 steps
of pointer movement, clicks and holds.

## Layout

| File | What it does |
|---|---|
| `marsik/cat_brain.py` | the cat's behaviour, with no Qt in it |
| `marsik/cat_window.py` | the window of the cat, shaped like the sprite |
| `marsik/effects.py` | mouse indicator, click flashes and the trail |
| `marsik/overlay.py` | transparent click-through windows that show them |
| `marsik/inputs.py` | mouse buttons and Ctrl from the system, per platform |
| `marsik/settings.py` | settings, their defaults and limits |
| `marsik/prefs.py` | the settings window |
| `marsik/app.py` | tray icon and the timer that drives everything |
| `packaging/freeze.py` | builds the standalone application and the packages |

## License

[GPL-3.0](LICENSE). The code and the shapes come from the Eye and Mouse Extended
extension, which is GPL-3.0.
