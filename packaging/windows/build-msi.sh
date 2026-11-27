#!/bin/sh
# Makes the Windows 64-bit packages from Marsik frozen on Windows with
#   python packaging/freeze.py build_exe --build-exe build/Marsik
# into
#   dist/Marsik-<version>-win64.msi    installer, described in marsik.wxs
#   dist/Marsik-<version>-win64.zip    the application without installing, in a Marsik folder
# Runs on Linux. Where wixl, wixl-heat (msitools) and zip are installed, as in CI, it runs
# them; otherwise it runs itself in a container made from the Containerfile next to it.
#   sh packaging/windows/build-msi.sh [the frozen folder, build/Marsik by default]
set -e
cd "$(dirname "$0")/../.."
app=$(cd "${1:-build/Marsik}" && pwd)
version=$(sed -n 's/^__version__ = "\(.*\)"/\1/p' marsik/__init__.py)
if [ ! -f "$app/Marsik.exe" ]; then
  echo "$app/Marsik.exe not found: freeze Marsik on Windows first" >&2
  exit 1
fi

if [ -z "$MARSIK_IN_CONTAINER" ] && ! command -v wixl >/dev/null; then
  engine=$(command -v podman || command -v docker) || {
    echo "Needs wixl, wixl-heat and zip, or podman or docker to run them in" >&2
    exit 1
  }
  "$engine" build -q -t marsik-msi-build packaging/windows >/dev/null
  exec "$engine" run --rm -v "$PWD:/src:Z" -v "$app:/app:ro,Z" -w /src \
    -e MARSIK_IN_CONTAINER=1 marsik-msi-build sh packaging/windows/build-msi.sh /app
fi

mkdir -p dist build/msi
msi="dist/Marsik-$version-win64.msi"
zip="dist/Marsik-$version-win64.zip"
rm -f "$msi" "$zip"

# Every file of the application, as components of the Main feature. wixl only takes
# relative paths to the files.
source=$(realpath --relative-to=. "$app")
find "$source" -type f | LC_ALL=C sort | wixl-heat --prefix "$source/" --var var.SOURCEDIR \
  --component-group AppFiles --directory-ref INSTALLDIR --win64 > build/msi/app-files.wxs
wixl --arch x64 -D Win64=yes -D VERSION="$version" -D SOURCEDIR="$source" \
  -D ICON=marsik/assets/icon.ico -o "$msi" packaging/windows/marsik.wxs build/msi/app-files.wxs

( cd "$app/.." && zip -q -r -X "$OLDPWD/$zip" "$(basename "$app")" )
ls -l "$msi" "$zip"
