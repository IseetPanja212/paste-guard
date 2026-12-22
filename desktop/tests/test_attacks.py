"""Files, keys and text built to do harm. Each of these once worked."""
import io
import json
import os
import random
import sys
import tempfile
import time
import unittest
import zipfile
from pathlib import Path

os.environ.setdefault("APPDATA", tempfile.mkdtemp())
os.environ.setdefault("VEIL_OUT", tempfile.mkdtemp())
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import core  # noqa: E402
import guard  # noqa: E402

W = 'xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main"'
M = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'


def office(files: dict) -> bytes:
    b = io.BytesIO()
    with zipfile.ZipFile(b, "w", zipfile.ZIP_DEFLATED) as z:
        for name, text in files.items():
            z.writestr(name, text)
    return b.getvalue()


def docx(xml: str) -> bytes:
    return office({"word/document.xml": xml})


def xlsx(cell: str) -> bytes:
    return office({"xl/workbook.xml": f'<workbook {M}><sheets><sheet name="a"/></sheets></workbook>',
                   "xl/sharedStrings.xml": f"<sst {M}><si><t>hello</t></si></sst>",
                   "xl/worksheets/sheet1.xml": f'<worksheet {M}><sheetData><row><c t="s"><v>{cell}</v></c></row></sheetData></worksheet>'})


class Files(unittest.TestCase):
    def test_file_that_unpacks_into_gigabytes(self):
        big = docx(f"<w:document {W}><w:p><w:t>{'A' * (core.MOST_UNPACKED + 1)}</w:t></w:p></w:document>")
        self.assertLess(len(big), 1_000_000)
        with self.assertRaisesRegex(ValueError, "too big"):
            core.open_bytes("a.docx", big)

    def test_file_with_its_own_text_shortcuts(self):
        for enc in ("utf-8", "utf-16"):
            xml = f'<!DOCTYPE x [<!ENTITY a "aaaa">]><w:document {W}><w:p><w:t>&a;</w:t></w:p></w:document>'.encode(enc)
            with self.assertRaises(ValueError):
                core.open_bytes("a.docx", docx(xml))

    def test_damaged_files_get_a_message_not_a_crash(self):
        self.assertEqual(core.open_bytes("a.xlsx", xlsx("0")), "a\nhello")
        rnd = random.Random(1)
        good = {"a.docx": docx(f"<w:document {W}>" + "<w:p><w:t>hi there</w:t></w:p>" * 50 + "</w:document>"), "a.xlsx": xlsx("0")}
        tries = [("a.xlsx", xlsx("99")), ("a.xlsx", xlsx("x"))]
        for name, data in good.items():
            for _ in range(400):
                b = bytearray(data)
                for _ in range(rnd.randint(1, 4)):
                    b[rnd.randrange(len(b))] = rnd.randrange(256)
                tries.append((name, bytes(b)))
        for name, data in tries:
            try:
                core.open_bytes(name, data)
            except (ValueError, OSError):
                pass

    def test_bad_keys(self):
        for bad in ([], {"byPlaceholder": [1]}, {"byPlaceholder": {"[PERSON_1]": 5}}, {"mapping": []}, {"mapping": {"byPlaceholder": None}}):
            with self.assertRaises(ValueError):
                core.check_key(json.dumps(bad).encode())


class Text(unittest.TestCase):
    def test_no_text_freezes_the_detectors(self):
        for label, text in {"blanks after a label": "account" + " " * 40000, "blanks after born": "born " + " " * 40000,
                            "dots": "a." * 20000, "at signs": "x@" + "a-" * 20000}.items():
            t = time.time()
            core.hide(text, "")
            self.assertLess(time.time() - t, 8, label)

    def test_labels_still_work_with_gaps(self):
        safe = core.hide("Account number :   #44718832, dob  is  04/12/1988, password =  hunter22!", "")["safe"]
        for private in ("44718832", "04/12/1988", "hunter22"):
            self.assertNotIn(private, safe)


class Places(unittest.TestCase):
    def test_keys_stay_out_of_documents(self):
        saved = core.save("notes.txt", core.hide(core.SAMPLE_TEXT, core.SAMPLE_TERMS))
        self.assertEqual(Path(saved["key"]).parent, core.key_dir())
        self.assertNotEqual(core.key_dir(), core.out_dir())
        self.assertIn(saved["key"], [k["path"] for k in core.keys_list()])

    def test_client_names_cannot_leave_their_folder(self):
        core.client_add("Acme")
        core.client_remember("../../Acme", core.hide("Dana Whitfield", "Dana Whitfield = PERSON")["mapping"])
        self.assertEqual(core.client_load("acme")["mapping"]["byPlaceholder"]["[PERSON_1]"], "Dana Whitfield")


class Window(unittest.TestCase):
    def test_only_our_own_page_may_open(self):
        home = "http://127.0.0.1:43210/index.html"
        for ok in (home, home + "?sample", "about:blank"):
            self.assertTrue(guard.own_page(ok, home), ok)
        for bad in ("https://example.com/", "http://127.0.0.1:9999/", "http://127.0.0.1:43210.evil.com/", "file:///C:/Users/me/Downloads/x.html",
                    "http://127.0.0.1:43210@evil.com/", "data:text/html,hi", "javascript:1"):
            self.assertFalse(guard.own_page(bad, home), bad)
            self.assertFalse(guard.own_page(bad, ""), bad)
        self.assertFalse(guard.own_page("file:///C:/x/evil.html", "file:///C:/app/ui/index.html"))

    def test_explorer_is_named_in_full(self):
        self.assertTrue(guard.explorer().lower().endswith("explorer.exe") and len(guard.explorer()) > 15)

    def test_page_rules(self):
        html = (Path(guard.__file__).parent / "ui" / "index.html").read_text(encoding="utf-8")
        self.assertIn("default-src 'none'; script-src 'self'", html)


if __name__ == "__main__":
    unittest.main()
