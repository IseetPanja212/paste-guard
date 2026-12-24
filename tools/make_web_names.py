"""Writes web/names.js, the name lists for the online version, from python/. Run: python3 tools/make_web_names.py"""
import json, sys
from pathlib import Path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "python"))
import name_data as d, name_finder as f  # noqa: E401,E402
sets = {k: getattr(d, k) for k in ("FIRST", "LAST", "TOP_LAST", "WORDY")} | {k: getattr(f, k) for k in ("COMMON", "PLACE_BEFORE", "PARTICLES", "VERBISH", "GENERIC_ORG")}
(ROOT / "web/names.js").write_text("// Made by tools/make_web_names.py from the app's own lists. Don't edit by hand.\n" + "".join(
    f"export const {k} = new Set({json.dumps(' '.join(sorted(v)), ensure_ascii=False)}.split(' '));\n" for k, v in sets.items()), encoding="utf-8")
