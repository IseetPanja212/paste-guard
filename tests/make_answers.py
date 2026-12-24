"""Writes what the Windows app's Python hides in a set of texts, for tests/engine.test.js to compare the online version with."""
import json, os, sys, tempfile
from pathlib import Path
os.environ["APPDATA"] = os.environ["VEIL_OUT"] = tempfile.mkdtemp()
ROOT = Path(__file__).resolve().parent.parent
sys.path[:0] = [str(ROOT / "desktop"), str(ROOT / "desktop/tests")]
import core, test_desktop as t  # noqa: E401,E402
P = t.PEOPLE
TEXTS = [(core.SAMPLE_TEXT, core.SAMPLE_TERMS)] + [(x, "") for x in [
    "\n".join(f"In the review, {n} asked for a new date and the team agreed." for n in P),
    "\n".join(f"{n.split()[0]} emailed {n}'s manager. {n.split()[-1]} replied; Mark it done." for n in P),
    "Attendees: " + ", ".join(P[:9]) + " and Omar Farouk\nFrom: Kavita Raman\nTo: DEV, Dr. Lee\nOwner: Mark\n\nMark will call. Mark said yes. Mark the date.",
    "Hi Priya,\n\nThe Harborview Yards site is late. Ask Dr. Elena Rossi or Prof. J. Smith at Acme Widgets, Inc. and First National Bank. Nguyen Van Minh joins from São Paulo.\n\nBest regards,\nTom Baker",
    "The Project Manager and Business Analyst follow the Agile Manifesto in Jersey City. Mark it done by Friday. We hope May works. Will the vendor reply? Will Smith did. April Jones too. New York, not Los Angeles.",
    "Dana Whitfield met Dana Perez. Dana agreed. Whitfield left. Northbridge Capital Partners LLC paid; Northbridge is happy. CARLOS MENDEZ signed.",
    "password: Winter2026! MRN 8841207, DOB 03/14/1986, SSN 123 45 6789. The password is required. Card 4111 1111 1111 1111. GB82 WEST 1234 5698 7654 32. 10.24.3.17. PO Box 12",
    "The template says [EMAIL_1]. Mine is a@b.com. José García-López’s note: Müller & Söhne GmbH, Seán O’Connor, Anne-Marie Dubois-Laurent, Lars van der Berg.",
    (ROOT / "README.md").read_text(encoding="utf-8")]]
client = core.hide("Dana Whitfield of Northwind Health, dana@x.org", "Northwind Health = CLIENT")["mapping"]
REPLIES = ["**PERSON_1** and [Person_1], \\[PERSON\\_1\\], [PERSON 1], [PERSON_1_FIRST], [CLIENT_1_SHORT], [PERSON_9]? Sprint_1 and v_2 stay. x@PERSON_1"]
out = {"hide": [{"text": x, "terms": y, "keep": k, "client": c, "want": core.hide(x, y, k, c)} for x, y in TEXTS for k, c in (([], None), (["Dana Whitfield", "Mark"], client))],
       "restore": [{"text": r, "mapping": client, "want": core.restore(r, client), "known": core.stand_ins(r, client), "any": core.stand_ins(r)} for r in REPLIES]}
(ROOT / "tests/fixtures").mkdir(exist_ok=True)
(ROOT / "tests/fixtures/app-answers.json").write_text(json.dumps(out, ensure_ascii=False), encoding="utf-8")
