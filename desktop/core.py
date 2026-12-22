"""Veil's engine for the desktop window: read a file, hide its details, save the safe copy and key, put them back.

No window code here, so it can be tested on its own.
"""
from __future__ import annotations

import hashlib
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
GROUPS = [("Secrets", {"SECRET"}), ("Contact details", {"EMAIL", "PHONE", "ADDRESS"}), ("Numbers", {"SSN", "CARD", "IP", "ID", "IBAN", "DOB"})]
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


def key_dir() -> Path:
    """Keys hold the real names and numbers. Documents is often copied to OneDrive, so they live in a folder that stays on this PC."""
    base = Path(os.environ["VEIL_OUT"]) if os.environ.get("VEIL_OUT") else Path(os.environ.get("LOCALAPPDATA") or Path.home() / ".local" / "share") / "Veil"
    d = base / "keys"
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
MOST_UNPACKED = 150 * 1024 * 1024  # a small file can be built to unpack into gigabytes and use up all the memory


class TooBig(ValueError):
    pass


def unpack(z: zipfile.ZipFile, names: list[str]) -> list[bytes]:
    """The named parts of a Word or Excel file, refused if they're absurdly large or carry their own text shortcuts (DTDs)."""
    if sum(z.getinfo(n).file_size for n in names) > MOST_UNPACKED:
        raise TooBig("That file is too big once it's unpacked. Split it, or paste the part you need.")
    out = [z.read(n) for n in names]
    if any(re.search(rb"<\0?!\0?D\0?O\0?C\0?T\0?Y\0?P\0?E", x) for x in out):  # Word and Excel never write one
        raise zipfile.BadZipFile("unexpected DOCTYPE")
    return out


def read_docx(path) -> str:
    """Text of a Word file, headers, footers, footnotes and comments included, so nothing private hides there."""
    ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"

    def paras(xml: bytes) -> list[str]:
        out = []
        for p in ElementTree.fromstring(xml).iter(ns + "p"):
            bits = [t.text or "" if t.tag == ns + "t" else "\t" if t.tag == ns + "tab" else "\n" if t.tag in (ns + "br", ns + "cr") else ""
                    for t in p.iter() if not (t.tag == ns + "tab" and "val" in "".join(t.attrib))]
            out.append("".join(bits))
        return out

    with zipfile.ZipFile(path) as z:
        names = z.namelist()
        parts = [n for n in names if re.fullmatch(r"word/header\d*\.xml", n)] + ["word/document.xml"] + \
                [n for n in names if re.fullmatch(r"word/(footer\d*|footnotes|endnotes|comments)\.xml", n)]
        blocks = []
        for n, xml in zip(parts, unpack(z, parts)):
            ps = paras(xml)
            if n == "word/document.xml" or any(x.strip() for x in ps):
                blocks.append("\n".join(ps if n == "word/document.xml" else [x for x in ps if x.strip()]))
    return "\n\n".join(blocks)


def read_xlsx(path) -> str:
    """Cell text of an Excel file, one tab-separated line per row, with sheet names."""
    ns = {"m": "http://schemas.openxmlformats.org/spreadsheetml/2006/main"}
    with zipfile.ZipFile(path) as z:
        shared = []
        have = [n for n in z.namelist() if n in ("xl/sharedStrings.xml", "xl/workbook.xml") or re.fullmatch(r"xl/worksheets/sheet\d+\.xml", n)]
        xml = dict(zip(have, unpack(z, have)))
        if "xl/sharedStrings.xml" in xml:
            for si in ElementTree.fromstring(xml["xl/sharedStrings.xml"]).findall("m:si", ns):
                shared.append("".join(t.text or "" for t in si.iter("{%s}t" % ns["m"])))
        titles = [s.get("name") for s in ElementTree.fromstring(xml["xl/workbook.xml"]).iter("{%s}sheet" % ns["m"])]
        sheets = sorted((n for n in have if n.startswith("xl/worksheets/")), key=lambda n: int(re.findall(r"\d+", n)[0]))
        out = []
        for i, n in enumerate(sheets):
            rows = []
            for row in ElementTree.fromstring(xml[n]).iter("{%s}row" % ns["m"]):
                cells = []
                for c in row.findall("m:c", ns):
                    v = c.find("m:v", ns)
                    if c.get("t") == "s" and v is not None:
                        cells.append(shared[int(v.text)])
                    elif c.get("t") == "inlineStr":
                        cells.append("".join(t.text or "" for t in c.iter("{%s}t" % ns["m"])))
                    else:
                        cells.append(v.text if v is not None and v.text else "")
                rows.append("\t".join(cells).rstrip())
            out.append((f"{titles[i]}\n" if i < len(titles) else "") + "\n".join(rows))
    return "\n\n".join(out)


