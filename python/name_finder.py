"""Finds people and organizations in text without any AI model or internet connection.

Uses name lists plus the words around a name ("Dr.", "Hi", "From:", "LLC"). It returns two things:
spans it is sure enough about to hide, and a short list of phrases a person should look at.
"""
from __future__ import annotations

import re

from name_data import FIRST, LAST, TOP_LAST, WORDY

WORD = r"[^\W\d_]+(?:['\u2019-][^\W\d_]+)*"
TOKEN = re.compile(WORD)
PARTICLES = {"de", "da", "dos", "del", "della", "di", "du", "la", "le", "van", "von", "der", "den", "bin", "ibn", "al", "el", "ter"}
TITLE = r"(?:Dr|Mr|Mrs|Ms|Mx|Miss|Prof|Professor|Judge|Rev|Sir|Officer|Nurse|Coach|Attorney)\.?"
CAPS = rf"[A-Z\u00c0-\u00de][^\W\d_]*(?:['\u2019-][^\W\d_]+)*"
TITLED = re.compile(rf"\b{TITLE}[ ]({CAPS}(?:[ ](?:[A-Z]\.[ ])?{CAPS}){{0,2}})")
GREETING = re.compile(rf"(?mi)^[ \t>]*(?:hi|hello|hey|dear|good morning|good afternoon|thanks|thank you)[ ,]+(?-i:({CAPS}(?:[ ]{CAPS})?))[ ]*(?=[,!:.\n]|$|-|\u2013)")
SIGNOFF = re.compile(rf"(?mi)^[ \t]*(?:thanks|many thanks|thank you|regards|best regards|kind regards|warm regards|best|best wishes|cheers|sincerely|yours sincerely|respectfully)[,.!]?[ \t]*\r?\n+[ \t]*(?-i:({CAPS}(?:[ ](?:[A-Z]\.[ ])?{CAPS}){{0,2}}))[ \t]*(?=\r?\n|$)")
LABELLED = re.compile(r"(?mi)^[ \t*-]*(?:from|to|cc|bcc|attendees|participants|present|in attendance|absent|apologies|name|full name|contact|contact person|owner|assigned to|assignee|"
                      r"prepared by|reported by|requested by|approved by|interviewer|candidate|patient|employee|manager|sponsor|author)[ \t]*:[ \t]*(.+)$")
ORG_END = (r"(?:Inc|LLC|L\.L\.C|Ltd|Limited|Corp|Corporation|GmbH|PLC|LLP|Pty|Group|Holdings|Partners|Associates|Bank|Hospital|Clinic|University|College|Foundation|"
           r"Institute|Insurance|Industries|Technologies|Solutions|Consulting|Logistics|Pharmaceuticals|Laboratories|Enterprises|Ventures|Capital|Credit Union)")
