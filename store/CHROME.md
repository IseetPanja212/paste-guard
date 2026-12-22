# Chrome Web Store: Veil

Upload `Veil for the Chrome Web Store.zip`, then copy these answers into the form.

## Store listing

**Title** and **summary** come from the extension itself.

**Description**

```
Use AI on real work without giving away names.

When you paste into ChatGPT, Claude, Gemini, Copilot or Perplexity, Veil catches the names, emails, phone numbers and keys first. The AI gets stand-ins like [CLIENT_1]. Paste its answer into Veil and the real details come back.

SEE IT FIRST
A small panel lists everything Veil is about to hide. Untick anything you're happy to share.

TELL IT ONCE
Add clients, projects and code names to your list, and Veil hides them every time.

SAME NAME, SAME STAND-IN
The AI can still follow who did what, because each name keeps its own stand-in.

WHAT IT FINDS
Emails, phone numbers, street addresses, passwords and API keys, payment cards, Social Security numbers, dates of birth, bank and ID numbers, IP addresses, and anything on your list. If you run LM Studio or Ollama on your computer, your own model can look for people's names too.

PRIVATE BY DESIGN
The work happens in your browser. No account, no tracking, no server. The list of hidden details is wiped when you close Chrome.

GOOD TO KNOW
No detector is perfect, so look over the text before you send it. Without your list or a local model, Veil can't tell that a word is somebody's name. It checks text you paste, not text you type or files you upload.

Free and open source. There's a Windows app too, for Word and Excel files. Veil is independent and isn't made or endorsed by OpenAI, Anthropic, Google, Microsoft or Perplexity.
```

**Category:** Privacy & Security
**Language:** English

**Pictures** (in `store/chrome`)
- Store icon: `icon128.png`
- Screenshots, in this order: `1-opening`, `2-review`, `3-stand-ins`, `4-put-back`, `5-always-hide`
- Small promo tile: `small-promo-440x280.png`
- Marquee promo tile: `marquee-1400x560.png`

**Website:** https://iseetpanja212.github.io/veil/
**Support:** https://github.com/IseetPanja212/veil/issues

## Privacy

**Single purpose**

> Veil replaces private details in text you paste into AI chat sites with stand-ins, and puts the real details back into the replies.

**Why each permission is needed**

- `storage`: keeps your settings and always-hide list in Chrome, and the current list of hidden details in memory until Chrome closes.
- Sites (ChatGPT, Claude, Gemini, Copilot, Perplexity): Veil has to see the paste on these pages to hide the details before the text lands in the chat box.
- `http://localhost` and `http://127.0.0.1`: only used if you choose to connect LM Studio or Ollama running on your own computer, so your own model can find names.

**Are you using remote code?** No, I am not using remote code.

**Data usage:** tick nothing in the list of data you collect, because nothing is sent to me or anyone working for me. Then read the three statements underneath and tick them yourself if you agree.

**Privacy policy:** https://iseetpanja212.github.io/veil/privacy.html

## Distribution

Free, public, all regions.

## Test instructions

> No account is needed for Veil. Open one of the listed chat sites, click the message box and paste: "Email dana@example.org or call 201-555-0148." A panel lists what will be hidden. Press "Paste with these hidden". To put the details back, copy the text, open Veil from the toolbar, paste it under "Put real values back into text" and press Restore.
