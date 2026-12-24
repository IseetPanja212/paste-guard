# Veil: hide client details before you paste into AI

[![Tests](https://github.com/IseetPanja212/veil/actions/workflows/tests.yml/badge.svg)](https://github.com/IseetPanja212/veil/actions/workflows/tests.yml)

A free Chrome extension that hides client names, emails, phone numbers, API keys and anything else on your own list before you paste into ChatGPT, Claude or Gemini. The AI sees placeholders like `[CLIENT_1]`. Paste its reply back into Veil to get the real values.

**Try the live demo:** https://iseetpanja212.github.io/veil/ (it runs the same detection code in the page, so you don't need to install anything)

<img src="docs/panel.png" alt="The review panel listing five items Veil will hide, each with its placeholder" width="434">

## Why I built it

People paste real work into AI chat tools every day: client emails, meeting notes, project updates. A lot of that includes names, contact details and the occasional API key. Most companies' AI policies say not to do this, but nothing in the chat box stops you. Veil sits in that gap. It doesn't block AI use. It makes the safe version of it the easy one.

## What it does

- **Catches pastes** into the chat box on ChatGPT, Claude, Gemini, Copilot and Perplexity.
- **Finds sensitive data three ways:**
  - Pattern rules for emails, phone numbers, API keys and tokens (OpenAI, Anthropic, AWS, GitHub, Slack, Google, JWTs), payment card numbers (checked with the Luhn algorithm so random numbers don't trigger), Social Security numbers, IP addresses and street addresses.
  - Your own always-hide list, like `Acme Health = CLIENT` or `Project Falcon = CODENAME`.
  - Optionally, the AI model on your own computer through LM Studio or Ollama, which finds people's and companies' names. Anything it suggests is kept only if that exact text is in what you pasted, so a model mistake can't add junk.
- **Lets you review** each item in a small panel before it pastes, or hides everything automatically if you prefer.
- **Keeps placeholders consistent.** The same value gets the same placeholder for the whole session, so the AI can still follow who is who.
- **Gives you the real values back.** Paste the AI's reply into the box in the popup. You can also have them shown right in the chat, which is off by default (see Privacy).

## Windows app

![Veil for Windows: the original file behind frosted glass with a clear lens, the safe copy with stand-ins like PERSON_1, and the list of hidden details](docs/desktop-app.png)

**[Get Veil from the Microsoft Store](https://apps.microsoft.com/detail/9NB2X6P76F3V)**. It's free, and it's called Veil Text there. Drop in a text, Markdown, CSV, Word or Excel file, or paste text. Names, emails, phone numbers, addresses, card numbers and keys become stand-ins like PERSON_1. Your original sits behind frosted glass, and you can move over it to peek, or hover a stand-in to see what it replaced. Copy the safe text into your AI, then paste its reply under "Put them back" to get the real details back. Safe copies are saved in Documents\Veil. Their keys, which hold the real values, stay in `%LOCALAPPDATA%\Veil\keys`, because Documents is often copied to OneDrive. Add project names and anything else that's yours under "Always hide".

The first time you open it, a one-minute tour walks you through a sample note, from hiding the details to putting them back. It shows once, and "Take the one-minute tour" in the sidebar brings it back.

- **Finds names without being told.** Built-in name lists (US Census and others) plus the words around a name ("Dr.", "Hi", "From:", "LLC") pick out people and companies, with no AI model and no internet. Once it knows "Dana Whitfield", a later "Dana" becomes `[PERSON_1_FIRST]`, so the AI still knows who is who. On 40 varied names it had never been tested on, it hid 39. It can miss an unusual name, so read the safe copy before you paste it.
- **Asks when it isn't sure.** Phrases that might be private show up under "Still visible", with a Hide button for this file and an Always button for every file.
- **Hides what follows a label:** passwords, PINs, account and policy numbers, dates of birth, IBANs.
- **Reads all of a Word file,** including headers, footers and comments, where names often hide.

- **Edit before you send.** Press "Lift the frost to edit" (or double-click the frosted text) to change your original. The safe copy updates as you type.
- **Open in ChatGPT or Claude.** Type your question, press a button, and Veil copies the question and safe text together and opens a new chat. Short text goes straight into the message box; longer text is pasted with Ctrl+V.
- **Bring the reply back.** When you copy the AI's answer and switch back to Veil, it offers to put the real details back in one click. It copes with the ways AIs change stand-ins, such as `**PERSON_1**` or `[Person 1]`.
- **One key per client.** Pick a client in the sidebar and Northwind Health stays CLIENT_1 in every file and every chat, so the AI doesn't get muddled across pastes. The client's key also works under "Put them back".

You don't need to install anything.

## Scrubbing files with Python

Sometimes the thing you want to share is a file, not a paste: a CSV export, meeting notes, a log. `python/paste_guard.py` uses the same rules and placeholders as the extension, with no dependencies.

```
python python/paste_guard.py mask clients.csv --columns name,email,notes --terms terms.txt
python python/paste_guard.py mask notes.txt --terms terms.txt --map clients.map.json
python python/paste_guard.py restore ai-reply.txt --map clients.map.json
```

- Add `--names` to find people and companies with the built-in name lists.
- `mask` writes `name.masked.ext` and a `name.map.json` placeholder map. Keep the map private, since it holds the real values.
- For a CSV, `--columns` scrubs only the columns you name, so IDs and numbers stay usable.
- Pass the same `--map` to several files and the same client keeps the same placeholder in all of them.
- `restore` puts the real values back into whatever the AI tool gives you.

A parity test runs the extension's JavaScript engine and the Python version on the same text and checks that they find the same things in the same places.

## Privacy

**One setting to know about:** "Show me the real values in the chat" writes them into the chat page, where the site's own code can read them. It's off unless you switch it on. The private way is to paste the reply into Veil's box.

- The extension only runs on the chat sites listed in `manifest.json` and only acts on text you paste.
- It makes no network requests except, if you turn the model option on, to `localhost`. The extension's Content Security Policy blocks every other address.
- The placeholder map is kept in `chrome.storage.session`, which lives in memory and is cleared when Chrome closes. Your settings and always-hide list are kept locally in `chrome.storage.local`.
- No analytics and no tracking.

## Install

1. Download [paste-guard-extension.zip](https://iseetpanja212.github.io/veil/paste-guard-extension.zip) and unzip it.
2. Open `chrome://extensions` and turn on **Developer mode**.
3. Click **Load unpacked** and choose the `extension` folder.
4. Pin Veil and add your client names in the popup.

**Local model (optional).** LM Studio: start the server from the Developer tab, then click Connect in the popup. Ollama: set `OLLAMA_ORIGINS=chrome-extension://*`, restart Ollama, then connect.

## How it's built

| Path | What it does |
| --- | --- |
| `extension/lib/detect.js` | The detection engine: rules, your list, model results, overlap handling, masking and restoring. The extension, the demo page and the tests all share this one file. |
| `extension/content.js` | Catches the paste, shows the review panel in a Shadow DOM so the chat site's styles can't break it, inserts the masked text through the editor's own input handling, and, if you switch it on, shows real values in replies |
| `extension/background.js` | Default settings, and the only part that talks to your local model. The chat sites' own security rules block localhost from content scripts. |
| `extension/popup.*` | Settings, the list of what's been hidden, and the restore box |
| `index.html` | The website |
| `try.html`, `web/` | The app in a browser tab. `try.html` is made from the app's own page by `tools/make-try.mjs`; `web/engine.js` gives the same answers as the Python side |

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
