"""Veil for Windows: hide the names and details in a file before you paste it into an AI.

The window is a WebView2 page (ui/); this file answers its calls. Nothing is sent anywhere.
"""
from __future__ import annotations

import base64
import json
import os
import subprocess
import sys
import traceback
from pathlib import Path

import core
import guard

UI = core.HERE / "ui" / "index.html"


def log(msg: str) -> None:
    out = os.environ.get("VEIL_LOG")
    if out:
        with open(out, "a", encoding="utf-8") as f:
            f.write(msg + "\n")
    print(msg)

LAUNCH_LIMIT = float(os.environ.get("LAUNCH_LIMIT") or 10)  # seconds from double-click to usable


def start_window(*args) -> None:
    """Opens the window. The browser part keeps its files between launches, because building them from nothing each time is slow."""
    import webview
    store = os.path.join(os.environ.get("LOCALAPPDATA") or os.path.expanduser("~"), "Veil", "window")
    webview.start(*args, gui="edgechromium" if sys.platform == "win32" else None, private_mode=False, storage_path=store,
                  debug=bool(os.environ.get("VEIL_DEBUG")))


class Api:
    def __init__(self, start: str | None = None):
        self._window = None  # the underscore matters: pywebview walks every public attribute at launch, and walking a window freezes it
        self.start = start
        self.text = ""
        self.name = ""
        self.keep: list[str] = []
        self.extra_terms = ""
        self.result = None
        self.client = core.settings().get("client") or ""
        self.copied = ""

    def _client_mapping(self):
        if not self.client:
            return None
        try:
            return core.client_load(self.client)["mapping"]
        except (OSError, ValueError, KeyError):
            self.client = ""
            return None

    def _hide(self) -> dict:
        terms = core.load_terms() + "\n" + self.extra_terms
        self.result = core.hide(self.text, terms, self.keep, self._client_mapping())
        out = {k: v for k, v in self.result.items() if k != "mapping"}  # the real values stay in Python until saved
        out["name"] = self.name
        out["client"] = self.client
        return out

    def _commit(self, text: str) -> None:
        """The safe text is leaving Veil: remember it, and add any new stand-ins to the client's key."""
        self.copied = text
        if self.client and self.result:
            core.client_remember(self.client, self.result["mapping"])

    def _open(self, path: str) -> dict:
        p = Path(path)
        try:
            self.text = core.read_any(p)
        except FileNotFoundError:
            return {"error": f"Couldn't find {p.name}."}
        except PermissionError:
            return {"error": f"Windows wouldn't let Veil read {p.name}. Close it in other programs and try again."}
        except (ValueError, OSError) as e:
            return {"error": str(e) if isinstance(e, ValueError) else f"Couldn't read {p.name}: {e}"}
        self.name, self.keep, self.extra_terms = p.name, [], ""
        return self._hide()

    def get_state(self) -> dict:
        s = core.settings()
        terms, keys, clients = core.load_terms(), core.keys_list(), core.clients()
        return {"theme": s.get("theme", "system"), "system": core.system_theme(), "terms": terms,
                "keys": keys, "clients": clients, "client": self.client,
                "start": self._open(self.start) if self.start else None,
                "first": not (s.get("toured") or terms.strip() or keys or clients or self.start)}

    def toured(self) -> bool:
        """The walkthrough shows itself once. Whether it was finished or skipped, the next launch is an ordinary one."""
        s = core.settings()
        s["toured"] = True
        core.save_settings(s)
        return True

    # ---------- editing the original, clients, the AI and the clipboard
    def edit_text(self, text: str) -> dict:
        self.text = text
        return self._hide()

    def clients(self) -> dict:
        return {"clients": core.clients(), "client": self.client}

    def add_client(self, name: str) -> dict:
        if not name.strip():
            return {"error": "Give the client a name."}
        c = core.client_add(name)
        return self.set_client(c["id"])

    def set_client(self, cid: str) -> dict:
        self.client = cid or ""
        s = core.settings()
        s["client"] = self.client
        core.save_settings(s)
        return {"clients": core.clients(), "client": self.client, "result": self._hide() if self.text else None}

    def open_ai(self, site: str, question: str = "") -> dict:
        """Copies the safe text (with the question on top) and opens a new chat in the browser."""
        if not self.result:
            return {"error": "Open a file first."}
        q = question.strip()
        text = f"{q}\n\n{self.result['safe']}" if q else self.result["safe"]
        try:
            core.copy_text(text)
        except OSError:
            pass
        self._commit(text)
        url, filled = core.ai_link(site, text, bool(q))
        import webbrowser
        webbrowser.open(url)
        return {"filled": filled}

    def _mapping(self, key: str) -> dict:
        if key == "session":
            if not self.result:
                raise ValueError("There's no file open in this session.")
            m = json.loads(json.dumps(self.result["mapping"]))
            extra = self._client_mapping()
            if extra:
                for k, v in extra["byPlaceholder"].items():
                    m["byPlaceholder"].setdefault(k, v)
            return m
        if key.startswith("client:"):
            return core.client_load(key[7:])["mapping"]
        return core.read_key(key)["mapping"]

    def clipboard_check(self) -> dict:
        """Whether the clipboard holds an AI reply with stand-ins this session or client can fill in."""
        text = core.read_clipboard()
        if not text or text == self.copied:
            return {"count": 0}
        try:
            known = core.stand_ins(text, self._mapping("session"))
        except ValueError:
            known = []
        return {"count": len(known)}

    def restore_clipboard(self) -> dict:
        text = core.read_clipboard()
        try:
            known = core.stand_ins(text, self._mapping("session"))
        except ValueError:
            known = []
        if not known and not core.stand_ins(text):
            return {"error": "The clipboard has no stand-ins like [PERSON_1] in it. Copy the AI's reply first."}
        try:
            out = core.restore(text, self._mapping("session"))
        except ValueError as e:
            return {"error": str(e)}
        out["reply"] = text
        return out

    def open_dialog(self):
        import webview
        files = self._window.create_file_dialog(webview.OPEN_DIALOG, file_types=(
            "Text, Word and Excel files (*.txt;*.md;*.csv;*.docx;*.xlsx;*.json;*.log)", "All files (*.*)"))
        return self._open(files[0]) if files else None

    def open_path(self, path: str) -> dict:
        return self._open(path)

    def open_dropped(self, name: str, data: str) -> dict:
        """A file dropped on the window, as base64."""
        try:
            text = core.open_bytes(name, base64.b64decode(data))
        except (ValueError, OSError) as e:
            return {"error": str(e)}
        self.text, self.name, self.keep, self.extra_terms = text, name, [], ""
        return self._hide()

    def key_dropped(self, name: str, data: str) -> dict:
        """A key file dropped on the window is copied into Veil's own key folder, then used."""
        dest = core.key_dir() / core.re.sub(r'[<>:"/\\|?*]+', " ", Path(name).name)
        raw = base64.b64decode(data)
        try:
            core.check_key(raw)
        except ValueError:
            return {"error": f"{name} isn't a Veil key file."}
        if not dest.exists():
            dest.write_bytes(raw)
        elif dest.read_bytes() != raw:
            dest = dest.with_name(f"dropped {dest.name}")
            dest.write_bytes(raw)
        return self.open_key(str(dest))

    def hide_also(self, value: str, always: bool = False) -> dict:
        """Hides a phrase the name finder wasn't sure about, now or in every file from now on."""
        line = f"{' '.join(value.split())} = NAME"
        if always:
            core.save_terms((core.load_terms().rstrip() + "\n" + line).strip() + "\n")
        else:
            self.extra_terms += "\n" + line
        return dict(self._hide(), terms=core.load_terms())

    def open_sample(self) -> dict:
        self.text, self.name, self.keep, self.extra_terms = core.SAMPLE_TEXT, "kickoff-notes (sample).txt", [], core.SAMPLE_TERMS
        return self._hide()

    def hide_text(self, text: str) -> dict:
        self.text, self.name, self.keep, self.extra_terms = text, "pasted text.txt", [], ""
        return self._hide()

    def keep_visible(self, value: str) -> dict:
        self.keep.append(value)
        return self._hide()

    def hide_again(self, value: str) -> dict:
        self.keep = [v for v in self.keep if v != value]
        return self._hide()

    def copy_safe(self) -> dict:
        text = self.result["safe"] if self.result else ""
        self._commit(text)
        try:
            return {"ok": core.copy_text(text), "text": text}
        except OSError:
            return {"ok": False, "text": text}

    def copy_text(self, text: str) -> bool:
        try:
            return core.copy_text(text)
        except OSError:
            return False

    def save_safe(self) -> dict:
        if not self.result:
            return {"error": "Open a file first."}
        self._commit(self.copied or self.result["safe"])
        try:
            return core.save(self.name, self.result)
        except OSError as e:
            return {"error": f"Couldn't save to Documents\\Veil: {e}"}

    def save_terms(self, text: str) -> dict:
        n = core.save_terms(text)
        return {"count": n}

    def open_key(self, path: str | None = None):
        if not path:
            import webview
            files = self._window.create_file_dialog(webview.OPEN_DIALOG, directory=str(core.key_dir()), file_types=("Veil key (*.key.json;*.map.json)", "All files (*.*)"))
            if not files:
                return None
            path = files[0]
        try:
            k = core.read_key(path)
        except (OSError, ValueError) as e:
            return {"error": f"Couldn't use that key: {e}"}
        keys = [x for x in core.keys_list() if x["path"] != str(path)]
        keys.insert(0, {"path": str(path), "file": k["file"], "saved": k["saved"], "count": len(k["mapping"]["byPlaceholder"])})
        return {"keys": keys}

    def restore(self, text: str, key_path: str) -> dict:
        try:
            return core.restore(text, self._mapping(key_path))
        except (OSError, ValueError, KeyError) as e:
            return {"error": f"Couldn't read that key: {e}"}

    def set_theme(self, theme: str) -> bool:
        s = core.settings()
        s["theme"] = theme
        core.save_settings(s)
        return True

    def reveal(self, path: str) -> bool:
        if sys.platform == "win32":
            subprocess.Popen([guard.explorer(), "/select,", os.path.normpath(path)])
        return True