ORG = re.compile(rf"\b((?:(?!The\b){CAPS}|[A-Z0-9]{{2,}})(?:[ ](?:&|and|of|{CAPS}|[A-Z0-9]{{2,}})){{0,4}}?,?[ ]{ORG_END}(?:[ ]{ORG_END})*)\b\.?")
# capitalized words that open sentences or name ordinary things, so they aren't names of people
COMMON = set("""the a an and or but if so as at by for from in into of on onto to with without we you he she they it this that these those our your his her their its my i
is are was were be been has have had do does did will would can could should may might must not no yes please thanks thank hi hello hey dear regards best sincerely cheers
monday tuesday wednesday thursday friday saturday sunday january february march april june july august september october november december today tomorrow yesterday
meeting notes agenda next steps action actions items item risk risks issue issues decision decisions project team client customer vendor manager director finance legal sales marketing
operations support email phone call invoice contract budget report review update status weekly monthly kickoff everyone someone nobody who what when where why how there here then also after before
during since until once all any each every some more most new old first last second north south east west street avenue road suite unit floor room box city state county united states america
american english french spanish german chinese indian british microsoft google excel word outlook teams zoom slack jira asana chatgpt claude windows apple amazon linkedin github
""".split())
COMMON |= set("""chief executive officer president vice senior junior lead head business analyst data engineer developer architect consultant coordinator administrator assistant associate
requirements requirement phase agile scrum sprint statement work scope change request document documents documentation plan planning schedule milestone stage gate steering committee board
donor crm erp api app apps application platform software hardware server servers network cloud database web site website page pages portal dashboard file files folder folders table tables
quality assurance testing test tests user users acceptance training security compliance policy policies procedure process processes governance standard standards framework manifesto
human resources information technology customer success product products engineering design research development strategy analytics accounting procurement purchase order orders payment payments
subject date time total amount number section article clause exhibit appendix schedule attachment figure chart version draft final internal confidential public private general
power tableau python java javascript html css sql github linux android iphone internet english math science history school college university hospital
new york jersey angeles francisco diego vegas chicago seattle atlanta philadelphia london paris europe asia africa africa canada mexico california texas florida
christmas thanksgiving easter halloween statement notice notices sincerely yours attached please""".split())
PLACE_BEFORE = {"los", "las", "san", "santa", "new", "fort", "port", "saint", "st", "mount", "lake", "el", "north", "south", "east", "west", "cape", "palo", "santo", "sao"}
# after a word like Mark or Will, these show it was a verb and not a person
VERBISH = {"it", "its", "the", "this", "that", "these", "those", "as", "all", "you", "we", "they", "be", "i", "he", "she", "a", "an", "your", "our", "my", "any", "there", "not", "each"}
GENERIC_ORG = set("""the north south east west northern southern eastern western new old first second united national american global international general central city state county
health medical dental care bank capital group home house project program company client services service systems data digital design smart green blue red black white golden royal royal modern
advanced premier pacific atlantic university college hospital institute department office school church community family""".split())


def _cap(w: str) -> bool:
    return w[:1].isupper()


def _low(w: str) -> str:
    return w.lower().replace("\u2019", "'")


def _is_first(w: str) -> bool:
    return _low(w) in FIRST


def _is_last(w: str) -> bool:
    lw = _low(w)
    return lw in LAST or bool(re.match(r"(?:o'|mc|mac)[a-z]{3,}$", lw)) or ("-" in lw and any(p in LAST for p in lw.split("-")))


def _trim(m_start: int, value: str) -> tuple[int, str]:
    v = re.sub(r"['\u2019]s$", "", value)
    return m_start, v


def _verbish(text: str, end: int) -> bool:
    m = re.match(r"[ \t]+([^\W\d_]+)", text[end:end + 20])
    return bool(m) and m.group(1) in VERBISH


