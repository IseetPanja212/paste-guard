"""Veil window engine: reading files, hiding, keeping one visible, saving and putting details back."""
import json
import os
import sys
import tempfile
import unittest
import zipfile
from pathlib import Path
from unittest import mock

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


class FirstRun(unittest.TestCase):
    def setUp(self):
        for f in ("settings.json", "always-hide.txt"):
            (core.data_dir() / f).unlink(missing_ok=True)
        for p in [mock.patch.object(core, "keys_list", return_value=[]), mock.patch.object(core, "clients", return_value=[])]:
            p.start()
            self.addCleanup(p.stop)

    def test_walkthrough_shows_once(self):
        self.assertTrue(app.Api().get_state()["first"])
        app.Api().toured()
        self.assertFalse(app.Api().get_state()["first"])

    def test_people_already_using_it_are_left_alone(self):
        app.Api().save_terms("Acme = CLIENT")
        self.assertFalse(app.Api().get_state()["first"])


if __name__ == "__main__":
    unittest.main()


class NextSteps(unittest.TestCase):
    def setUp(self):
        app.Api().set_client("")  # each test starts with no client picked

    def test_client_keeps_the_same_stand_ins_across_files(self):
        api = app.Api()
        self.addCleanup(api.set_client, "")
        api.add_client("Northwind Health")
        a = api.hide_text("Email dana.w@northwindhealth.org or bob@example.com about it.")
        self.assertIn("[EMAIL_2]", api.result["safe"])
        api.copy_safe()  # leaving Veil: the client's key learns both stand-ins
        b = api.hide_text("Bob says hi: bob@example.com. New: carol@example.com")
        self.assertIn("[EMAIL_2]", api.result["safe"])
        self.assertIn("[EMAIL_3]", api.result["safe"])
        self.assertNotIn("mapping", a)
        back = api.restore("Ask [EMAIL_1] and [EMAIL_2]", "client:northwind-health")
        self.assertEqual(back["text"], "Ask dana.w@northwindhealth.org and bob@example.com")
        api.set_client("")
        c = api.hide_text("Write to bob@example.com")
        self.assertIn("[EMAIL_1]", api.result["safe"])
        self.assertEqual(b["client"], "northwind-health")
        self.assertEqual(c["client"], "")

    def test_editing_updates_the_safe_copy(self):
        api = app.Api()
        api.open_sample()
        r = api.edit_text(core.SAMPLE_TEXT + "\nAlso cc ops@northwindhealth.org")
        self.assertIn("[EMAIL_2]", r["safe"])
        self.assertEqual(api.name, "kickoff-notes (sample).txt")

    def test_session_key_and_stand_ins(self):
        api = app.Api()
        api.open_sample()
        self.assertEqual(core.stand_ins("Hi [PERSON_1], see [ EMAIL 1 ]"), ["[EMAIL_1]", "[PERSON_1]"])
        out = api.restore("[PERSON_1] agreed.", "session")
        self.assertEqual(out["text"], "Dana Whitfield agreed.")

    def test_ai_links(self):
        url, filled = core.ai_link("claude", "Summarise this\n\nCall with [CLIENT_1]", True)
        self.assertTrue(filled)
        self.assertTrue(url.startswith("https://claude.ai/new?q=Summarise%20this"))
        url, filled = core.ai_link("chatgpt", "x" * 9000, True)
        self.assertEqual((url, filled), ("https://chatgpt.com/", False))
        self.assertFalse(core.ai_link("chatgpt", "no question", False)[1])


PEOPLE = """Sarah Chen|Michael O'Brien|Priya Raman|Anita Desai|Carlos Mendez|Oluwaseun Adeyemi|José García-López|Wei Zhang|Fatima Al-Sayed|Dmitri Volkov|
Yuki Tanaka|Siobhan Murphy|Lars van der Berg|Mark Johnson|Will Smith|Grace Hopper|Jordan Lee|Aisha Bello|Tom Baker|Elena Rossi|Marcus Webb|Leo Fischer|
Deepika Nair|Mohammad Hassan|Chloe Dubois|Ngozi Okafor|Hiroshi Sato|Ivan Petrov|Maria Santos|Ahmed Khalil|Sofia Kowalska|Ben Carter|Hannah Schmidt|
Raj Patel|Lucia Fernandez|Daniel Kim|Emma Wilson|Noah Goldberg|Amara Diallo|Peter Novak|Linh Nguyen|Isabella Conti|Omar Farouk|Kavita Iyer|Sean McCarthy""".replace("\n", "").split("|")


