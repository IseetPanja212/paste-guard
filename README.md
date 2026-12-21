# Paste Guard

[![Tests](https://github.com/IseetPanja212/paste-guard/actions/workflows/tests.yml/badge.svg)](https://github.com/IseetPanja212/paste-guard/actions/workflows/tests.yml)

A free Chrome extension that hides client names, emails, phone numbers, API keys and anything else on your own list before you paste into ChatGPT, Claude or Gemini. The AI sees placeholders like `[CLIENT_1]`. You see the real values in its reply.

**Try the live demo:** https://iseetpanja212.github.io/paste-guard/ (it runs the same detection code in the page, so you don't need to install anything)

<img src="docs/panel.png" alt="The review panel listing five items Paste Guard will hide, each with its placeholder" width="434">

## Why I built it

People paste real work into AI chat tools every day: client emails, meeting notes, project updates. A lot of that includes names, contact details and the occasional API key. Most companies' AI policies say not to do this, but nothing in the chat box stops you. Paste Guard sits in that gap. It doesn't block AI use. It makes the safe version of it the easy one.

## What it does

- **Catches pastes** into the chat box on ChatGPT, Claude, Gemini, Copilot and Perplexity.
- **Finds sensitive data three ways:**
  - Pattern rules for emails, phone numbers, API keys and tokens (OpenAI, Anthropic, AWS, GitHub, Slack, Google, JWTs), payment card numbers (checked with the Luhn algorithm so random numbers don't trigger), Social Security numbers, IP addresses and street addresses.
  - Your own always-hide list, like `Acme Health = CLIENT` or `Project Falcon = CODENAME`.
  - Optionally, the AI model on your own computer through LM Studio or Ollama, which finds people's and companies' names. Anything it suggests is kept only if that exact text is in what you pasted, so a model mistake can't add junk.
- **Lets you review** each item in a small panel before it pastes, or hides everything automatically if you prefer.
- **Keeps placeholders consistent.** The same value gets the same placeholder for the whole session, so the AI can still follow who is who.
- **Shows you real values.** Placeholders in the AI's reply are swapped back on your screen. Only the text changes, never the page structure, so the chat site keeps working. The popup also has a box that restores any text you copy out.

## Scrubbing files on Windows

[Download Paste Guard Scrubber.exe](https://github.com/IseetPanja212/paste-guard/releases/latest/download/Paste.Guard.Scrubber.exe). Drag a .txt, .md or .csv file onto it to get a masked copy and a placeholder map. Later, drag the AI's reply together with that map onto it to get the real values back. Put your always-hide list in `always-hide.txt` next to your file. You don't need to install anything.

## Scrubbing files with Python

Sometimes the thing you want to share is a file, not a paste: a CSV export, meeting notes, a log. `python/paste_guard.py` uses the same rules and placeholders as the extension, with no dependencies.

```
python python/paste_guard.py mask clients.csv --columns name,email,notes --terms terms.txt
python python/paste_guard.py mask notes.txt --terms terms.txt --map clients.map.json
python python/paste_guard.py restore ai-reply.txt --map clients.map.json
```

- `mask` writes `name.masked.ext` and a `name.map.json` placeholder map. Keep the map private, since it holds the real values.
- For a CSV, `--columns` scrubs only the columns you name, so IDs and numbers stay usable.
- Pass the same `--map` to several files and the same client keeps the same placeholder in all of them.
- `restore` puts the real values back into whatever the AI tool gives you.

A parity test runs the extension's JavaScript engine and the Python version on the same text and checks that they find the same things in the same places.

## Privacy

- The extension only runs on the chat sites listed in `manifest.json` and only acts on text you paste.
- It makes no network requests except, if you turn the model option on, to `localhost`. The extension's Content Security Policy blocks every other address.
- The placeholder map is kept in `chrome.storage.session`, which lives in memory and is cleared when Chrome closes. Your settings and always-hide list are kept locally in `chrome.storage.local`.
- No analytics and no tracking.

## Install

1. Download [paste-guard-extension.zip](https://iseetpanja212.github.io/paste-guard/paste-guard-extension.zip) and unzip it.
2. Open `chrome://extensions` and turn on **Developer mode**.
3. Click **Load unpacked** and choose the `extension` folder.
4. Pin Paste Guard and add your client names in the popup.

**Local model (optional).** LM Studio: start the server from the Developer tab, then click Connect in the popup. Ollama: set `OLLAMA_ORIGINS=chrome-extension://*`, restart Ollama, then connect.

## How it's built

| Path | What it does |
| --- | --- |
| `extension/lib/detect.js` | The detection engine: rules, your list, model results, overlap handling, masking and restoring. The extension, the demo page and the tests all share this one file. |
| `extension/content.js` | Catches the paste, shows the review panel in a Shadow DOM so the chat site's styles can't break it, inserts the masked text through the editor's own input handling, and reveals real values in replies |
| `extension/background.js` | Default settings, and the only part that talks to your local model. The chat sites' own security rules block localhost from content scripts. |
| `extension/popup.*` | Settings, the list of what's been hidden, and the restore box |
| `index.html`, `js/demo.js` | The live demo page |

Plain JavaScript, Manifest V3, no dependencies and no build step.

## Tests

```
npm test                                                # detection engine unit tests
cd python && python -m unittest discover -s tests       # Python version, including parity with the extension
python3 tests/e2e_extension.py                          # loads the real extension in Chrome
python3 tests/e2e_site.py                               # demo page
```

The unit and Python tests run on every push through GitHub Actions.

The extension test loads the unpacked extension in Chrome and serves stand-in pages at the real `chatgpt.com` and `claude.ai` addresses (the requests are answered locally). It pastes into a rich-text editor and a plain textarea and checks that nothing sensitive reaches the box. It also checks that an AI reply shows real values, that Escape cancels, and that names come back from a fake LM Studio server. It then switches to automatic mode, checks the popup's map and restore box, and confirms that turning the extension off stops it.

Run `npm run zip` after changing anything in `extension/` to rebuild the download.

## Limits

- It catches pastes, not text you type by hand.
- Without the local model, it can't recognize a person's name unless it's on your list.
- Chat sites change their editors often. If pasting stops working on one, the fix is usually in `editableOf` in `content.js`.

## License

MIT. Built by [Iseet Panja](https://www.linkedin.com/in/iseetpanja/).
