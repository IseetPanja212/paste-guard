"""Tests for paste_guard.py, including parity with the extension's JavaScript engine."""
import csv
import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))
import paste_guard as pg  # noqa: E402

REPO = HERE.parents[1]

CASES = [
    "Email priya.shah@acmehealth.com or call (617) 555-0142 / +44 20 7946 0958. SSN 123-45-6789. Card 4111 1111 1111 1111. Server 10.24.3.17. Key sk-proj-abcdefghijklmnopqrstuvwx12. Office at 221 Baker Street, Suite 4.",
    "Meeting on 2026-12-14 at 10:30, ticket ABC-1234, invoice 1234567890123 (fails Luhn), version 1.2.3.4, budget $1,250,000, call 555-01.",
    "acme health signed. Project Falcon slips. Zedd is not Zed. ACME HEALTH again.",
    "Tokens: AKIAABCDEFGHIJKLMNOP and ghp_abcdefghijklmnopqrstuvwxyz0123456789 and eyJhbGciOiJIUzI1.eyJzdWIiOiIxMjM0.abcdefghijk",
    "Caf\u00e9 owner Ren\u00e9e at 12 Main St. and r\u00e9n\u00e9e@caf\u00e9.com; 127.0.0.1 is localhost; 0000 0000 0000 0000",
    "Priya Shah from Northwind asked Dev to send the deck.",
    "Login: jsmith / password: Winter2026! (reset it). The password is required. PIN 4821, CVV 123. https://x.io/r?token=abc123def&u=1",
    "SSN is 123 45 6789, DOB 03/14/1986, born on March 3, 1990. Account number: 00452197731, MRN 8841207, passport no. X1234567, policy 2026-12-14.",
    "IBAN GB29 NWBK 6016 1331 9268 19 not GB29 NWBK 6016 1331 9268 18. Call 2015550148. 1600 pennsylvania ave nw, Apt 4B. 3 people on the way, 10 miles down the road.",
    "Send to 41 Harbor Street, Jersey City, NJ 07302 or P.O. Box 221. 2001:0db8:85a3:0000:0000:8a2e:0370:7334. The template says [EMAIL_1]; mine is a@b.com.",
]
TERMS = "Acme Health = CLIENT\nProject Falcon = CODENAME\nZed"
ENTITIES = [{"text": "Priya Shah", "type": "PERSON"}, {"text": "Northwind", "type": "ORG"}, {"text": "Bob", "type": "PERSON"}]


class PasteGuardPython(unittest.TestCase):
    @unittest.skipUnless(shutil.which("node"), "needs Node.js")
    def test_same_results_as_extension(self):
        script = (
            "const fs=require('fs'),vm=require('vm');vm.runInThisContext(fs.readFileSync('extension/lib/detect.js','utf8'));"
            "const [cases,terms,ents]=JSON.parse(fs.readFileSync(0,'utf8'));const PG=globalThis.PasteGuard;"
            "console.log(JSON.stringify(cases.map(t=>{const s=PG.detect(t,{terms:PG.parseTerms(terms),entities:ents});"
            "return {spans:s.map(x=>[x.type,x.value,x.start,x.end]),masked:PG.mask(t,s).text}})))"
        )
        js = json.loads(subprocess.run(["node", "-e", script], cwd=REPO, input=json.dumps([CASES, TERMS, ENTITIES]),
                                       check=True, capture_output=True, text=True, encoding="utf-8").stdout)
        terms = pg.parse_terms(TERMS)
        for case, want in zip(CASES, js):
            with self.subTest(case=case[:40]):
                spans = pg.detect(case, terms, entities=ENTITIES)
                self.assertEqual([[s["type"], s["value"], s["start"], s["end"]] for s in spans], want["spans"])
                self.assertEqual(pg.mask(case, spans)[0], want["masked"])

    def test_mask_and_restore_round_trip(self):
        text = "Acme Health wants priya@acme.com on it. Ask ACME HEALTH again, cc priya@acme.com."
        masked, items, mapping = pg.mask(text, pg.detect(text, pg.parse_terms("Acme Health = CLIENT")))
        self.assertEqual(masked, "[CLIENT_1] wants [EMAIL_1] on it. Ask [CLIENT_1] again, cc [EMAIL_1].")
        self.assertEqual(len(items), 2)
        self.assertEqual(pg.unmask("Write to [CLIENT_1] and [EMAIL 1]. [PERSON_4] stays.", mapping),
                         "Write to Acme Health and priya@acme.com. [PERSON_4] stays.")

    def test_cli_text_and_csv(self):
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "terms.txt").write_text("Acme Health = CLIENT\n")
            (d / "notes.txt").write_text("Acme Health: call 617-555-0142 or email ops@acmehealth.com\n")
            self.assertEqual(pg.main(["mask", str(d / "notes.txt"), "--terms", str(d / "terms.txt")]), 0)
            self.assertEqual((d / "notes.masked.txt").read_text(), "[CLIENT_1]: call [PHONE_1] or email [EMAIL_1]\n")

            # a second file reuses the same map, so the same client keeps the same placeholder
            with (d / "clients.csv").open("w", newline="") as fh:
                csv.writer(fh).writerows([["id", "name", "email", "notes"], ["7", "Acme Health", "ops@acmehealth.com", "new contact a@b.io"], ["8", "Other Co", "x@y.org", ""]])
            self.assertEqual(pg.main(["mask", str(d / "clients.csv"), "--terms", str(d / "terms.txt"), "--columns", "name,email,notes", "--map", str(d / "notes.map.json")]), 0)
            rows = list(csv.reader((d / "clients.masked.csv").read_text().splitlines()))
            self.assertEqual(rows[1], ["7", "[CLIENT_1]", "[EMAIL_1]", "new contact [EMAIL_2]"])
            self.assertEqual(rows[2], ["8", "Other Co", "[EMAIL_3]", ""])
            self.assertEqual(pg.main(["mask", str(d / "clients.csv"), "--columns", "nope"]), 1)

            (d / "reply.txt").write_text("Tell [CLIENT_1] we emailed [EMAIL_3]. [ORG_9] unknown.")
            self.assertEqual(pg.main(["restore", str(d / "reply.txt"), "--map", str(d / "notes.map.json")]), 0)
            self.assertEqual((d / "reply.restored.txt").read_text(), "Tell Acme Health we emailed x@y.org. [ORG_9] unknown.")


if __name__ == "__main__":
    unittest.main()


class App(unittest.TestCase):
    def test_drag_and_drop_flows(self):
        import os
        import app
        os.environ["NO_PAUSE"] = os.environ["NO_OPEN"] = "1"
        with tempfile.TemporaryDirectory() as d:
            d = Path(d)
            (d / "always-hide.txt").write_text("Acme Health = CLIENT\n")
            (d / "notes.txt").write_text("Acme Health: email ops@acmehealth.com\n")
            self.assertEqual(app.main([str(d / "notes.txt")]), 0)
            self.assertEqual((d / "notes.masked.txt").read_text(), "[CLIENT_1]: email [EMAIL_1]\n")
            (d / "reply.txt").write_text("Write to [EMAIL_1] at [CLIENT_1].")
            self.assertEqual(app.main([str(d / "reply.txt"), str(d / "notes.map.json")]), 0)
            self.assertEqual((d / "reply.restored.txt").read_text(), "Write to ops@acmehealth.com at Acme Health.")
