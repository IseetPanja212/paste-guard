// Veil's first-run walkthrough, on the sample note. coach.js runs it.
'use strict';
const Tour = (() => {
  const pane = (id) => $(id).closest('.pane'), screen = (v) => { if (S.view !== v) go(v); };
  const row = (label) => [...document.querySelectorAll('#items .it')].find((n) => n.dataset.k.startsWith(label));
  // the stand-ins are read from the sample itself, because a client's key can number them differently
  const ph = (label) => { const it = S.r && S.r.items.find((x) => x.ph.startsWith(label)); return it ? `[${it.ph}]` : ''; };
  const reply = () => { screen('restore'); $('keysel').value = 'session';
    if (!$('reply').value) $('reply').value = `Summary of the call\n\n${ph('CLIENT')} wants the data migration signed off before ${ph('PROJECT')} goes live.\n\nNext step: email ${ph('PERSON')} at ${ph('EMAIL')} to agree a date.`;
    check(); };
  return Coach({
    welcome: { h: 'Use AI without giving away names', p: 'We\'ll hide the private details in a sample call note, send it to an AI, and put the details back in the answer. It takes a minute.' },
    async begin() { go('hide'); showEmpty(); $('reply').value = ''; S.keep = []; await run(api().open_sample()); return !!S.r; },
    steps: [
      { at: () => pane('odoc'), before: () => { screen('hide'); setTimeout(() => { if (S.r) focus(S.r.items[0].ph); }, 700); }, h: 'This is your file, under frosted glass', p: 'It stays on this computer. Move your mouse over the page to peek.' },
      { at: () => pane('stx'), before: () => { screen('hide'); focus(null); }, h: 'This is all the AI gets', p: 'Names, emails and keys became stand-ins like PERSON_1. The story still makes sense without them.' },
      { at: () => row('ADDRESS'), click: () => row('ADDRESS')?.querySelector('.keep'), skip: () => !row('ADDRESS'), before: () => screen('hide'), h: 'You have the last word', p: "Veil lists everything it hid. Happy for the AI to see the address? Click Show next to it." },
      { at: () => [$('copy'), $('to-chatgpt'), $('to-claude')], before: () => screen('hide'), h: 'Send it off', p: 'Copy the safe text and paste it anywhere, or open ChatGPT or Claude from here.' },
      { at: () => pane('reply'), before: reply, h: 'The answer comes back in code', p: 'We\'ve pasted in a sample reply. It talks about stand-ins, because that\'s all the AI ever saw.' },
      { at: () => $('putback'), click: true, before: reply, h: 'Swap the real details back in', p: 'Only your computer knows who PERSON_1 is. Click Put details back.' },
      { at: () => pane('rtx'), before: () => screen('restore'), h: 'Done, and nobody else saw the names', p: 'Copy it and send it. The AI did the writing without learning who it was about.' },
      { at: () => pane('odoc'), before: () => { go('hide'); showEmpty(); }, h: 'Your turn', p: 'Drop in a Word, Excel or text file, or paste some text. Always read the safe copy before you share it, because Veil can miss an unusual name.', last: 'Open a file', stay: 'Not right now' },
    ],
    open: () => $('open').click(),
    finished: () => { $('reply').value = ''; $('rtx').innerHTML = '<p class="muted-p">The finished text shows up here, with the real details marked.</p>'; $('rcopy').disabled = true; $('r-hint').textContent = ''; go('hide'); showEmpty(); },
  });
})();
$('tour').onclick = () => Tour.start();
