---
name: changelog
description: Update the changelog of Marsik (CHANGELOG.md in the repository root, in English) from the git commits made since the last commit already covered. Use when asked to update or put together the changelog or "what's new", on the /changelog command, and before a version tag is pushed.
---

# The Marsik changelog

The changelog is `CHANGELOG.md` in the repository root. It is read on GitHub, and the
section of a version becomes the notes of its GitHub release: the **Build** workflow copies
it there when the version tag is pushed. So it is in English only, like the README and the
interface.

It says what has changed **for the person using Marsik**, in plain words. It is not a list
of commits.

## Versions

The version is `__version__` in `marsik/__init__.py` (`0.1.1`, semantic versioning), and a
release is a pushed tag `v<version>`, for example `v0.1.1`. The workflow refuses a tag that
does not match `__version__`, and the packages are named after it.

- Changes go into `## Unreleased` first; the section gets its number when the version is
  released.
- The current version is in `marsik/__init__.py`, the released ones are the tags
  (`git tag -l 'v*' --sort=-v:refname`). The next release gets the next patch number
  (`0.1.0` → `0.1.1`), unless the person says otherwise: a minor number for bigger new
  features, as the person decides.

## Format

```markdown
# Changelog

<!-- last-commit: <full hash of the last commit covered> -->

## Unreleased

### New
- ...

### Fixed
- ...

## Version 0.1.1 — 27.11.2026
...
```

- Sections go newest first: `## Unreleased` (when there is something not released yet),
  then `## Version <X.Y.Z> — <DD.MM.YYYY>`, where the date is the day of the release.
  The dash is an em dash, `—`; the workflow looks for exactly this heading.
- A section has only two groups, in this order. Leave out a group that would be empty.
  - `### New`
  - `### Fixed`
- There is one `<!-- last-commit: ... -->` line, right after `# Changelog`: the commit up to
  which the changelog is written.
- Plain GitHub Markdown: headings, items starting with `- `, `**bold**`, `` `code` ``.
  No tables, images or nested lists.

## Steps

1. Read the `last-commit` mark in `CHANGELOG.md` and list the commits made since:
   ```bash
   git log <last-commit>..HEAD --no-merges --reverse --format='%H|%ad|%s' --date=short
   ```
   When there is no `CHANGELOG.md` or no mark yet, start from the latest version tag
   (`git describe --tags --abbrev=0 --match 'v*'`) instead of `<last-commit>`.
2. Drop what the person using Marsik does not see (see below).
3. When a commit message does not make clear what changed, look at `git show --stat <hash>`
   and, if needed, at the diff, to find out what the person sees. Do not make up anything
   that is not in the code.
4. Several commits about the same thing become one item. A fix of something that was added
   in the same unreleased section is not a separate item: the item about the feature just
   describes it as it works now.
5. Add the items to `## Unreleased`; make that section, right after the `last-commit` line,
   when it is not there.
6. When nothing visible has changed at all, add nothing (no empty `Unreleased` section) and
   only move the mark.
7. Set `last-commit` to the full hash of the last commit looked at (`HEAD`), even when that
   commit itself did not make it into the changelog.
8. **When the version is being released** (asked to "release", "close the version", or
   given a number):
   - rename `## Unreleased` to `## Version <X.Y.Z> — <today, DD.MM.YYYY>`, with the number
     from **Versions** above;
   - set `__version__` in `marsik/__init__.py` to the same number;
   - commit both as `[release] Version <X.Y.Z>`, and tag that commit `v<X.Y.Z>`. Pushing
     the tag builds the packages and publishes the release with this section as its notes.
9. **Do not commit, tag or push** unless asked. Show the resulting section and the list of
   commits left out, each with its reason in one line.

## What stays out

- Commits marked `[chore]`, `[docs]`, `[refactor]`, `[test]`, `[ci]`, `[release]`: the
  README, the pictures in `assets/`, this skill, the version bump itself.
- Building and packaging: `packaging/`, `requirements-build.txt`, `.gitignore`, `.github/`.
- Things that exist only for development: `tests/` and their fixtures, probes, debug output.
- A `[feat]` or `[fix]` that is internal through and through (changes nothing the person
  sees or does) is left out too.
- Translations count only as a whole new language or a whole area translated, not as
  wording fixes.

## How to write

- In the words of the person using Marsik: "Added …", "The cat can now …",
  "The settings now have …", "Fixed: … did not …".
- Names of tabs, settings, menu items and values are written exactly as in the interface,
  in English: the settings tabs **Mouse indicator**, **Pointer trail**, **Cat**; the tray
  menu items **Mouse indicator**, **Pointer trail (hold Ctrl)**, **Cat**, **Settings**,
  **Quit**; settings like **Distance to the cursor**, **Click colors**,
  **Show** → **Always**. Take them from the code (`self.tr("…")` in `marsik/prefs.py` and
  `marsik/app.py`); do not invent or reword them.
- A big new feature is in bold: `**Pointer trail**`. Keys are in code: `` `Ctrl` ``.
- Mention Windows, macOS, Linux X11 or Wayland only where the change is about them.
- No commit hashes, no names of source files, no settings keys such as `cat/size`, no
  internal names of classes, functions or states.
- One item is one change, in one or two sentences.