def self_test() -> int:
    api = Api()
    r = api.open_sample()
    saved = api.save_safe()
    back = api.restore("Summary for [CLIENT_1] and [PERSON_1].", saved.get("key", ""))
    ok = r["total"] == 10 and "Northwind" not in r["safe"] and back.get("text") == "Summary for Northwind Health and Dana Whitfield."
    log(f"Veil self-test: hidden={r['total']} restored={back.get('count')} saved={saved.get('safe') or saved.get('error')}")
    return 0 if ok else 1


def smoke_test() -> int:
    import threading
    import time
    import webview
    result = {"code": 1}
    api = Api()
    # the build passes the moment it started the .exe, so unpacking counts too
    began = float(os.environ.get("LAUNCHED_AT") or time.time() * 1000) / 1000
    log(f"smoke: starting, {time.time() - began:.1f} seconds after launch")

    def run(window):
        try:
            log("smoke: window thread running")
            ready = False
            while not ready and time.time() - began < 60:
                try:
                    ready = window.evaluate_js("window.appReady === true")
                except Exception as e:  # noqa: BLE001  the library stops waiting after 20 seconds; LAUNCH_LIMIT is what decides
                    log(f"smoke: not up yet after {time.time() - began:.1f} seconds: {e}")
                time.sleep(0.05)
            took = time.time() - began
            t = window.evaluate_js("({page: performance.timeOrigin, parsed: performance.timing.domContentLoadedEventEnd, ready: window.appReadyAt || 0})") or {}
            log("smoke: seconds after launch: " + ", ".join(f"{k} {v / 1000 - began:.1f}" for k, v in t.items() if v))
            log(f"smoke: ready to use {took:.1f} seconds after launch (limit {LAUNCH_LIMIT:g})")
            if not ready or took > LAUNCH_LIMIT:
                log("smoke: too slow to launch")
                return
            welcome = bool(window.evaluate_js("Intro.open || Tour.open"))
            log(f"smoke: first-run welcome showing: {welcome}")
            if os.environ.get("FIRST_RUN") and welcome != (os.environ["FIRST_RUN"] == "yes"):
                log("smoke: the welcome should show on the first launch and never again")
                return
            if welcome:  # the opening plays, and skipping it leads to the welcome
                if not window.evaluate_js("Intro.open"):
                    log("smoke: animations are off on this computer, so the opening was skipped. Playing it anyway to test it")
                    window.evaluate_js("Tour.end(); Intro.play(() => Tour.welcome(), true); 1")
                at, rolled = 0, time.monotonic()
                while time.monotonic() - rolled < 15:
                    at = window.evaluate_js("Intro.at") or 0
                    if at > 2 or not window.evaluate_js("Intro.open"):
                        break
                    time.sleep(0.25)
                window.evaluate_js("Intro.skip(); 1")
                log(f"smoke: opening played to {at:.1f} in {time.monotonic() - rolled:.1f} seconds, then the welcome showed: {window.evaluate_js('Tour.open')}")
                if at <= 2 or not window.evaluate_js("Tour.open"):
                    return
            window.evaluate_js("Tour.end(); 1")
            window.evaluate_js("document.getElementById('sample').click()")
            for _ in range(40):
                time.sleep(0.5)
                n = window.evaluate_js("[document.querySelectorAll('#otx mark').length, document.querySelectorAll('#stx .chip').length]")
                if n and n[0] == 10 and n[1] == 10:
                    result["code"] = 0
                    break
            log(f"smoke: marks and chips={n}")
            if result["code"] == 0:
                window.evaluate_js("Tour.start(); 1")
                at = steps = 0
                for _ in range(60):
                    time.sleep(0.4)
                    at, steps = window.evaluate_js("[Tour.open ? Tour.step + 1 : 0, Tour.steps]")
                    if at == steps:
                        break
                    if at:
                        window.evaluate_js("Tour.next(); 1")
                log(f"smoke: walkthrough reached step {at} of {steps}")
                window.evaluate_js("Tour.end(); 1")
                if at != steps:
                    result["code"] = 5
            if result["code"] == 0:
                home = guard.still_home(window)
                log(f"smoke: refused to open another web page: {home}")
                result["code"] = 0 if home else 4
        except Exception as e:  # noqa: BLE001
            log(f"smoke: {e}")
        finally:
            # exit straight away with the result; closing the WebView2 window can keep the process alive
            log(f"smoke: done, exit {result['code']}")
            os._exit(result["code"])

    api._window = guard.lock(webview.create_window("Veil", url=str(UI), js_api=api, width=1360, height=860))
    log("smoke: window created")
    for name in ("shown", "before_load", "loaded"):
        def noted(name=name):
            log(f"smoke: {name} at {time.time() - began:.1f}")
        setattr(api._window.events, name, getattr(api._window.events, name) + noted)
    threading.Timer(90, lambda: (log("smoke: gave up after 90 seconds"), os._exit(3))).start()
    start_window(run, api._window)
    return result["code"]


def main() -> int:
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if "--self-test" in sys.argv:
        return self_test()
    if "--smoke-test" in sys.argv:
        return smoke_test()
    import webview
    api = Api(args[0] if args else None)
    bg = "#0d1015" if core.system_theme() == "dark" else "#dfe4ea"
    api._window = guard.lock(webview.create_window("Veil", url=str(UI), js_api=api, width=1380, height=860, min_size=(1080, 640), background_color=bg))
    start_window()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
