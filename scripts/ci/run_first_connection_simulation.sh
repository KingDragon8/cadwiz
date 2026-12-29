#!/usr/bin/env bash
# Usage: run_first_connection_simulation.sh FREECAD_FOLDER OUTPUT [REPOSITORY]
# Plays a new user's first connection in the real FreeCAD, in its light and dark themes.
# Every run uses a disposable home; the user's own settings are never touched.
set -u
freecad=$(cd "$1" && pwd); mkdir -p "$2"; out=$(cd "$2" && pwd)
here=$(cd "$(dirname "$0")" && pwd); repo=$(cd "${3:-$here/../..}" && pwd)
status=0
for theme in "FreeCAD Light" "FreeCAD Dark"; do
  home=$(mktemp -d); dir="$out/${theme// /-}"; rm -rf "$dir"; mkdir -p "$dir" "$home/user/Mod"
  ln -s "$repo" "$home/user/Mod/CADWiz"
  cp "$freecad/usr/share/Gui/PreferencePacks/$theme/$theme.cfg" "$home/user.cfg"
  CI=true HOME="$home" XDG_DATA_HOME="$home/data" XDG_CONFIG_HOME="$home/config" CODEX_HOME="$home/codex" \
  FREECAD_USER_HOME="$home/user" CADWIZ_SETUP_DIR="$home/setup" CADWIZ_SIM_THEME="$theme" CADWIZ_SIM_OUT="$dir" \
  LIBGL_ALWAYS_SOFTWARE=1 timeout 240 xvfb-run -a -s "-screen 0 1600x1000x24" \
    "$freecad/AppRun" --user-cfg "$home/user.cfg" --log-file "$dir/freecad.log" "$here/first_connection_simulation.py" >"$dir/console.txt" 2>&1
  if ! python3 - "$dir/report.json" <<'P'
import json, sys
try:
    r = json.load(open(sys.argv[1]))
except OSError:
    print('FAIL: FreeCAD did not finish the simulation'); raise SystemExit(1)
print(('PASS' if r['passed'] else 'FAIL') + f": {r['theme']}, {len(r['scenes'])} scenes, {len(r['findings'])} problems")
for f in r['findings']:
    print('   -', f['scene'], '|', f['problem'], f.get('contrast', ''), '|', f['text'].replace('\n', ' ')[:170])
raise SystemExit(0 if r['passed'] else 1)
P
  then status=1; tail -5 "$dir/console.txt"; fi
done
exit $status
