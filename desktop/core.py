"""Veil's engine for the desktop window: read a file, hide its details, save the safe copy and key, put them back.

No window code here, so it can be tested on its own.
"""
from __future__ import annotations

import json
import os
import re
import sys
import zipfile
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree

HERE = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent))
sys.path.append(str(HERE.parent / "python"))  # paste_guard.py in this repo

import paste_guard as pg  # noqa: E402

TEXT_TYPES = {".txt", ".md", ".csv", ".json", ".log", ".tsv", ".eml", ".html", ".xml"}
GROUPS = [("Secrets", {"SECRET"}), ("Contact details", {"EMAIL", "PHONE", "ADDRESS"}), ("Numbers", {"SSN", "CARD", "IP"})]
SAMPLE_TERMS = "Northwind Health = CLIENT\nProject Falcon = PROJECT\nDana Whitfield = PERSON"
SAMPLE_TEXT = """Kickoff call, Tuesday

Call with Northwind Health about Project Falcon. Dana Whitfield (dana.w@northwindhealth.org, (201) 555-0148) wants the data migration signed off before go-live.

Invoices go to 41 Harbor Street, Jersey City. Finance needs the purchase order number before the first payment. Northwind Health pays on 30-day terms.

Sandbox key for the test import: sk-test-4f1c9e2b7a6d5c4b3a2f1e0d3f9a. Rotate it after the demo.

Next step: Dana Whitfield shares the Project Falcon data dictionary by Friday."""


# ---------- folders
def data_dir() -> Path:
    d = Path(os.environ.get("APPDATA") or Path.home() / ".config") / "Veil"
    d.mkdir(parents=True, exist_ok=True)
    return d


def out_dir() -> Path:
    d = Path(os.environ.get("VEIL_OUT") or Path.home() / "Documents" / "Veil")
    d.mkdir(parents=True, exist_ok=True)
    return d


