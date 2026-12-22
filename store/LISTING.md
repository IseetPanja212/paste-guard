# Veil: answers for the Microsoft Store form

Copy each answer into the matching box in Partner Center.

## Name
Reserved: **Veil Text**

## Pricing and availability
All markets, public, **Free**.

## Properties
- **Category:** Productivity
- **Does it access, collect or transmit personal information?** Yes (it opens files that can contain it, even though it never sends them to you)
- **Privacy policy:** https://iseetpanja212.github.io/veil/privacy.html
- **Website:** https://iseetpanja212.github.io/veil/
- **Support contact:** iseetpanja.work@gmail.com
- **Uses live generative AI?** No

## Age ratings
Choose the utility or productivity type. No violence, no sexual content, no gambling, no purchases, no chat between users, no sharing of location. It has no AI in it.

## Packages
Upload `Veil.msix`. Desktop only.

**Why it needs runFullTrust:**

> This is a standard desktop app (Win32, written in Python) packaged as MSIX, so it needs runFullTrust to start. It opens files people choose, saves safe copies to Documents, and reads and writes the clipboard so an AI reply can be filled back in. It installs no drivers or services and never asks for administrator rights.

## Store listing (English, United States)
**Short description**

> Use AI on private files without giving away the names. Veil hides them, then puts them back in the answer.

**Description**

```
Use AI on private files without giving away the names.

Veil Text makes a safe copy of a file or some text before you paste it into an AI chat. Names, emails, phone numbers, addresses, account numbers and passwords become stand-ins like PERSON_1. When the AI replies, Veil puts the real details back.

First time here? A one-minute tour takes a sample note there and back, so you can see it work before you open a file of your own.

See exactly what the AI will see
Your original sits behind frosted glass, next to the safe copy. Move your mouse over it to peek.

You have the last word
Look through everything Veil hid. Show an item again, or hide something extra, with one click.

Tell it once
Add clients, projects and code names to your always-hide list. Give each client a key and they keep the same stand-in in every file and chat.

Straight to your AI
One button copies the safe text and opens ChatGPT or Claude in your browser.

Please read the safe copy before you paste it. No detector is perfect, and Veil can miss an unusual name.

Works with text, Markdown, CSV, Word and Excel files. In Word files it checks headers, footers and comments too.

Finding and hiding happens on your computer, with no AI and no internet. No account, no server, no tracking.

Good to know: Veil saves a key that matches stand-ins to the real details. Keys are stored inside the app, so uninstalling it removes them. Put your details back before you uninstall. Anyone who uses your Windows account can open them.

Veil is an independent project. It isn't made or endorsed by OpenAI or Anthropic.
```

**Product features** (one per box)

- Ask AI about real work without sharing real names
- Get your answer back with the real details in place
- Catch names, contact details, account numbers and passwords in seconds
- See exactly what the AI will see before you send it
- You have the last word: show or hide anything with one click
- Tell it once: your always-hide list remembers clients and code names
- Keep the same stand-ins for the same client, every time
- Bring your files as they are: text, CSV, Word and Excel
- New here? A one-minute tour gets you going
- Private by design: it all happens on your computer, with no account

**Search terms** (one per box)

- redact
- hide names
- private text
- anonymize
- data privacy
- AI privacy
- personal data

**Screenshots**, from `store/listing`, with captions

1. `1-hide-details.png`: Your file on the left, what the AI sees on the right
2. `2-first-tour.png`: New here? Learn it in a minute
3. `3-put-them-back.png`: The answer comes back with the real names in place
4. `4-always-hide.png`: Tell it once and it never forgets a client
5. `5-day-look.png`: Prefer it bright? Switch to the day look

**Store logos:** `box-art-1080x1080.png`, `poster-720x1080.png`, `logo-300x300.png`

**Copyright:** Copyright 2026 Iseet Panja

## Notes for certification

> No sign-in needed. The first launch plays a five-second intro (press "Skip" to pass it), then offers a one-minute tour on a built-in sample note: press "Show me" and follow the steps to hide the details and put them back. To skip it, choose "Skip", then press "Try it on a sample". The tour shows once and can be replayed from the sidebar. The ChatGPT and Claude buttons only open those sites in the default browser. The app contains no AI and works offline.

