export default {
  name: 'Veil', title: 'Veil, running in your browser', site: 'https://iseetpanja212.github.io/veil/try.html', icon: 'favicon.png',
  description: 'The Veil app in a browser tab. Names, emails, phone numbers and keys become stand-ins before you paste anything into an AI. Nothing is uploaded.',
  store: 'https://apps.microsoft.com/detail/9NB2X6P76F3V', ui: 'desktop/ui/',
  csp: "default-src 'none'; script-src 'self'; style-src 'self' 'unsafe-inline'; img-src 'self' data:; font-src 'self'; connect-src 'self'; base-uri 'none'; form-action 'none'",
  words: [['Nothing leaves this PC</b>Safe copies go in Documents\\Veil. Keys stay in a private folder on this PC', 'Nothing leaves this tab</b>Your files, clients and keys are gone when you close it']],
};