class Names(unittest.TestCase):
    def test_finds_people_without_being_told(self):
        """Varied names in ordinary sentences: at least 95% must be hidden."""
        text = "\n".join(f"In the review, {n} asked for a new date and the team agreed." for n in PEOPLE)
        safe = core.hide(text, "")["safe"]
        missed = [n for n in PEOPLE if n in safe]
        self.assertLessEqual(len(missed), len(PEOPLE) * 0.05, missed)

    def test_ordinary_business_text_is_left_alone(self):
        text = ("The Project Manager and Business Analyst follow the Agile Manifesto in Jersey City. Mark it done by Friday. "
                "We hope May works. Will the vendor reply? Training starts in New York, not Los Angeles. Power BI and Excel are fine.")
        r = core.hide(text, "")
        self.assertEqual((r["safe"], r["maybe"]), (text, []))

    def test_short_forms_follow_the_full_name(self):
        r = core.hide("Dana Whitfield called. Dana knows Whitfield Farms. Northwind is late.", "Northwind Health = CLIENT")
        self.assertIn("[PERSON_1_FIRST] knows", r["safe"])
        self.assertNotIn("Dana", r["safe"])
        two = core.hide("Dana Whitfield met Dana Perez. Dana agreed.", "")["safe"]
        self.assertTrue(two.endswith("[PERSON_3] agreed."), "two people called Dana, so a lone Dana isn't either of them: " + two)

    def test_labelled_secrets_and_ids(self):
        r = core.hide("password: Winter2026! MRN 8841207, DOB 03/14/1986, SSN 123 45 6789. The password is required.", "")
        for secret in ("Winter2026!", "8841207", "03/14/1986", "123 45 6789"):
            self.assertNotIn(secret, r["safe"])
        self.assertIn("password is required", r["safe"])

    def test_replies_with_mangled_stand_ins(self):
        m = core.hide("Dana Whitfield, dana@x.org", "")["mapping"]
        for reply in ("**PERSON_1**", "[Person_1]", "\\[PERSON\\_1\\]", "[PERSON 1]"):
            self.assertIn("Dana Whitfield", core.restore(reply, m)["text"], reply)
        self.assertEqual(core.restore("Hi [PERSON_1_FIRST],", m)["text"], "Hi Dana,")
        self.assertEqual(core.restore("Sprint_1 and v_2 stay. [PERSON_9]?", m)["missing"], ["[PERSON_9]"])

    def test_stand_ins_already_in_the_text_are_not_reused(self):
        r = core.hide("The template says [EMAIL_1]. Mine is a@b.com.", "")
        self.assertIn("Mine is [EMAIL_2].", r["safe"])

    def test_clients_with_similar_names_keep_separate_keys(self):
        ids = {core.client_add(n)["id"] for n in ("A&B", "A B", "東京", "大阪")}
        self.assertEqual(len(ids), 4)
        self.assertEqual(core.client_add("a&b")["id"], core.client_add("A&B")["id"])

    def test_dropped_files_and_sure_enough(self):
        import base64
        import io
        import zipfile
        api = app.Api()
        api.set_client("")
        b64 = lambda b: base64.b64encode(b).decode()
        r = api.open_dropped("notes.txt", b64(b"Ask Sarah Chen at the Harborview Yards site."))
        self.assertEqual(r["maybe"], ["Harborview Yards"])
        r = api.hide_also("Harborview Yards")
        self.assertIn("[NAME_1]", r["safe"])
        w = "http://schemas.openxmlformats.org/wordprocessingml/2006/main"
        doc = lambda t: f'<w:document xmlns:w="{w}"><w:p><w:r><w:t>{t}</w:t></w:r></w:p></w:document>'
        buf = io.BytesIO()
        with zipfile.ZipFile(buf, "w") as z:
            z.writestr("word/document.xml", doc("Body text"))
            z.writestr("word/header1.xml", doc("Prepared for Sarah Chen"))
        r = api.open_dropped("letter.docx", b64(buf.getvalue()))
        self.assertIn("Prepared for [PERSON_1]", r["safe"], "headers can hold names too")
        self.assertIn("damaged", api.open_dropped("bad.docx", b64(b"nope"))["error"])


class Launch(unittest.TestCase):
    def test_nothing_public_for_the_window_library_to_walk(self):
        """pywebview scans public attributes when the window opens. A window object there froze every launch."""
        api = app.Api()
        api._window = object()
        import inspect
        for name in dir(api):
            if name.startswith("_"):
                continue
            v = getattr(api, name)
            self.assertTrue(inspect.ismethod(v) or type(v).__module__ == "builtins", f"{name} would be scanned at launch")
