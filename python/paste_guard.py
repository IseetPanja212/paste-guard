#!/usr/bin/env python3
"""Scrub files before you share them with an AI tool, then put the real values back.
Same rules and placeholders as the Veil extension (extension/lib/detect.js).

    python paste_guard.py mask notes.txt --terms terms.txt           -> notes.masked.txt + notes.map.json
    python paste_guard.py mask clients.csv --columns name,email,notes -> clients.masked.csv + clients.map.json
    python paste_guard.py restore ai-reply.txt --map notes.map.json   -> ai-reply.restored.txt

terms.txt holds your always-hide list, one per line, e.g. "Acme Health = CLIENT".
Standard library only. Python 3.10+.
"""
from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path


def _luhn(digits: str) -> bool:
    total, alt = 0, False
    for ch in reversed(digits):
        n = int(ch)
        if alt:
            n = n * 2 - 9 if n * 2 > 9 else n * 2
        total += n
        alt = not alt
    return total % 10 == 0


def _iban(value: str) -> bool:
    """The check digits every IBAN carries."""
    v = re.sub(r"\s", "", value)
    return 15 <= len(v) <= 34 and int("".join(str(int(c, 36)) for c in v[4:] + v[:4])) % 97 == 1


A = re.ASCII
RULES = [
    ("SECRET", "API key or token", re.compile(r"\b(?:sk-(?:proj-|ant-)?[A-Za-z0-9_-]{20,}|AKIA[0-9A-Z]{16}|gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,}|xox[abprs]-[A-Za-z0-9-]{10,}|AIza[0-9A-Za-z_-]{35}|eyJ[A-Za-z0-9_-]{8,}\.eyJ[A-Za-z0-9_-]{8,}\.[A-Za-z0-9_-]{8,})", A), None),
    ("EMAIL", "Email address", re.compile(r"\b[A-Za-z0-9._%+-]{1,256}@[A-Za-z0-9.-]{1,255}\.[A-Za-z]{2,}\b", A), None),
    ("SSN", "Social Security number", re.compile(r"\b(?!000|666|9\d\d)\d{3}-(?!00)\d{2}-(?!0000)\d{4}\b", A), None),
    ("CARD", "Payment card number", re.compile(r"\b\d(?:[ -]?\d){12,18}\b", A),
     lambda m: _luhn(re.sub(r"\D", "", m)) and not re.fullmatch(r"(\d)\1+", re.sub(r"\D", "", m))),
    ("PHONE", "Phone number", re.compile(r"(?<![\w-])(?:\+\d{1,3}[\s.-]?)?(?:\(\d{3}\)\s?|\d{3}[\s.-])\d{3}[\s.-]\d{4}(?![\w-])", A), None),
    ("PHONE", "Phone number", re.compile(r"(?<![\w])\+\d{1,3}(?:[\s.-]?\d{2,4}){3,5}(?![\w])", A), None),
    ("IP", "IP address", re.compile(r"\b(?:(?:25[0-5]|2[0-4]\d|1?\d?\d)\.){3}(?:25[0-5]|2[0-4]\d|1?\d?\d)\b", A),
     lambda m: m not in ("0.0.0.0", "127.0.0.1")),
    ("ADDRESS", "Street address", re.compile(r"\b\d{1,5}\s+(?:[A-Z][A-Za-z]+\s){1,3}(?:Street|St|Avenue|Ave|Road|Rd|Boulevard|Blvd|Lane|Ln|Drive|Dr|Court|Ct|Way|Place|Pl|Terrace|Parkway|Pkwy)\b\.?(?:\s(?:NW|NE|SW|SE|N|S|E|W)\b)?(?:,?\s(?:Apt|Suite|Ste|Unit|#)\.?\s?[\w-]+)?(?:,\s[A-Z][A-Za-z .]{2,25},\s[A-Z]{2}\s\d{5}(?:-\d{4})?)?", A), None),
    ("ADDRESS", "Street address", re.compile(r"\b\d{1,5}\s+(?:(?!(?:the|a|an|of|to|on|in|at|and|or|people|days|weeks|miles|steps|from|down|up)\b)[a-z]{2,}\s){1,3}(?:street|st|avenue|ave|blvd|boulevard|rd)\b\.?(?=\s*(?:,|\n|$|(?:nw|ne|sw|se)\b))(?:\s(?:nw|ne|sw|se)\b)?(?:,?\s(?:apt|suite|ste|unit|#)\.?\s?[\w-]+)?(?:,\s[a-z][a-z .]{2,25},\s[a-z]{2}\s\d{5}(?:-\d{4})?)?", A | re.I), None),
    ("ADDRESS", "Street address", re.compile(r"\bP\.?\s?O\.?\s?Box\s+\d+\b", A | re.I), None),
    # values that follow a label
    ("SECRET", "Password or code", re.compile(r"\b(?:password|passcode|passwd|pwd|passphrase|pin|pin code|api[ _-]?key|client[ _-]?secret|secret[ _-]?key|access[ _-]?token|cvv2?|cvc)\s*(?:(?:[:=]|\bis\b)\s*)?[\"']?([^\s\"',;]{2,}[^\s\"',;.)])", A | re.I),
     lambda m: bool(re.search(r"\d|[^A-Za-z0-9.()/-]", m, A))),
    ("SECRET", "Password or code", re.compile(r"[?&](?:token|key|sig|signature|code|auth|access_token|api_key|password|secret)=([^\s&#\"']{6,})", A | re.I), None),
    ("SSN", "Social Security number", re.compile(r"\b(?:ssn|social security)[^\d\n]{0,20}(\d{3}[ -]?\d{2}[ -]?\d{4})\b", A | re.I), None),
    ("DOB", "Date of birth", re.compile(r"\b(?:dob|d\.o\.b\.|date of birth|birth ?date|birthday|born)\s*(?:(?:is|on|:)\s*)?(\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}|(?:\d{1,2}\s)?(?:jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*\.?\s\d{1,2}?(?:,?\s?\d{4})?)", A | re.I), None),
    ("IBAN", "Bank account (IBAN)", re.compile(r"\b[A-Z]{2}\d{2}(?:\s?[A-Z0-9]{4}){2,7}(?:\s?[A-Z0-9]{1,3})?\b", A), lambda m: _iban(m)),
    ("ID", "Account or ID number", re.compile(r"\b(?:account|acct|routing|member|membership|policy|passport|licen[cs]e|claim|employee|patient|customer|subscriber|medical record|mrn|tax id|ein|tin|itin)\b\.?(?:\s*(?:number|no|num|id))?\.?\s*(?:(?:#|:|=|is)\s*)?#?((?=[A-Z0-9-]*\d{4})[A-Z]{0,4}\d[A-Z0-9-]{3,})\b", A | re.I),
     lambda m: not re.fullmatch(r"(?:19|20)\d\d(?:-\d\d){0,2}", m)),
    ("PHONE", "Phone number", re.compile(r"(?<![\w.-])(?:\+?1)?[2-9]\d{2}[2-9]\d{6}(?![\w-])", A), None),
    ("IP", "IP address", re.compile(r"(?<![\w:])(?:[0-9a-fA-F]{1,4}:){7}[0-9a-fA-F]{1,4}(?![\w:])", A), None),
]
LABELS = {t: label for t, label, _, _ in RULES} | {"PERSON": "Person", "ORG": "Organization", "TERM": "Your term"}
# [PERSON_1], [PERSON 1] and the short forms [PERSON_1_FIRST], [PERSON_1_LAST], [CLIENT_1_SHORT]
PH_RE = re.compile(r"\[\s*([A-Z][A-Z0-9_]*?)[_ ](\d+)(?:[_ ](FIRST|LAST|SHORT))?\s*\]")


