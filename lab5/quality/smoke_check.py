import json
import sys
from pathlib import Path

root = Path(__file__).resolve().parent
previous_file = Path(sys.argv[1]) if len(sys.argv) > 1 else root / "snapshot_previous.json"
current_file = Path(sys.argv[2]) if len(sys.argv) > 2 else root / "snapshot_current.json"
previous = json.loads(previous_file.read_text(encoding="utf-8"))
current = json.loads(current_file.read_text(encoding="utf-8"))
warning = False
if current["run_records"] < previous["run_records"] * 0.8:
    print("WARNING: record count fell by more than 20%")
    warning = True
if current["required_missing_percent"] > 5:
    print("WARNING: more than 5% of records lack mandatory fields")
    warning = True
if not warning:
    print("OK: no record-count or completeness degradation")
