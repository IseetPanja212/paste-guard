# Veil: answers for the Microsoft Store form

Copy each answer into the matching box in Partner Center.

## Name
First choice: **Veil**. If it's taken: Veil Text, Veil Private Copy. The Store rejects names with extra keywords in them, so keep it short.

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

> Hide names and private details in a file before you give it to an AI, then put them back in the reply.

**Description**

```
Veil makes a safe copy of a file or some text before you paste it into an AI chat. Names, emails, phone numbers, addresses, account numbers and passwords become stand-ins like PERSON_1. When the AI replies, Veil puts the real details back.

No detector is perfect, and Veil can miss an unusual name. Always read the safe copy before you paste it.

What you get:
Your original behind frosted glass, with a lens to peek through, beside exactly what the AI will see.
A list of everything hidden. Show an item again or hide something extra with one click.
Your own always-hide list for clients, projects and code names.
One key per client, so the same client keeps the same stand-in in every file and chat.
A button that copies the safe text and opens a new AI chat in your browser.

It reads text, Markdown, CSV, Word and Excel files. In Word files it checks headers, footers and comments too.

Finding and hiding happens on your computer, with no AI and no internet. There is no account, no server and no tracking.

Veil saves a key that matches stand-ins to the real details. Keys are stored inside the app, so uninstalling it removes them. Put your details back before you uninstall. Anyone who uses your Windows account can open them.
```

**Product features** (one per box)

- Hides names, contact details, account numbers and passwords
- Puts the real details back into the AI's reply
- Reads text, CSV, Word and Excel files
- Your own always-hide list
- The same stand-ins for the same client every time
- Works on your computer, with no account

**Search terms** (one per box)

- redact
- hide names
- private text
- anonymize
- data privacy
- AI privacy
- personal data

**Screenshots**, from `store/listing`, with captions

1. `1-hide-details.png`: Your file, and exactly what the AI will see
2. `2-day-look.png`: The day look
3. `3-put-them-back.png`: The AI's reply with the real details back
4. `4-always-hide.png`: Your own list of things to hide

**Store logos:** `box-art-1080x1080.png`, `poster-720x1080.png`, `logo-300x300.png`

**Copyright:** Copyright 2026 Iseet Panja

## Notes for certification

> No sign-in needed. Open the app and press "Try it on a sample". Press "Copy safe text", then choose "Put them back" on the left, paste text containing [PERSON_1] and [CLIENT_1], and press "Put details back". The ChatGPT and Claude buttons only open those sites in the default browser. The app contains no AI.