def placeholder(m: re.Match) -> str:
    """The form keys use for a stand-in found by PH_RE."""
    return f"[{m.group(1)}_{m.group(2)}{'_' + m.group(3) if m.group(3) else ''}]"


def _norm_key(s: str) -> str:
    return re.sub(r"\s+", " ", s.strip()).lower()


def parse_terms(text: str) -> list[dict]:
    out = []
    for line in (text or "").splitlines():
        line = line.strip()
        if not line or line.startswith("#"):
            continue
        m = re.match(r"^(.+?)\s*=\s*([A-Za-z][A-Za-z0-9 ]{0,20})$", line)
        term = (m.group(1) if m else line).strip()
        label = re.sub(r"\s+", "_", (m.group(2) if m else "TERM").strip().upper())
        if len(term) >= 2:
            out.append({"term": term, "label": label})
    return out


def _word_re(term: str) -> re.Pattern:
    # letters and digits on either side mean it's part of a longer word
    return re.compile(rf"(?<![^\W_]){re.escape(term)}(?![^\W_])", re.I)


def detect(text: str, terms: list[dict] | None = None, ignore: list[str] | None = None,
           rules: set[str] | None = None, entities: list[dict] | None = None) -> list[dict]:
    found = []
    for t in terms or []:
        for m in _word_re(t["term"]).finditer(text):
            found.append({"start": m.start(), "end": m.end(), "type": t["label"], "value": m.group(0), "source": "term", "rank": 0})
    for typ, _, rx, check in RULES:
        if rules is not None and typ not in rules:
            continue
        g = 1 if rx.groups else 0  # rules with a label hide only the value after it
        for m in rx.finditer(text):
            if check and not check(m.group(g)):
                continue
            found.append({"start": m.start(g), "end": m.end(g), "type": typ, "value": m.group(g), "source": "rule", "rank": 1})
    for e in entities or []:
        v, typ = str(e.get("text", "")).strip(), str(e.get("type", "")).upper()
        if len(v) < 2 or typ not in ("PERSON", "ORG"):
            continue
        for m in _word_re(v).finditer(text):
            found.append({"start": m.start(), "end": m.end(), "type": typ, "value": m.group(0), "source": "model", "rank": 2})

    skip = {_norm_key(s) for s in ignore or []}
    kept: list[dict] = []
    covered = bytearray(len(text))
    for f in sorted((f for f in found if _norm_key(f["value"]) not in skip),
                    key=lambda f: (f["rank"], -(f["end"] - f["start"]), f["start"])):
        if not any(covered[f["start"]:f["end"]]):
            covered[f["start"]:f["end"]] = b"\1" * (f["end"] - f["start"])
            kept.append(f)
    return sorted(kept, key=lambda f: f["start"])


