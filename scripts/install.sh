#!/usr/bin/env bash
# SPDX-License-Identifier: LGPL-2.1-or-later
# Install only the workbench. Network, pip and assistant settings are not used.
set -euo pipefail
REPO="$(cd "$(dirname "$0")/.." && pwd)"
fail() { printf 'CADWiz: %s\n' "$*" >&2; exit 2; }
# The official Mac bundle's Python does not necessarily include FreeCAD.so's
# directory on sys.path. Discover it in the selected app, rather than requiring
# the owner to edit Python or guess a library location.
prepare_app() {
  local app="$1" module
  module="$(find "$app/Contents" \( -name 'FreeCAD.so' -o -name 'FreeCAD.cpython-*.so' \) -print 2>/dev/null | head -n 1)"
  if [ -n "$module" ]; then
    export PYTHONPATH="$(dirname "$module")${PYTHONPATH:+:$PYTHONPATH}"
  fi
}
# FreeCAD's own Linux download is one AppImage file. It carries its Python inside and
# can run it for us; the folder with FreeCAD's module is only known once it is running.
appimage_python() {
  local image="$1"; shift
  "$image" python -c 'import os, runpy, sys
sys.path.insert(0, os.environ["PATH_TO_FREECAD_LIBDIR"])
sys.argv = sys.argv[1:]
sys.path.insert(0, os.path.dirname(sys.argv[0]))
runpy.run_path(sys.argv[0], run_name="__main__")' "$@"
}
appimage_works() {
  [ -x "$1" ] && "$1" python -c 'import os, sys
sys.path.insert(0, os.environ["PATH_TO_FREECAD_LIBDIR"])
import FreeCAD
assert tuple(map(int, FreeCAD.Version()[:2])) >= (1, 1)' >/dev/null 2>&1
}
INSTALLER="$REPO/freecad/CADWiz/integrations/cadwiz_plugin/installation.py"
if [ "${1:-}" = --source ]; then
  fail '--source no longer modifies assistant settings. Use Connect your AI after installing the workbench.'
fi
if [ -n "${MOD_DIR:-}" ]; then
  fail 'MOD_DIR overrides are not trusted. Select FreeCAD using FREECAD_APP or FREECAD_PY; its runtime supplies the data directory.'
fi
if [ -n "${FREECAD_PY:-}" ]; then
  [ -x "$FREECAD_PY" ] || fail 'FREECAD_PY is not executable.'
  selected="$FREECAD_PY"
  case "$selected" in
    *.app/*) prepare_app "${selected%%.app/*}.app" ;;
    *) # An unpacked AppImage keeps FreeCAD's module beside, not inside, its Python
      lib="$(cd "$(dirname "$selected")/.." && pwd)/lib"
      if [ -f "$lib/FreeCAD.so" ]; then export PYTHONPATH="$lib${PYTHONPATH:+:$PYTHONPATH}"; fi ;;
  esac
else
  matches=()
  case "$(uname -s)" in
    Darwin)
      apps=()
      if [ -n "${FREECAD_APP:-}" ]; then
        apps+=("$FREECAD_APP")
      else
        while IFS= read -r app; do apps+=("$app"); done < <(
          find /Applications "$HOME/Applications" -type d -name '*.app' -prune -iname '*freecad*.app' -print 2>/dev/null || true)
      fi
      original_pythonpath="${PYTHONPATH:-}"
      for app in "${apps[@]}"; do
        export PYTHONPATH="$original_pythonpath"
        prepare_app "$app"
        for candidate in "$app/Contents/Resources/bin/python" "$app/Contents/Resources/bin/python3" "$app/Contents/bin/python3" "$app/Contents/MacOS/python"; do
          if [ -x "$candidate" ] && "$candidate" -c 'import FreeCAD; assert tuple(map(int, FreeCAD.Version()[:2])) >= (1,1); assert FreeCAD.getUserAppDataDir()' >/dev/null 2>&1; then
            matches+=("$candidate")
            break
          fi
        done
      done
      ;;
    Linux)
      if [ -n "${FREECAD_APP:-}" ]; then
        appimage_works "$FREECAD_APP" || fail "FreeCAD 1.1 or newer did not start from $FREECAD_APP. Check that the file may be run as a program (Properties, Permissions). Nothing was changed."
        appimage_python "$FREECAD_APP" "$INSTALLER" --source "$REPO" "$@"
        exit
      fi
      for name in freecad-python python3; do
        candidate="$(command -v "$name" || true)"
        if [ -n "$candidate" ] && "$candidate" -c 'import FreeCAD; assert tuple(map(int, FreeCAD.Version()[:2])) >= (1,1)' >/dev/null 2>&1; then
          matches+=("$candidate")
          break
        fi
      done
      if [ "${#matches[@]}" -eq 0 ]; then
        # Newest first. Every FreeCAD 1.1 keeps its add-ons in the same folder.
        places=()
        for place in "$PWD" "$REPO/.." "$HOME/Downloads" "$HOME/Applications" "$HOME/Desktop" "$HOME/.local/bin" "$HOME/bin" "$HOME" /opt /usr/local/bin; do
          if [ -d "$place" ]; then places+=("$place"); fi
        done
        while IFS= read -r image; do
          if appimage_works "$image"; then
            printf 'Using %s\n' "$image"
            appimage_python "$image" "$INSTALLER" --source "$REPO" "$@"
            exit
          fi
        done < <(find "${places[@]}" -maxdepth 2 -type f -iname '*freecad*.appimage' -printf '%T@ %p\n' 2>/dev/null | sort -rnu | cut -d' ' -f2-)
        fail 'Could not find FreeCAD 1.1 or newer. If FreeCAD is an AppImage, run: FREECAD_APP=/path/to/FreeCAD.AppImage bash scripts/install.sh   Otherwise set FREECAD_PY to its Python. Nothing was changed.'
      fi
      ;;
    *) fail 'Use the Windows Setup.exe on Windows.' ;;
  esac
  [ "${#matches[@]}" -eq 1 ] || fail 'Could not choose one FreeCAD 1.1 runtime. Select a custom installation with FREECAD_APP=/path/FreeCAD.app or FREECAD_PY=/path/to/its/python. No installation was changed.'
  selected="${matches[0]}"
  case "$selected" in *.app/*) export PYTHONPATH="${original_pythonpath:-}"; prepare_app "${selected%%.app/*}.app" ;; esac
fi
exec "$selected" "$INSTALLER" --source "$REPO" "$@"
