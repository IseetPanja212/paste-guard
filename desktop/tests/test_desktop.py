"""Veil window engine: reading files, hiding, keeping one visible, saving and putting details back."""
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(HERE))
os.environ["APPDATA"] = tempfile.mkdtemp()
os.environ["VEIL_OUT"] = tempfile.mkdtemp()

import core  # noqa: E402
import app  # noqa: E402

DOCX_XML = ('<?xml version="1.0"?><w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"><w:body>'
            '<w:p><w:r><w:t>Call Ana at ana@acme.org</w:t></w:r></w:p><w:p><w:r><w:t xml:space="preserve">Ship to </w:t></w:r><w:r><w:t>12 Oak Street</w:t></w:r></w:p>'
            '</w:body></w:document>')


class Desktop(unittest.TestCase):
    def test_sample_round_trip(self):
        api = app.Api()
        r = api.open_sample()
        self.assertEqual(r["total"], 10)
        self.assertNotIn("mapping", r, "real values must not be sent to the page in the mapping")
        for v in ("Northwind", "Dana", "555-0148", "sk-test"):
            self.assertNotIn(v, r["safe"])
        saved = api.save_safe()
        self.assertTrue(Path(saved["safe"]).exists() and Path(saved["key"]).exists())
        back = api.restore("[PERSON_1] at [CLIENT_1], see [EMAIL_7].", saved["key"])
        self.assertEqual(back["text"], "Dana Whitfield at Northwind Health, see [EMAIL_7].")
        self.assertEqual(back["missing"], ["[EMAIL_7]"])
        self.assertEqual(core.keys_list()[0]["count"], 7)

    def test_keep_visible(self):
        api = app.Api()
        api.open_sample()
        r = api.keep_visible("Project Falcon")
        self.assertIn("Project Falcon", r["safe"])
        self.assertEqual(r["total"], 8)
        self.assertEqual(api.hide_again("Project Falcon")["total"], 10)

    def test_docx_and_errors(self):
        d = Path(tempfile.mkdtemp())
        doc = d / "letter.docx"
        with zipfile.ZipFile(doc, "w") as z:
            z.writestr("word/document.xml", DOCX_XML)
        r = app.Api().open_path(str(doc))
        self.assertIn("[EMAIL_1]", r["safe"])
        self.assertIn("[ADDRESS_1]", r["safe"])
        (d / "photo.png").write_bytes(b"\x89PNG")
        self.assertIn("error", app.Api().open_path(str(d / "photo.png")))
        self.assertIn("error", app.Api().open_path(str(d / "missing.txt")))

    def test_terms_and_cli_maps(self):
        api = app.Api()
        self.assertEqual(api.save_terms("Acme = CLIENT\n# note\nZed")["count"], 2)
        r = api.hide_text("Acme hired Zed.")
        self.assertEqual(r["safe"], "[CLIENT_1] hired [TERM_1].")
        cli_map = Path(tempfile.mkdtemp()) / "x.map.json"
        cli_map.write_text(json.dumps({"byValue": {}, "byPlaceholder": {"[CLIENT_1]": "Acme"}, "counters": {}}), encoding="utf-8")
        self.assertEqual(api.restore("[CLIENT_1]!", str(cli_map))["text"], "Acme!")
        self.assertIn("error", api.restore("x", str(cli_map.with_name("nope.json"))))


if __name__ == "__main__":
    unittest.main()
