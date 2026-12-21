"""Paste Guard file scrubber for Windows.

Drag files onto the app (or double-click and pick them):
  * any .txt, .md or .csv file -> a "masked" copy with placeholders, plus a placeholder map
  * an AI reply together with its .map.json -> a "restored" copy with the real values back

Your always-hide list goes in "always-hide.txt" next to the file (or next to this app),
one entry per line, like "Acme Health = CLIENT"."""
import os
import subprocess
import sys
from pathlib import Path

import paste_guard as pg


def pick_files() -> list[str]:
    try:
        import tkinter as tk
        from tkinter import filedialog
        root = tk.Tk()
        root.withdraw()
        root.attributes("-topmost", True)
        files = filedialog.askopenfilenames(title="Choose files to scrub (or an AI reply plus its .map.json to restore)",
                                            filetypes=[("Text and CSV", "*.txt *.md *.csv *.json"), ("All files", "*.*")])
        root.destroy()
        return list(files)
    except Exception:
        return []


def open_folder(p: Path) -> None:
    if os.environ.get("NO_OPEN"):
        return
    try:
        if sys.platform == "win32":
            os.startfile(p)  # type: ignore[attr-defined]
        else:
            subprocess.Popen(["open" if sys.platform == "darwin" else "xdg-open", str(p)])
    except OSError:
        pass


def pause() -> None:
    if not os.environ.get("NO_PAUSE"):
        input("\nPress Enter to close.")


def app_dir() -> Path:
    return Path(sys.executable).parent if getattr(sys, "frozen", False) else Path(__file__).parent


def find_terms(near: Path) -> Path | None:
    for d in (near.parent, app_dir()):
        t = d / "always-hide.txt"
        if t.exists():
            return t
    return None


def main(argv: list[str]) -> int:
    print("Paste Guard file scrubber\n")
    files = [Path(f) for f in (argv or pick_files())]
    if not files:
        print("No file chosen. Drag files onto this app, or double-click it and pick them.")
        pause()
        return 1
    maps = [f for f in files if f.name.endswith(".map.json")]
    others = [f for f in files if not f.name.endswith(".map.json")]
    code = 0
    if maps:
        for f in others:
            print(f"Restoring real values in {f.name} using {maps[0].name}")
            code |= pg.main(["restore", str(f), "--map", str(maps[0])])
    else:
        for f in others:
            terms = find_terms(f)
            print(f"Scrubbing {f.name}" + (f" with your list in {terms}" if terms else " (no always-hide.txt found, using the built-in rules only)"))
            args = ["mask", str(f), "--map", str(f.with_name(f"{f.stem}.map.json"))]
            if terms:
                args += ["--terms", str(terms)]
            code |= pg.main(args)
            print()
    if others:
        open_folder(others[0].parent)
    pause()
    return code


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
