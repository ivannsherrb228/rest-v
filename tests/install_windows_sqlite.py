"""Place the SQLite runtime shipped with 64-bit CPython next to the server."""
import ctypes
import pathlib
import shutil
import sys

target = pathlib.Path(sys.argv[1]).resolve()
base = pathlib.Path(sys.base_prefix)
candidates = (base / "DLLs" / "sqlite3.dll", base / "sqlite3.dll")
source = next((p for p in candidates if p.is_file()), None)
if source is None:
    raise RuntimeError(f"SQLite runtime not found in {base}")
required = ("open", "close", "exec", "prepare_v2", "step", "finalize",
            "bind_text", "column_count", "column_int", "column_text")
library = ctypes.CDLL(str(source))
for symbol in required:
    getattr(library, "sqlite3_" + symbol)
target.mkdir(parents=True, exist_ok=True)
shutil.copy2(source, target / "sqlite3.dll")
print("SQLite runtime copied and exports verified:", target / "sqlite3.dll")
