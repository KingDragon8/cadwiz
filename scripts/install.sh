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
if [ "${1:-}" = --source ]; then
  fail '--source no longer modifies assistant settings. Use AI Wiz Setup after installing the workbench.'
fi
if [ -n "${MOD_DIR:-}" ]; then
  fail 'MOD_DIR overrides are not trusted. Select FreeCAD using FREECAD_APP or FREECAD_PY; its runtime supplies the data directory.'
fi
if [ -n "${FREECAD_PY:-}" ]; then
  [ -x "$FREECAD_PY" ] || fail 'FREECAD_PY is not executable.'
  selected="$FREECAD_PY"
  case "$selected" in *.app/*) prepare_app "${selected%%.app/*}.app" ;; esac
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
      match_paths=()
      probe='import FreeCAD; assert tuple(map(int, FreeCAD.Version()[:2])) >= (1,1); assert FreeCAD.getUserAppDataDir()'
      for name in freecad-python python3; do
        candidate="$(command -v "$name" || true)"
        [ -n "$candidate" ] || continue
        canonical="$(readlink -f "$candidate")"
        libraries=("")
        # Debian/MX installations may keep FreeCAD.so outside Python's default path.
        # Only inspect fixed system locations, never arbitrary downloaded files.
        if ! "$candidate" -c "$probe" >/dev/null 2>&1; then
          libraries=()
          for directory in /usr/lib/freecad/lib /usr/lib/freecad-python3/lib; do
            if [ -f "$directory/FreeCAD.so" ]; then
              libraries+=("$(readlink -f "$directory")")
            fi
          done
        fi
        for library in "${libraries[@]}"; do
          search_path="${PYTHONPATH:-}"
          if [ -n "$library" ]; then search_path="$library${search_path:+:$search_path}"; fi
          if PYTHONPATH="$search_path" "$candidate" -c "$probe" >/dev/null 2>&1; then
            duplicate=false
            for index in "${!matches[@]}"; do
              if [ "${matches[$index]}" = "$canonical" ] && [ "${match_paths[$index]}" = "$search_path" ]; then duplicate=true; fi
            done
            if [ "$duplicate" = false ]; then
              matches+=("$canonical")
              match_paths+=("$search_path")
            fi
          fi
        done
      done
      if [ "${#matches[@]}" -eq 1 ]; then export PYTHONPATH="${match_paths[0]}"; fi
      ;;
    *) fail 'Use the Windows Setup.exe on Windows.' ;;
  esac
  [ "${#matches[@]}" -eq 1 ] || fail 'Could not choose one FreeCAD 1.1 runtime. Select a custom installation with FREECAD_APP=/path/FreeCAD.app or FREECAD_PY=/path/to/its/python. No installation was changed.'
  selected="${matches[0]}"
  case "$selected" in *.app/*) export PYTHONPATH="${original_pythonpath:-}"; prepare_app "${selected%%.app/*}.app" ;; esac
fi
exec "$selected" "$REPO/CADWiz/src/integrations/cadwiz_plugin/installation.py" --source "$REPO/CADWiz" "$@"