def read_any(path: Path) -> str:
    ext = path.suffix.lower()
    try:
        if ext == ".docx":
            return read_docx(path)
        if ext == ".xlsx":
            return read_xlsx(path)
    except TooBig:
        raise
    except Exception:  # noqa: BLE001  a damaged file can fail in a dozen ways
        raise ValueError(f"{path.name} looks damaged or password-protected, so Veil can't read it.") from None
    if ext in TEXT_TYPES or ext == "":
        data = path.read_bytes()
        if data[:2] in (b"\xff\xfe", b"\xfe\xff"):  # Notepad's "Unicode" files
            return data.decode("utf-16", errors="replace")
        for enc in ("utf-8-sig", "cp1252"):
            try:
                return data.decode(enc)
            except UnicodeDecodeError:
                continue
        return data.decode("utf-8", errors="replace")
    raise ValueError(f"Veil reads text, Markdown, CSV, Word (.docx) and Excel (.xlsx) files, not {ext} files.")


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
    spans, maybe = pg.hide_names(text, spans, keep or [], mapping)
    safe, items, mapping = pg.mask(text, spans, json.loads(json.dumps(mapping)) if mapping else None)
    counts: dict[str, int] = {}
    marks = []
    for s in spans:
        ph = s["ph"]
        counts[ph] = counts.get(ph, 0) + 1
        marks.append({"start": s["start"], "end": s["end"], "ph": ph.strip("[]")})
    order = [g for g, _ in GROUPS[::-1]]
    listed = [{"ph": i["placeholder"].strip("[]"), "value": i["value"], "type": i["type"], "label": pg.LABELS.get(i["type"], "Your term"),
               "group": group_of(i["type"]), "count": counts[i["placeholder"]]} for i in items]
    listed.sort(key=lambda x: (["Names and your terms"] + order).index(x["group"]))
    return {"original": text, "safe": safe, "marks": marks, "items": listed, "mapping": mapping, "maybe": maybe,
            "total": sum(counts.values())}