def empty_mapping() -> dict:
    return {"byValue": {}, "byPlaceholder": {}, "counters": {}}


def _new_placeholder(mapping: dict, typ: str, value: str, text: str) -> str:
    n = mapping["counters"].get(typ, 0) + 1
    while f"[{typ}_{n}]" in text:  # the text already contains this stand-in, so don't reuse it
        n += 1
    mapping["counters"][typ] = n
    ph = f"[{typ}_{n}]"
    mapping["byValue"][typ + "|" + _norm_key(value)] = ph
    mapping["byPlaceholder"][ph] = value
    return ph


def mask(text: str, spans: list[dict], mapping: dict | None = None) -> tuple[str, list[dict], dict]:
    """Swaps each span for its stand-in. A span with "of" and "suffix" is a short form of a name already hidden.

    Adds "ph" to every span, so callers can show which stand-in went where."""
    mapping = mapping if mapping is not None else empty_mapping()
    out, pos, items, listed = [], 0, [], set()
    for s in sorted(spans, key=lambda s: bool(s.get("of"))):  # full names first, so short forms can point at them
        if s.get("of"):
            base = mapping["byValue"].get(s["type"] + "|" + _norm_key(s["of"])) or _new_placeholder(mapping, s["type"], s["of"], text)
            s["ph"] = f"{base[:-1]}_{s['suffix']}]"
            mapping["byPlaceholder"].setdefault(s["ph"], s["value"])
    for s in spans:
        if not s.get("of"):
            s["ph"] = mapping["byValue"].get(s["type"] + "|" + _norm_key(s["value"])) or _new_placeholder(mapping, s["type"], s["value"], text)
        out.append(text[pos:s["start"]] + s["ph"])
        pos = s["end"]
        if s["ph"] not in listed:
            listed.add(s["ph"])
            items.append({"placeholder": s["ph"], "value": s["value"], "type": s["type"]})
    return "".join(out) + text[pos:], items, mapping


def unmask(text: str, mapping: dict | None) -> str:
    if not mapping:
        return text
    return PH_RE.sub(lambda m: mapping["byPlaceholder"].get(placeholder(m), m.group(0)), text)


def hide_names(text: str, spans: list[dict], ignore: list[str] | None = None, mapping: dict | None = None) -> tuple[list[dict], list[str]]:
    """Adds people and organizations to the spans detect() found, plus short forms of every name.

    Also returns phrases that might be private, for a person to look at."""
    import name_finder
    skip = {_norm_key(x) for x in ignore or []}
    taken = [(s["start"], s["end"]) for s in spans]
    r = name_finder.find(text, taken)
    new = [dict(s, source="names", rank=2) for s in r["spans"] if _norm_key(s["value"]) not in skip]
    spans = spans + new
    kinds = set(LABELS) - {"PERSON", "ORG", "TERM"}
    full = [(s["type"], s["value"]) for s in spans if s["type"] not in kinds]
    for key in (mapping or {}).get("byValue", {}):  # people this client's key already knows
        typ, value = key.split("|", 1)
        if typ not in kinds:
            full.append((typ, mapping["byPlaceholder"].get(mapping["byValue"][key], value)))
    # a lone "Dana" that name_finder.find() took as its own person becomes a short form when we know the full name
    lone = [s for s in new if s["type"] == "PERSON" and " " not in s["value"]]
    others = [s for s in spans if s not in lone]
    short = name_finder.aliases(text, list(dict.fromkeys((t, v) for t, v in full if " " in v)), [(s["start"], s["end"]) for s in others])
    short = [dict(s, source="names", rank=2) for s in short if _norm_key(s["value"]) not in skip]
    covered = {(s["start"], s["end"]) for s in short}
    lone = [s for s in lone if (s["start"], s["end"]) not in covered]
    spans = sorted(others + short + lone, key=lambda s: s["start"])
    return spans, [m for m in r["maybe"] if _norm_key(m) not in skip]


