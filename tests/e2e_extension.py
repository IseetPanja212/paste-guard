"""Loads the unpacked extension in Chrome and tests it on stand-in chat pages
served at the real chatgpt.com and claude.ai addresses (requests are answered
locally, nothing goes to those sites). Also fakes an LM Studio server.
Run: python3 tests/e2e_extension.py  (needs Playwright and Chrome for Testing)"""
import json, os, tempfile, threading, http.server, time
from playwright.sync_api import sync_playwright

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = os.path.join(ROOT, "extension")
seen = {}

class FakeModel(http.server.BaseHTTPRequestHandler):
    def log_message(self, *a): pass
    def send(self, obj):
        b = json.dumps(obj).encode()
        self.send_response(200); self.send_header("Content-Type", "application/json"); self.end_headers(); self.wfile.write(b)
    def do_GET(self):
        self.send({"data": [{"id": "qwen3-8b"}, {"id": "nomic-embed-text"}]})
    def do_POST(self):
        body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        seen["body"] = body
        content = json.dumps({"entities": [{"text": "Priya Shah", "type": "PERSON"}, {"text": "Northwind", "type": "ORG"}, {"text": "Someone Else", "type": "PERSON"}]})
        self.send({"choices": [{"message": {"content": content}}]})

srv = http.server.ThreadingHTTPServer(("127.0.0.1", 1234), FakeModel)
threading.Thread(target=srv.serve_forever, daemon=True).start()

CHATGPT = """<!doctype html><title>ChatGPT</title><body>
<div id="thread"></div>
<div id="prompt-textarea" contenteditable="true" style="min-height:60px;border:1px solid #ccc;padding:8px"><p><br></p></div>
</body>"""
CLAUDE = """<!doctype html><title>Claude</title><body><div id="thread"></div><textarea id="box" rows="6" cols="80"></textarea></body>"""

PASTE = """([sel, text]) => {
  const t = document.querySelector(sel); t.focus();
  const dt = new DataTransfer(); dt.setData('text/plain', text);
  t.dispatchEvent(new ClipboardEvent('paste', { clipboardData: dt, bubbles: true, cancelable: true }));
}"""