def find(text: str, taken: list[tuple[int, int]] | None = None) -> dict:
    """Returns {"spans": [...], "maybe": [...]}. taken holds stretches something else already covers."""
    covered = bytearray(len(text))  # one byte per character, so long documents stay quick
    for x, y in taken or []:
        covered[x:y] = b"\1" * (y - x)
    found: list[dict] = []

    def free(a: int, b: int) -> bool:
        return not any(covered[a:b])

    def add(a: int, value: str, typ: str) -> None:
        a, value = _trim(a, value)
        b = a + len(value)
        if len(value) > 1 and free(a, b):
            covered[a:b] = b"\1" * (b - a)
            found.append({"start": a, "end": b, "type": typ, "value": value})

    def people_in(a: int, chunk: str) -> None:
        """Comma-separated names after a label such as Attendees:"""
        for part in re.finditer(r"[^,;&/()<>\[\]|]+", chunk):
            m = re.match(rf"[ ]*(?:and[ ])?({CAPS}(?:[ ](?:[A-Z]\.[ ])?{CAPS}){{0,2}})[ ]*$", part.group(0))
            if m:
                ws = m.group(1).split()
                if any(_low(w) in COMMON for w in ws) or m.group(1).isupper() and len(ws) == 1:
                    continue
                if any(_is_first(w) or _is_last(w) for w in ws):
                    add(a + part.start() + m.start(1), m.group(1), "PERSON")

    for m in ORG.finditer(text):
        if _low(m.group(1).split()[0]) not in COMMON - {"first", "united", "north", "south", "east", "west", "american", "new"}:
            add(m.start(1), m.group(1), "ORG")
    for m in TITLED.finditer(text):
        ws = m.group(1).split()
        while len(ws) > 1 and _low(ws[-1]) in COMMON:
            ws.pop()
        if _low(ws[0]) not in COMMON:
            add(m.start(1), " ".join(ws), "PERSON")
    for rx in (SIGNOFF, GREETING):
        for m in rx.finditer(text):
            if not any(_low(w) in COMMON for w in m.group(1).split()):
                add(m.start(1), m.group(1), "PERSON")
    for m in LABELLED.finditer(text):
        people_in(m.start(1), m.group(1))

    toks = [(m.start(), m.group(0)) for m in TOKEN.finditer(text)]
    i = 0
    while i < len(toks):
        a, w = toks[i]
        w0 = re.sub(r"['\u2019]s$", "", w)
        after_place = i > 0 and _low(toks[i - 1][1]) in PLACE_BEFORE and _cap(toks[i - 1][1]) and a - toks[i - 1][0] - len(toks[i - 1][1]) == 1
        # "Will Smith" and "April Jones" are people even though Will and April are everyday words
        pair = _low(w0) in ("will", "april", "june", "may") and i + 1 < len(toks) and _cap(toks[i + 1][1]) and _low(toks[i + 1][1]) in TOP_LAST
        if not _cap(w0) or not _is_first(w0) or (_low(w0) in COMMON and not pair) or len(w0) < 3 or after_place:
            i += 1
            continue
        # walk right over an initial, particles and a surname
        j, end = i, a + len(w0)
        surname = None
        k = i + 1
        while k < len(toks) and k <= i + 4:
            b, x = toks[k]
            gap = text[end:b] if surname is None else text[toks[k - 1][0] + len(toks[k - 1][1]):b]
            initial = len(toks[k - 1][1]) == 1 and k - 1 > i
            if not re.fullmatch(r"\.?[ \t]" if initial else r"[ \t]", gap):
                break
            x0 = re.sub(r"['\u2019]s$", "", x)
            if len(x) == 1 and x.isupper():
                end = b + len(x)
            elif _low(x) in PARTICLES and k + 1 < len(toks) and (_cap(toks[k + 1][1]) or _low(toks[k + 1][1]) in PARTICLES):
                end = b + len(x)
            elif _cap(x0) and _low(x0) not in COMMON and (_is_last(x0) or _is_first(x0) or (_low(w0) not in WORDY and not x0.isupper())):
                surname, j, end = x0, k, b + len(x0)
                if x0 != x or k + 1 >= len(toks) or not (_is_last(toks[k + 1][1]) or _is_first(toks[k + 1][1])) or not _cap(toks[k + 1][1]) or _low(toks[k + 1][1]) in COMMON:
                    break
            else:
                break
            k += 1
        shout = w0.isupper() and len(w0) > 1
        if surname and (_low(w0) not in WORDY or _low(surname) not in WORDY or _low(surname) in TOP_LAST) and (not shout or surname.isupper()):
            if i > 0:  # family name first, as in "Nguyen Van Minh"
                b, x = toks[i - 1]
                if _cap(x) and _low(x) in LAST and _low(x) not in WORDY and _low(x) not in COMMON and text[b + len(x):a] == " " and free(b, a):
                    a = b
            add(a, text[a:end], "PERSON")
            i = j + 1
            continue
        if not surname and _low(w0) not in WORDY and not shout:
            add(a, w0, "PERSON")
        i += 1

    # a first name no list has, in front of a surname that is only ever a surname ("Kavita Raman")
    for m in re.finditer(rf"(?<![^\W_])({CAPS})[ ]({CAPS})(?![^\W_])", text):
        w1, w2 = m.group(1), re.sub(r"['\u2019]s$", "", m.group(2))
        if (_low(w1) not in COMMON and _low(w1) not in WORDY and len(w1) > 2 and not w2.isupper() and _low(w2) in LAST and _low(w2) not in WORDY
                and _low(w2) not in COMMON and _low(w1) not in PLACE_BEFORE):
            add(m.start(1), f"{w1} {w2}", "PERSON")

    # a name that is also a word ("Dev", "Mark") counts everywhere once something else shows it's a person
    for f in [f for f in found if f["type"] == "PERSON" and " " not in f["value"] and _low(f["value"]) in WORDY]:
        for m in re.finditer(rf"(?<![^\W_]){re.escape(f['value'])}(?![^\W_])", text):
            if not _verbish(text, m.end()):
                add(m.start(), m.group(0), "PERSON")

    # things worth a look: capitalized phrases in the middle of a sentence that nothing covers
    maybe: list[str] = []
    seen = {_low(f["value"]) for f in found}
    for m in re.finditer(rf"(?<=[a-z,;:)][ ])({CAPS}(?:[ ]{CAPS}){{0,3}})", text):
        v = re.sub(r"['\u2019]s$", "", m.group(1))
        ws = v.split()
        while ws and _low(ws[0]) in COMMON:
            ws.pop(0)
        while ws and _low(ws[-1]) in COMMON:
            ws.pop()
        v = " ".join(ws)
        a = text.find(v, m.start()) if v else -1
        if not v or not free(a, a + len(v)) or _low(v) in seen:
            continue
        if len(ws) > 1 and not v.isupper() or (len(ws) == 1 and _low(v) in FIRST and _low(v) in WORDY):
            seen.add(_low(v))
            maybe.append(v)
    return {"spans": found, "maybe": maybe[:12]}