# ---------- command line ----------
def _out_path(src: Path, suffix: str, given: Path | None) -> Path:
    return given or src.with_name(f"{src.stem}.{suffix}{src.suffix}")


def cmd_mask(args) -> int:
    terms = parse_terms(args.terms.read_text(encoding="utf-8")) if args.terms else []
    ignore = args.ignore.read_text(encoding="utf-8").splitlines() if args.ignore else []
    mapping = json.loads(args.map.read_text(encoding="utf-8")) if args.map and args.map.exists() else empty_mapping()
    total = []

    def spans_for(t: str) -> list[dict]:
        spans = detect(t, terms, ignore)
        return hide_names(t, spans, ignore, mapping)[0] if args.names else spans

    src: Path = args.file
    out = _out_path(src, "masked", args.out)

    if src.suffix.lower() == ".csv":
        with src.open(newline="", encoding="utf-8-sig") as fh:
            rows = list(csv.reader(fh))
        if not rows:
            print("The CSV is empty.", file=sys.stderr)
            return 1
        header = rows[0]
        wanted = [c.strip() for c in args.columns.split(",")] if args.columns else header
        missing = [c for c in wanted if c not in header]
        if missing:
            print(f"Column(s) not found: {', '.join(missing)}. Columns are: {', '.join(header)}", file=sys.stderr)
            return 1
        idx = [header.index(c) for c in wanted]
        for row in rows[1:]:
            for i in idx:
                if i < len(row) and row[i]:
                    row[i], items, mapping = mask(row[i], spans_for(row[i]), mapping)
                    total += items
        with out.open("w", newline="", encoding="utf-8") as fh:
            csv.writer(fh).writerows(rows)
    else:
        text = src.read_text(encoding="utf-8", errors="replace")
        masked, total, mapping = mask(text, spans_for(text), mapping)
        out.write_text(masked, encoding="utf-8")

    map_path = args.map or src.with_name(f"{src.stem}.map.json")
    map_path.write_text(json.dumps(mapping, indent=2, ensure_ascii=False), encoding="utf-8")
    counts: dict[str, int] = {}
    for i in {i["placeholder"]: i for i in total}.values():
        counts[i["type"]] = counts.get(i["type"], 0) + 1
    print(f"Masked {sum(counts.values())} distinct value(s): " + (", ".join(f"{n} {LABELS.get(t, t).lower()}" for t, n in counts.items()) or "nothing found"))
    print(f"Wrote {out}\nPlaceholder map: {map_path} (keep this private, it holds the real values)")
    return 0


def cmd_restore(args) -> int:
    mapping = json.loads(args.map.read_text(encoding="utf-8"))
    text = args.file.read_text(encoding="utf-8", errors="replace")
    restored = unmask(text, mapping)
    out = _out_path(args.file, "restored", args.out)
    out.write_text(restored, encoding="utf-8")
    left = sorted(set(PH_RE.findall(restored)))
    print(f"Wrote {out}" + (f". {len(left)} placeholder(s) weren't in the map." if left else ""))
    return 0


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Hide sensitive values in a file before sharing it with an AI tool, and restore them after.")
    sub = ap.add_subparsers(dest="cmd", required=True)
    m = sub.add_parser("mask", help="replace sensitive values with placeholders")
    m.add_argument("file", type=Path)
    m.add_argument("--terms", type=Path, help="always-hide list, one per line ('Acme Health = CLIENT')")
    m.add_argument("--ignore", type=Path, help="values to never hide, one per line")
    m.add_argument("--columns", help="CSV only: comma-separated columns to scrub (default: all)")
    m.add_argument("--map", type=Path, help="placeholder map to write, or to reuse so placeholders stay the same across files")
    m.add_argument("--names", action="store_true", help="also find names of people and organizations, using the built-in name lists")
    m.add_argument("--out", type=Path)
    r = sub.add_parser("restore", help="put real values back into text that has placeholders")
    r.add_argument("file", type=Path)
    r.add_argument("--map", type=Path, required=True)
    r.add_argument("--out", type=Path)
    args = ap.parse_args(argv)
    return cmd_mask(args) if args.cmd == "mask" else cmd_restore(args)


if __name__ == "__main__":
    raise SystemExit(main())