problems = []
with sync_playwright() as p, tempfile.TemporaryDirectory() as profile:
    ctx = p.chromium.launch_persistent_context(profile, executable_path="/usr/bin/google-chrome", headless=False,
        args=["--headless=new", "--no-sandbox", f"--disable-extensions-except={EXT}", f"--load-extension={EXT}"],
        viewport={"width": 1280, "height": 800})
    ctx.route("https://chatgpt.com/**", lambda r: r.fulfill(status=200, content_type="text/html", body=CHATGPT))
    ctx.route("https://claude.ai/**", lambda r: r.fulfill(status=200, content_type="text/html", body=CLAUDE))
    sw = ctx.service_workers[0] if ctx.service_workers else ctx.wait_for_event("serviceworker")
    ext_id = sw.url.split("/")[2]

    # settings through the real popup
    pop = ctx.new_page()
    pop.on("pageerror", lambda e: problems.append("popup: " + str(e)))
    pop.goto(f"chrome-extension://{ext_id}/popup.html")
    pop.wait_for_selector("#rules input")
    pop.fill("#terms", "Acme Health = CLIENT\nProject Falcon = CODENAME")
    pop.dispatch_event("#terms", "change")
    pop.wait_for_timeout(300)

    # 1) review mode on ChatGPT's rich editor
    page = ctx.new_page()
    page.on("pageerror", lambda e: problems.append(str(e)))
    page.goto("https://chatgpt.com/c/test")
    page.wait_for_timeout(500)
    text = "Acme Health wants the Project Falcon budget by Friday. Email priya.shah@acmehealth.com or call 617-555-0142. Key: sk-proj-abcdefghijklmnopqrstuvwxyz1234"
    page.evaluate(PASTE, ["#prompt-textarea", text])
    page.wait_for_selector("paste-guard-ui .box")
    rows = page.locator("paste-guard-ui label").all_inner_texts()
    assert len(rows) == 5, rows
    page.screenshot(path="/tmp/pg-review.png")
    page.click("paste-guard-ui button.go")
    page.wait_for_timeout(200)
    typed = page.inner_text("#prompt-textarea")
    assert typed.strip() == "[CLIENT_1] wants the [CODENAME_1] budget by Friday. Email [EMAIL_1] or call [PHONE_1]. Key: [SECRET_1]", typed
    for secret in ["Acme", "priya", "617", "sk-proj"]:
        assert secret not in typed

    # the AI's reply shows real values to you
    page.evaluate("document.querySelector('#thread').insertAdjacentHTML('beforeend', '<p id=r1>I drafted a note to [CLIENT_1] about [CODENAME_1]. Reach [EMAIL_1].</p>')")
    page.wait_for_timeout(400)
    shown = page.inner_text("#r1")
    assert shown == "I drafted a note to Acme Health about Project Falcon. Reach priya.shah@acmehealth.com.", shown
    page.screenshot(path="/tmp/pg-reveal.png")

    # cancel leaves the box untouched, "paste original" pastes as-is
    page.evaluate(PASTE, ["#prompt-textarea", "cc bob@example.org"])
    page.wait_for_selector("paste-guard-ui .box")
    page.keyboard.press("Escape")
    assert "bob@" not in page.inner_text("#prompt-textarea") and "[EMAIL_2]" not in page.inner_text("#prompt-textarea")
    page.evaluate(PASTE, ["#prompt-textarea", "nothing sensitive here"])
    page.wait_for_timeout(200)
    assert "nothing sensitive here" in page.inner_text("#prompt-textarea")
    assert page.locator("paste-guard-ui .box").count() == 0

    # 2) local model finds names
    pop.click("#connect")
    pop.wait_for_selector("#model:not([disabled])")
    assert pop.eval_on_selector_all("#model option", "o => o.map(x => x.value)") == ["qwen3-8b"]
    pop.check("#model-on")
    pop.wait_for_timeout(300)
    page.evaluate(PASTE, ["#prompt-textarea", " Priya Shah from Northwind approved it."])
    page.wait_for_selector("paste-guard-ui .box")
    rows = page.locator("paste-guard-ui label").all_inner_texts()
    assert len(rows) == 2 and "Priya Shah" in rows[0] and "Northwind" in rows[1], rows
    assert seen["body"]["model"] == "qwen3-8b"
    page.click("paste-guard-ui button.go")
    page.wait_for_timeout(200)
    assert "[PERSON_1] from [ORG_1] approved it." in page.inner_text("#prompt-textarea")

    # 3) automatic mode on Claude's plain textarea, same values keep the same placeholders
    pop.check("input[name=mode][value=auto]")
    pop.uncheck("#model-on")
    pop.wait_for_timeout(300)
    c = ctx.new_page()
    c.goto("https://claude.ai/new")
    c.wait_for_timeout(500)
    c.evaluate(PASTE, ["#box", "Ask priya.shah@acmehealth.com and dev@acmehealth.com about Acme Health."])
    c.wait_for_selector("paste-guard-ui .toast")
    val = c.input_value("#box")
    assert val == "Ask [EMAIL_1] and [EMAIL_2] about [CLIENT_1].", val
    c.screenshot(path="/tmp/pg-auto.png")

    # popup shows the map and restores text
    pop.reload()
    pop.wait_for_selector("#map div")
    assert pop.text_content("#count") == "8", pop.text_content("#count")
    pop.fill("#restore-in", "Reply to [PERSON_1] and [EMAIL_2] today.")
    pop.click("#restore")
    assert pop.input_value("#restore-out") == "Reply to Priya Shah and dev@acmehealth.com today."
    pop.set_viewport_size({"width": 380, "height": 1400})
    pop.screenshot(path="/tmp/pg-popup.png", full_page=True)

    # switched off: no panel, no masking
    pop.click(".switch span")
    pop.wait_for_timeout(300)
    assert not pop.is_checked("#enabled")
    pop.check("input[name=mode][value=review]")
    pop.wait_for_timeout(300)
    page.evaluate(PASTE, ["#prompt-textarea", "mail zed@example.org"])
    page.wait_for_timeout(500)
    assert page.locator("paste-guard-ui .box").count() == 0
    ctx.close()

print("page errors:", problems or "none")
print("EXTENSION E2E PASSED")
