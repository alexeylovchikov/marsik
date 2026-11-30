<div align="center">

<img src="marsik/assets/icon.png" width="128" height="128" alt="The Marsik icon: the head of a ginger cat">

# Marsik

**A tray application that keeps the cursor easy to find**: a mouse indicator that
highlights clicks, a pointer trail for pointing at things on the screen, and a ginger cat
that runs after the cursor.<br>
Made for screen recordings, presentations, screen sharing and large monitors.

[![Build](https://github.com/alexeylovchikov/marsik/actions/workflows/build.yml/badge.svg)](https://github.com/alexeylovchikov/marsik/actions/workflows/build.yml)
[![License: GPL-3.0](https://img.shields.io/badge/license-GPL--3.0-blue)](LICENSE)
![Platforms: Windows, macOS, Linux X11](https://img.shields.io/badge/platforms-Windows%20%C2%B7%20macOS%20%C2%B7%20Linux%20X11-informational)
![Written in Python with Qt 6](https://img.shields.io/badge/Python-Qt%206%20%28PySide6%29-3776ab?logo=python&logoColor=white)
[![Translations: 4](https://img.shields.io/badge/translations-de%20%C2%B7%20fr%20%C2%B7%20nl%20%C2%B7%20ru-success)](#translations)
[![Support on Ko-fi](https://img.shields.io/badge/Ko--fi-support-ff5e5b?logo=kofi&logoColor=white)](https://ko-fi.com/alexeylovchikov)

[Features](#features) · [Where it works](#where-it-works) · [Packages](#packages) · [Run from source](#run-from-source) · [Settings](#settings) · [Support](#support)

</div>

![The cat running, grooming itself, sleeping, jumping, being carried and sulking](assets/cat.png)

Marsik is the cross-platform sibling of the GNOME Shell extension
[Eye and Mouse Extended](https://github.com/alexeylovchikov/eye-extended-shell-extension),
without the eye in the panel.

> **On GNOME, use the extension instead:**
> [Eye and Mouse Extended on extensions.gnome.org](https://extensions.gnome.org/extension/3139/eye-extended/).
> It has the same mouse indicator, pointer trail and cat, and works on Wayland, where
> Marsik cannot.

## Features

### Mouse indicator

One of 19 shapes follows the cursor and changes color on left, middle and right clicks,
so viewers can see what you click; every click also shows a short flash.
Size, opacity and the color of each button are adjustable.

### Pointer trail

Hold <kbd>Ctrl</kbd> and move the mouse to point at something on the screen.
The trail can also be shown all the time, without <kbd>Ctrl</kbd>.

| Animation | What it does |
|---|---|
| Pointer line | A smooth line follows the cursor and fades away, like a laser pointer |
| Water ripples | Rings spread out behind the cursor, like a finger moving through water |
| Comet tail | A tail of dots that shrink and disappear |
| Sparkles | Pieces scatter around the cursor and shrink |

![The mouse indicator with a click flash and the four trail animations, plain and with shapes](assets/effects.png)

### Cat

A ginger cat lives on the desktop.

- It runs after the cursor in twelve directions, sits down next to it, grooms itself and falls asleep.
- Click the cat and it swipes a paw, tumbles, rolls over or jumps.
- Hold the left button on the cat to pick it up by the scruff, carry it and throw it.
- Shake the cursor next to the cat, or throw it, and it runs away, sulks and avoids the cursor for a minute.
- Click the sulking cat while it sits with a sad face to pet it: it forgives you and comes back to the cursor.
- Let the cursor pause near the cat and it may stalk it, flicking its tail. A short pointer movement triggers a pounce at the last spot.
- Click the head of a sitting, content cat to pet it.
- Move the pointer near the sleeping cat and it flicks an ear and peeks. Waking it after a long nap makes it stretch and yawn.
- A sharp change of direction during a chase makes the cat brake and turn before running back.

Throw the cat again while it is sulking and it will curl up, doze and open one eye while the pointer is over it. Click the sleeping cat to wake it up. It stretches before chasing the pointer again.

The window of the cat has the shape of the cat, so clicks next to it reach whatever is underneath.

### Tray menu

A cat icon in the tray has a switch for each of the three, the settings window and Quit.
A right click on the cat opens the same menu.

## Where it works

| System | Status |
|---|---|
| Linux, X11 | Works. Checked through XWayland with injected input: clicks pass through the overlay, all three buttons and <kbd>Ctrl</kbd> are seen, the cat can be clicked, carried and thrown. A native X11 session has not been tried yet. |
| Windows | The package is built and the automated tests pass on Windows, but nobody has tried it on a real desktop yet. |
| macOS | The package is built and the automated tests pass on macOS, but nobody has tried it on a real desktop yet. It needs the permission for input monitoring. |
| Linux, Wayland | Does not work. See below. On GNOME, install [Eye and Mouse Extended](https://extensions.gnome.org/extension/3139/eye-extended/) instead. |

Wayland does not let an application see the pointer and the mouse buttons over other
windows, or place a window wherever it wants. In a Wayland session Marsik starts through
XWayland and then only sees the pointer over X11 windows, and <kbd>Ctrl</kbd> only while
an X11 window has the keyboard focus. On GNOME use the
[Eye and Mouse Extended](https://extensions.gnome.org/extension/3139/eye-extended/) extension instead: it does
the same from inside the shell.

## Run from source

On Linux and macOS, `./marsik.sh` does both steps below: on the first start it creates
`.venv` and installs PySide6, then it starts Marsik.

```bash
./marsik.sh
```

By hand:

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

**Start at login** under the tabs starts Marsik when you log in. The system keeps this
switch, and **Reset to defaults** does not touch it: it is an entry in
`~/.config/autostart` on Linux, a value under the `Run` key of the registry on Windows and a
launch agent in `~/Library/LaunchAgents` on macOS.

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
| Windows | `Marsik-<version>-win64.msi` | Installs Marsik for all users into Program Files, so it asks for administrator rights, and adds it to the Start menu and the desktop. A newer installer replaces the installed version. Silent install: `msiexec /i Marsik-<version>-win64.msi /qn`; without the desktop shortcut: `ADDLOCAL=Main`. |
| Windows, no install | `Marsik-<version>-win64.zip` | Unpack it anywhere and run `Marsik\Marsik.exe`. |
| macOS, Apple Silicon | `Marsik-<version>-macos-arm64.dmg` | Open the image and drag Marsik to Applications. Marsik lives in the menu bar and has no icon in the Dock. Allow input monitoring when macOS asks, or clicks and <kbd>Ctrl</kbd> are not seen. |
| Linux with X11 | `Marsik-<version>-linux-x86_64.tar.gz` | Unpack it anywhere and run `Marsik/Marsik`. The system needs the usual X11 libraries of Qt, such as `libxcb-cursor0`. |

There is no package for Wayland, because Marsik cannot work there, and none for Intel Macs.

The packages are not signed. Windows SmartScreen warns about an unknown publisher, and
macOS refuses to open the application until you allow it in **System Settings → Privacy &
Security**. Signing needs paid certificates from Microsoft and Apple.

### Building them

Push a tag that matches the version in `marsik/__init__.py`, for example `v0.1.0`, or start
the **Build** workflow by hand in the Actions tab. The packages are attached to the workflow
run, and for a tag also to the release. The same workflow runs the tests on all three
systems on every push and pull request.

A package can only be built on its own system. To build one by hand:

```bash
python -m pip install -r requirements-build.txt
```

```bash
python packaging/freeze.py build_exe --build-exe build/Marsik
```

On macOS, `bdist_dmg` makes the disk image. The Windows installer is described in
`packaging/windows/marsik.wxs` and made on Linux with `wixl` from msitools, the same way as
in CI: freeze Marsik with `build_exe` on Windows, copy `build/Marsik` over, and run

```bash
sh packaging/windows/build-msi.sh build/Marsik
```

It puts the `.msi` and the `.zip` into `dist/`. Without `wixl` installed, it runs in a
container (podman or docker).

To release a new version, change `__version__` in `marsik/__init__.py`; the version of the
packages is taken from there. The release needs a `## Version <X.Y.Z> — <DD.MM.YYYY>`
section in [CHANGELOG.md](CHANGELOG.md): it becomes the notes of the release. After replacing `marsik/assets/icon.png`, run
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

## Sprite sizes

The sprites of the cat were drawn at slightly different scales. Each one has a scale of its
own in `marsik/assets/cat/scales.json`, so that the cat keeps its size when it switches
from one sprite to another. A scaled sprite keeps its paws on the ground; the carried cat
stays under the cursor. The scales are set with a tool for developers, which is not part of
the application:

```bash
./sprite-sizer.sh
```

The script sets up `.venv` on the first start, like `./marsik.sh`; it is the same as
`.venv/bin/python tools/sprite_sizer.py`.

Pick a sprite on the left, compare it with another one, next to it or on top of it, and
change its scale with the slider or the <kbd>[</kbd> and <kbd>]</kbd> keys. **Save** writes
the file; the application reads it at start.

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
| `tools/sprite_sizer.py` | sets the scales of the sprites; for developers |
| `marsik/effects.py` | mouse indicator, click flashes and the trail |
| `marsik/overlay.py` | transparent click-through windows that show them |
| `marsik/inputs.py` | mouse buttons and Ctrl from the system, per platform |
| `marsik/settings.py` | settings, their defaults and limits |
| `marsik/prefs.py` | the settings window |
| `marsik/autostart.py` | start at login, per platform |
| `marsik/app.py` | tray icon and the timer that drives everything |
| `packaging/freeze.py` | builds the standalone application and the macOS disk image |
| `packaging/windows/` | the Windows installer, made with wixl |

## Support

If Marsik is useful to you, you can support its development on
[Ko-fi](https://ko-fi.com/alexeylovchikov). The same link is at the bottom of the settings window.

## License

[GPL-3.0](LICENSE). The code and the shapes come from the Eye and Mouse Extended
extension, which is GPL-3.0.
