#!/bin/bash
set -eo pipefail
cd "$(dirname "$0")"
ROOT="$PWD"
if ! xcode-select -p >/dev/null 2>&1 || ! command -v clang++ >/dev/null 2>&1; then
  echo 'Установите инструменты разработчика: xcode-select --install'; exit 1
fi
if ! command -v python3 >/dev/null 2>&1; then
  echo 'Не найден Python 3.'; exit 1
fi
STAMP=$(date +%Y%m%d_%H%M%S)
OUTPUT="$ROOT/Скриншоты_$STAMP"
VENV=$(mktemp -d "${TMPDIR:-/tmp}/insurance-venv.XXXXXXXX")
trap 'rm -rf "$VENV"' EXIT
python3 -m venv "$VENV"
"$VENV/bin/python" -m pip install playwright
CHROME_ARGS=()
if [[ -x '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome' ]]; then
  CHROME_ARGS=(--chrome '/Applications/Google Chrome.app/Contents/MacOS/Google Chrome')
elif [[ -x '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge' ]]; then
  CHROME_ARGS=(--chrome '/Applications/Microsoft Edge.app/Contents/MacOS/Microsoft Edge')
else
  "$VENV/bin/python" -m playwright install chromium
fi
# Bash 3.2 on macOS, with nounset: use the array only if nonempty.
if [[ ${#CHROME_ARGS[@]} -gt 0 ]]; then
  "$VENV/bin/python" tests/capture_coursework.py --output "$OUTPUT" "${CHROME_ARGS[@]}"
else
  "$VENV/bin/python" tests/capture_coursework.py --output "$OUTPUT"
fi
"$VENV/bin/python" - "$OUTPUT" <<'PY'
import pathlib,sys,zipfile
out=pathlib.Path(sys.argv[1]); z=out.with_suffix('.zip')
with zipfile.ZipFile(z,'w',zipfile.ZIP_DEFLATED) as f:
 for p in sorted(out.iterdir()):
  if p.is_file():f.write(p,p.name)
print('Готовый архив:',z)
PY
open "$ROOT"