def save(name: str, result: dict) -> dict:
    stem = re.sub(r'[<>:"/\\|?*]+', " ", Path(name).stem).strip() or "pasted text"
    ext = Path(name).suffix.lower()
    safe_ext = ext if ext in TEXT_TYPES else ".txt"
    d = out_dir()
    safe_path, key_path = d / f"{stem}.safe{safe_ext}", key_dir() / f"{stem}.key.json"
    safe_path.write_text(result["safe"], encoding="utf-8")
    key = {"veil": 1, "file": name, "saved": datetime.now().isoformat(timespec="seconds"), "mapping": result["mapping"]}
    key_path.write_text(json.dumps(key, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"safe": str(safe_path), "key": str(key_path)}


# ---------- putting them back
def key_mapping(data) -> dict:
    """The part of a key file that matters, checked, since the file may come from someone else."""
    mapping = data.get("mapping", data) if isinstance(data, dict) else None  # Veil's own keys, or .map.json from the command line tool
    known = mapping.get("byPlaceholder") if isinstance(mapping, dict) else None
    if not isinstance(known, dict) or not all(isinstance(v, str) for v in known.values()):
        raise ValueError("That isn't a Veil key file.")
    return mapping


def read_key(path: str | Path) -> dict:
    data = json.loads(Path(path).read_text(encoding="utf-8"))
    mapping = key_mapping(data)
    return {"mapping": mapping, "file": data.get("file", Path(path).name), "saved": data.get("saved", "")}


# How AIs hand stand-ins back: [PERSON_1], [Person 1], \\[PERSON\\_1\\], **PERSON_1**
LOOSE = re.compile(r"\\?\[\s*([A-Za-z][A-Za-z0-9_\\]*?)\\?[_ ](\d+)(?:\\?[_ ](first|last|short))?\s*\\?\]"
                   r"|(?<![\w\[/@.-])([A-Z][A-Z0-9_\\]*?)\\?_(\d+)(?:\\?_(first|last|short))?(?![\w\]@])", re.I)


def lookup(m: re.Match, mapping: dict) -> tuple[str, str | None]:
    """The stand-in a match means, and its real value if the key has one."""
    typ, n, part = (m.group(1), m.group(2), m.group(3)) if m.group(1) else (m.group(4), m.group(5), m.group(6))
    base = f"{typ.replace(chr(92), '').upper()}_{n}"
    ph = f"[{base}_{part.upper()}]" if part else f"[{base}]"
    known = mapping["byPlaceholder"]
    if ph in known:
        return ph, known[ph]
    full = known.get(f"[{base}]")
    if part and full:  # the AI shortened a name on its own
        words = full.split()
        return ph, words[-1] if part.upper() == "LAST" else words[0]
    return ph, None


def check_key(raw: bytes) -> None:
    key_mapping(json.loads(raw.decode("utf-8")))


def restore(text: str, mapping: dict) -> dict:
    marks, out, pos, size = [], [], 0, 0
    missing = set()

    def put(s: str) -> None:
        nonlocal size
        out.append(s)
        size += len(s)

    for m in LOOSE.finditer(text):
        ph, val = lookup(m, mapping)
        put(text[pos:m.start()])
        if val is None:
            if m.group(1) and m.group(1).isupper():
                missing.add(ph)
            put(m.group(0))
        else:
            marks.append({"start": size, "end": size + len(val), "ph": ph.strip("[]")})
            put(val)
        pos = m.end()
    put(text[pos:])
    return {"text": "".join(out), "marks": marks, "count": len(marks), "missing": sorted(missing)}


def keys_list() -> list[dict]:
    out = []
    # keys saved by earlier versions are still beside their safe copies in Documents
    for p in sorted([*key_dir().glob("*.key.json"), *out_dir().glob("*.key.json")], key=lambda p: p.stat().st_mtime, reverse=True)[:20]:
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


def stand_ins(text: str, mapping: dict | None = None) -> list[str]:
    """Stand-ins like [PERSON_1] found in a piece of text, in the form keys use. With a key, only the ones it knows."""
    if mapping is None:
        return sorted({pg.placeholder(m) for m in pg.PH_RE.finditer(text or "")})
    return sorted({ph for ph, val in (lookup(m, mapping) for m in LOOSE.finditer(text or "")) if val is not None})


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
    same = next((c for c in clients() if c["name"].casefold() == name.casefold()), None)
    if same:
        return {"id": same["id"], "name": same["name"]}
    if (clients_dir() / f"{cid}.json").exists() or not re.search(r"[a-z0-9]", name.lower()):
        # a different client whose name shortens to the same file name must not share its key
        cid = f"{cid[:50]}-{hashlib.sha1(name.casefold().encode(), usedforsecurity=False).hexdigest()[:8]}"
    p = clients_dir() / f"{cid}.json"
    if not p.exists():
        p.write_text(json.dumps({"veil": 1, "name": name, "mapping": pg.empty_mapping()}, indent=1, ensure_ascii=False), encoding="utf-8")
    return {"id": cid, "name": name}


def client_remember(cid: str, mapping: dict) -> None:
    """Adds new stand-ins to the client's key. Existing ones never change."""
    cid = client_slug(cid)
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


def open_bytes(name: str, data: bytes) -> str:
    """Text of a file dropped on the window, which hands over its contents but not where it lives."""
    import tempfile
    with tempfile.TemporaryDirectory() as d:
        p = Path(d) / (re.sub(r'[<>:"/\\|?*]+', " ", Path(name).name) or "dropped.txt")
        p.write_bytes(data)
        return read_any(p)


def ai_link(site: str, text: str, prefill: bool) -> tuple[str, bool]:
    """Address that opens a new chat. Short text with a question goes into the box; longer text is pasted by hand."""
    from urllib.parse import quote
    base = {"chatgpt": "https://chatgpt.com/", "claude": "https://claude.ai/new"}[site]
    q = quote(text)
    if prefill and len(q) <= 6000:
        return f"{base}?q={q}", True
    return base, False
