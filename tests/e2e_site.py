"""Checks the demo page in Chrome. Run: python3 tests/e2e_site.py"""
import threading, http.server, functools, os
from playwright.sync_api import sync_playwright
ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
class Q(http.server.SimpleHTTPRequestHandler):
    def log_message(self, *a): pass
srv = http.server.ThreadingHTTPServer(("127.0.0.1", 8082), functools.partial(Q, directory=ROOT))
threading.Thread(target=srv.serve_forever, daemon=True).start()
problems = []
with sync_playwright() as p:
    b = p.chromium.launch(executable_path="/usr/bin/google-chrome", args=["--no-sandbox"])
    pg = b.new_page(viewport={"width": 1280, "height": 900})
    pg.on("console", lambda m: m.type in ("error", "warning") and problems.append(m.text))
    pg.on("pageerror", lambda e: problems.append(str(e)))
    pg.goto("http://localhost:8082/")
    masked = pg.inner_text("#masked")
    for s in ["Acme", "priya.shah", "617-555", "10.24.3.17", "sk-proj", "221 Brook"]:
        assert s not in masked, s
    for s in ["[CLIENT_1]", "[CODENAME_1]", "[EMAIL_1]", "[PHONE_1]", "[IP_1]", "[SECRET_1]", "[ADDRESS_1]"]:
        assert s in masked, s
    assert pg.text_content("#n") == "7"
    real = pg.inner_text("#reply-real")
    assert "Acme Health" in real and "priya.shah@acmehealth.com" in real and "[PERSON_1]" in real, real
    pg.fill("#terms", "Acme Health = CLIENT\nProject Falcon = CODENAME\nPriya Shah = PERSON")
    assert "[PERSON_1]" in pg.inner_text("#masked") and "Priya Shah" in pg.inner_text("#reply-real")
    pg.fill("#terms", "Acme Health = CLIENT\nProject Falcon = CODENAME")
    pg.screenshot(path="/tmp/pg-site.png", full_page=True)
    m = b.new_page(viewport={"width": 390, "height": 844})
    m.goto("http://localhost:8082/")
    assert m.evaluate("document.documentElement.scrollWidth") <= 390
    m.screenshot(path="/tmp/pg-site-mobile.png", full_page=True)
    b.close()
print("console problems:", problems or "none")
print("SITE E2E PASSED")