def settings() -> dict:
    try:
        return json.loads((data_dir() / "settings.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}


def save_settings(s: dict) -> None:
    (data_dir() / "settings.json").write_text(json.dumps(s, indent=1, ensure_ascii=False), encoding="utf-8")


def terms_path() -> Path:
    return data_dir() / "always-hide.txt"


def load_terms() -> str:
    try:
        return terms_path().read_text(encoding="utf-8")
    except OSError:
        return ""


def save_terms(text: str) -> int:
    terms_path().write_text(text, encoding="utf-8")
    return len(pg.parse_terms(text))


# ---------- reading files
def read_docx(path: Path) -> str:
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
    with zipfile.ZipFile(path) as z:
        root = ElementTree.fromstring(z.read("word/document.xml"))
    paras = []
    for p in root.iter(ns + "p"):
        paras.append("".join(t.text or "" for t in p.iter(ns + "t")))
    return "\n".join(paras)


def read_any(path: Path) -> str:
    ext = path.suffix.lower()
    if ext == ".docx":
        return read_docx(path)
    if ext in TEXT_TYPES or ext == "":
        data = path.read_bytes()
        for enc in ("utf-8-sig", "cp1252"):
            try:
                return data.decode(enc)
            except UnicodeDecodeError:
                continue
        return data.decode("utf-8", errors="replace")
    raise ValueError(f"Veil reads text, Markdown, CSV and Word (.docx) files, not {ext} files.")


# ---------- hiding
def group_of(typ: str) -> str:
    for g, types in GROUPS:
        if typ in types:
            return g
    return "Names and your terms"


def hide(text: str, terms_text: str, keep: list[str] | None = None, mapping: dict | None = None) -> dict:
    """Finds the details, swaps in stand-ins and returns everything the window shows.

    With a client's mapping, details seen before keep the stand-in they had last time."""
    spans = pg.detect(text, pg.parse_terms(terms_text), keep or [])
    safe, items, mapping = pg.mask(text, spans, json.loads(json.dumps(mapping)) if mapping else None)
    counts: dict[str, int] = {}
    marks = []
    for s in spans:
        ph = mapping["byValue"][s["type"] + "|" + pg._norm_key(s["value"])]
        counts[ph] = counts.get(ph, 0) + 1
        marks.append({"start": s["start"], "end": s["end"], "ph": ph.strip("[]")})
    order = [g for g, _ in GROUPS[::-1]]
    listed = [{"ph": i["placeholder"].strip("[]"), "value": i["value"], "type": i["type"], "label": pg.LABELS.get(i["type"], "Your term"),
               "group": group_of(i["type"]), "count": counts[i["placeholder"]]} for i in items]
    listed.sort(key=lambda x: (["Names and your terms"] + order).index(x["group"]))
    return {"original": text, "safe": safe, "marks": marks, "items": listed, "mapping": mapping,
            "total": sum(counts.values())}


def save(name: str, result: dict) -> dict:
    stem = re.sub(r'[<>:"/\\|?*]+', " ", Path(name).stem).strip() or "pasted text"
    ext = Path(name).suffix.lower()
    safe_ext = ext if ext in TEXT_TYPES else ".txt"
    d = out_dir()
    safe_path, key_path = d / f"{stem}.safe{safe_ext}", d / f"{stem}.key.json"
    safe_path.write_text(result["safe"], encoding="utf-8")
    key = {"veil": 1, "file": name, "saved": datetime.now().isoformat(timespec="seconds"), "mapping": result["mapping"]}
    key_path.write_text(json.dumps(key, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"safe": str(safe_path), "key": str(key_path)}


# ---------- putting them back
def read_key(path: str | Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    mapping = data.get("mapping", data)  # key files from Veil, or .map.json from the command line tool
    if "byPlaceholder" not in mapping:
        raise ValueError("That isn't a Veil key file.")
    return {"mapping": mapping, "file": data.get("file", Path(path).name), "saved": data.get("saved", "")}


def restore(text: str, mapping: dict) -> dict:
    marks, out, pos = [], [], 0
    missing = set()
    for m in pg.PH_RE.finditer(text):
        ph = f"[{m.group(1)}_{m.group(2)}]"
        val = mapping["byPlaceholder"].get(ph)
        out.append(text[pos:m.start()])
        if val is None:
            missing.add(ph)
            out.append(m.group(0))
        else:
            start = sum(len(x) for x in out)
            out.append(val)
            marks.append({"start": start, "end": start + len(val), "ph": ph.strip("[]")})
        pos = m.end()
    out.append(text[pos:])
    return {"text": "".join(out), "marks": marks, "count": len(marks), "missing": sorted(missing)}


def keys_list() -> list[dict]:
    out = []
    for p in sorted(out_dir().glob("*.key.json"), key=lambda p: p.stat().st_mtime, reverse=True)[:20]:
        try:
            k = read_key(p)
            out.append({"path": str(p), "file": k["file"], "saved": k["saved"], "count": len(k["mapping"]["byPlaceholder"])})
        except (OSError, ValueError):
            continue
    return out


def system_theme() -> str:
    if sys.platform != "win32":
        return "dark"
    try:
        import winreg
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows\CurrentVersion\Themes\Personalize") as k:
            return "light" if winreg.QueryValueEx(k, "AppsUseLightTheme")[0] else "dark"
    except OSError:
        return "dark"


def copy_text(text: str) -> bool:
    """Puts text on the Windows clipboard."""
    if sys.platform != "win32":
        return False
    import ctypes
    from ctypes import wintypes
    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    k32.GlobalAlloc.restype = wintypes.HGLOBAL
    k32.GlobalAlloc.argtypes = [wintypes.UINT, ctypes.c_size_t]
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    u32.SetClipboardData.restype = wintypes.HANDLE
    u32.SetClipboardData.argtypes = [wintypes.UINT, wintypes.HANDLE]
    u32.OpenClipboard.argtypes = [wintypes.HWND]
    data = text.encode("utf-16-le") + b"\0\0"
    if not u32.OpenClipboard(None):
        return False
    try:
        u32.EmptyClipboard()
        h = k32.GlobalAlloc(0x0002, len(data))
        p = k32.GlobalLock(h)
        ctypes.memmove(p, data, len(data))
        k32.GlobalUnlock(h)
        u32.SetClipboardData(13, h)
        return True
    finally:
        u32.CloseClipboard()


def read_clipboard() -> str:
    """Text on the Windows clipboard, or an empty string."""
    if sys.platform != "win32":
        return ""
    import ctypes
    from ctypes import wintypes
    k32, u32 = ctypes.windll.kernel32, ctypes.windll.user32
    k32.GlobalLock.restype = ctypes.c_void_p
    k32.GlobalLock.argtypes = [wintypes.HGLOBAL]
    k32.GlobalUnlock.argtypes = [wintypes.HGLOBAL]
    u32.GetClipboardData.restype = wintypes.HANDLE
    u32.OpenClipboard.argtypes = [wintypes.HWND]
    if not u32.IsClipboardFormatAvailable(13) or not u32.OpenClipboard(None):
        return ""
    try:
        h = u32.GetClipboardData(13)
        if not h:
            return ""
        p = k32.GlobalLock(h)
        try:
            return ctypes.wstring_at(p) if p else ""
        finally:
            k32.GlobalUnlock(h)
    finally:
        u32.CloseClipboard()


def stand_ins(text: str) -> list[str]:
    """Stand-ins like [PERSON_1] found in a piece of text, in the form keys use."""
    return sorted({f"[{m.group(1)}_{m.group(2)}]" for m in pg.PH_RE.finditer(text or "")})


# ---------- clients: one key per client, so stand-ins stay the same across files and chats
def clients_dir() -> Path:
    d = data_dir() / "clients"
    d.mkdir(parents=True, exist_ok=True)
    return d


def client_slug(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")[:60] or "client"


def clients() -> list[dict]:
    out = []
    for p in sorted(clients_dir().glob("*.json")):
        try:
            d = json.loads(p.read_text(encoding="utf-8"))
            out.append({"id": p.stem, "name": d["name"], "count": len(d["mapping"]["byPlaceholder"])})
        except (OSError, ValueError, KeyError):
            continue
    return sorted(out, key=lambda c: c["name"].lower())


def client_load(cid: str) -> dict:
    return json.loads((clients_dir() / f"{client_slug(cid)}.json").read_text(encoding="utf-8"))


def client_add(name: str) -> dict:
    name = name.strip()[:80]
    cid = client_slug(name)
    p = clients_dir() / f"{cid}.json"
    if not p.exists():
        p.write_text(json.dumps({"veil": 1, "name": name, "mapping": pg.empty_mapping()}, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"id": cid, "name": name}


def client_remember(cid: str, mapping: dict) -> None:
    """Adds new stand-ins to the client's key. Existing ones never change."""
    d = client_load(cid)
    m = d["mapping"]
    for k, v in mapping["byValue"].items():
        m["byValue"].setdefault(k, v)
    for k, v in mapping["byPlaceholder"].items():
        m["byPlaceholder"].setdefault(k, v)
    for k, v in mapping["counters"].items():
        m["counters"][k] = max(m["counters"].get(k, 0), v)
    d["saved"] = datetime.now().isoformat(timespec="seconds")
    tmp = clients_dir() / f"{cid}.json.tmp"
    tmp.write_text(json.dumps(d, indent=1, ensure_ascii=False), encoding="utf-8")
    os.replace(tmp, clients_dir() / f"{cid}.json")


def ai_link(site: str, text: str, prefill: bool) -> tuple[str, bool]:
    """Address that opens a new chat. Short text with a question goes into the box; longer text is pasted by hand."""
    from urllib.parse import quote
    base = {"chatgpt": "https://chatgpt.com/", "claude": "https://claude.ai/new"}[site]
    q = quote(text)
    if prefill and len(q) <= 6000:
        return f"{base}?q={q}", True
    return base, False