# ---------- "Dana" after "Dana Whitfield", "Northwind" after "Northwind Health"
def aliases(text: str, full: list[tuple[str, str]], taken: list[tuple[int, int]]) -> list[dict]:
    """Short forms of names already hidden, as spans that point back to the full name.

    full is a list of (type, full value). A short form shared by two people is left to its own stand-in."""
    parts: dict[str, set[tuple[str, str, str]]] = {}
    for typ, value in full:
        ws = [w for w in TOKEN.findall(value) if len(w) > 2 and _low(w) not in PARTICLES]
        if len(ws) < 2:
            continue
        if typ == "PERSON":
            pairs = [(ws[0], "FIRST"), (ws[-1], "LAST")]
        else:
            good = [w for w in ws if _low(w) not in GENERIC_ORG and _low(w) not in COMMON and len(w) > 3 and _cap(w)
                    and not re.fullmatch(ORG_END, w)]
            pairs = [(good[0], "SHORT")] if good else []
        for w, suffix in pairs:
            parts.setdefault(w, set()).add((typ, value.lower(), suffix))
    out, covered = [], bytearray(len(text))
    for x, y in taken:
        covered[x:y] = b"\1" * (y - x)
    for w, owners in parts.items():
        if len({(t, v) for t, v, _ in owners}) > 1:
            continue
        typ, value, suffix = next(iter(owners))
        for m in re.finditer(rf"(?<![^\W_]){re.escape(w)}(?![^\W_])", text):
            if _low(w) in WORDY and _verbish(text, m.end()):
                continue
            if not any(covered[m.start():m.end()]):
                covered[m.start():m.end()] = b"\1" * len(w)
                out.append({"start": m.start(), "end": m.end(), "type": typ, "value": m.group(0), "of": value, "suffix": suffix})
    return out
