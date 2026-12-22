// Veil's opening: the object comes apart, shows what's inside, then locks back together.
'use strict';
const Opening = (() => {
const cl=(x)=>Math.max(0,Math.min(1,x)),mix=(a,b,k)=>a+(b-a)*k;
const io=(t,a,b)=>{const x=cl((t-a)/(b-a));return x<.5?4*x*x*x:1-Math.pow(-2*x+2,3)/2},out=(t,a,b)=>1-Math.pow(1-cl((t-a)/(b-a)),4);
const back=(t,a,b)=>{const x=cl((t-a)/(b-a))-1;return x<=-1?0:1+2.2*x*x*x+1.2*x*x};
const el=(p,c,h='')=>{const e=document.createElement('div');e.className=c;e.innerHTML=h;p.append(e);return e};
// ---------- Veil
function veil(st){
  const iso=st.querySelector('.iso');
  const n=(a,b)=>`<span class="n">${a}<i>${b}</i></span>`,H=`Hi team,<br><br>Notes from the call with ${n('Dana Whitfield','PERSON_1')} at ${n('Northwind Health','CLIENT_1')}.<br><br>She wants ${n('Project Falcon','PROJECT_1')} live by spring. Reach her at ${n('(201) 555-0148','PHONE_1')} this week.`;
  const A=el(iso,'L sheet doc',H.replace(/<i>.*?<\/i>/g,'')),G=el(iso,'L sheet glass'),C=el(iso,'L sheet safe',H),nm=[...A.querySelectorAll('.n')],ch=[...C.querySelectorAll('i')];
  const tg=['Your file stays here','Veil hides the names','All the AI sees'].map((s)=>el(st,'tag',s)),Ls=[A,G,C];
  return(t,mx,my)=>{
    const ex=io(t,1.6,3)*(1-io(t,5,6.3)),gl=io(t,.5,1.5),hide=io(t,1,1.8),chip=cl((t-1.7)/.7);
    iso.style.transform=`translate(${-95*ex}px,0) rotateX(${mix(12,56,ex)-my*14}deg) rotateY(${mix(-16,0,ex)+mx*18}deg) rotateZ(${mix(2,-34,ex)}deg) scale(${mix(1,.8,ex)})`;
    A.style.transform=`translateZ(${-ex*190}px)`;G.style.transform=`translate(${(1-gl)*430}px,0) translateZ(${3+ex*20}px)`;G.style.opacity=gl;C.style.transform=`translateZ(${6+ex*225}px)`;
    nm.forEach(e=>e.style.filter=hide?`blur(${hide*5*(1-ex)}px)`:'none');C.style.borderColor=`rgba(188,211,255,${ex*.6})`;C.style.color=`rgba(233,237,243,${ex*.92})`;
    ch.forEach((e,i)=>{const k=cl(chip*2-i*.25);e.style.opacity=k;e.style.transform=`scale(${mix(.7,1,k)})`});
    const la=cl((ex-.85)/.15),f=st.getBoundingClientRect(),z=f.width/750;
    tg.forEach((e,i)=>{const r=Ls[i].getBoundingClientRect();e.style.opacity=la;e.style.transform=`translate(${Math.min(734-e.offsetWidth,(r.right-f.left)/z-4)}px,${(r.top-f.top+r.height*.6)/z}px)`});
  }}

const LOOK = `*{box-sizing:border-box}:host{display:block}.fit{position:relative;width:100%}.stage{position:absolute;left:0;top:0;height:630px;transform-origin:0 0}.obj{position:absolute;right:0;top:0;width:750px;height:630px}
.txt{position:absolute;left:64px;top:0;height:630px;width:430px;display:flex;flex-direction:column;justify-content:center;z-index:5;pointer-events:none}
.nm{font:700 30px Fam;margin-bottom:22px}.txt h2{font:700 54px/1.03 Fam;letter-spacing:-1.2px;margin:0 0 20px;text-wrap:balance}.txt p{margin:0;font-size:20px}
canvas{position:absolute;left:0;top:0;width:750px;height:630px}
.scene{position:absolute;right:0;top:0;width:720px;height:630px;perspective:1700px}
.iso,.iso .L{position:absolute;transform-style:preserve-3d}.iso{left:50%;top:50%}
.tag{position:absolute;left:0;top:0;font:600 17px Pub;white-space:nowrap;opacity:0;pointer-events:none;z-index:6}
.veil{background:radial-gradient(circle at 70% 45%,#1d2735,#0d1015 65%);color:#e9edf3}.veil .txt p{color:#b8c1cd}.veil .tag{color:#d5e2fb}
.veil .sheet{left:-190px;top:-235px;width:380px;height:470px;border-radius:8px;padding:40px 36px;font:400 22px/38px News}
.veil .doc{background:#f7f8f6;color:#20262e;box-shadow:0 0 90px 10px rgba(0,0,0,.5)}.veil .glass{background:linear-gradient(130deg,rgba(214,230,255,.34),rgba(150,180,225,.12) 45%,rgba(214,230,255,.26));border:1.5px solid rgba(225,236,255,.65)}
.veil .doc{border:1.5px solid transparent;background-clip:padding-box}.veil .safe{color:transparent;border:1.5px dashed rgba(188,211,255,0)}.veil .n{position:relative;white-space:nowrap}.veil .safe .n i{position:absolute;inset:-3px -3px;display:flex;align-items:center;justify-content:center;border-radius:5px;background:#0d1420;color:#e8f0ff;font:400 17px/1 Mono;box-shadow:0 0 0 1.5px #bcd3ff}`;
const about = {"name": "Veil", "line": "Use AI without giving away names.", "sub": "Hides them, then puts them back", "bg": "radial-gradient(circle at 70% 45%,#1d2735,#0d1015 65%)", "dark": true, "from": 0.3, "to": 6.4, "speed": 1.2, "still": 4};
// One moving picture, drawn from a clock, so it can be played, paused or photographed at any moment.
// card: with the headline beside it (the app's intro, link pictures, videos). Without: the object alone (the website).
return function Opening(host, { card = false } = {}) {
  const W = card ? 1200 : 750, root = host.attachShadow({ mode: 'open' }), sheet = new CSSStyleSheet();
  sheet.replaceSync(LOOK); root.adoptedStyleSheets = [sheet];
  root.innerHTML = `<div class="fit"><div class="stage veil">${card ? `<div class="txt"><b class="nm">${about.name}</b><h2>${about.line}</h2><p>${about.sub}</p></div>` : ''}<div class="obj" aria-hidden="true"><div class="scene"><div class="iso"></div></div></div></div></div>`;
  const fit = root.querySelector('.fit'), stage = root.querySelector('.stage'), obj = root.querySelector('.obj');
  fit.style.aspectRatio = `${W}/630`; stage.style.width = W + 'px'; stage.style.background = 'none';
  const draw = veil(obj);
  let t = 0, mx = 0, my = 0, tx = 0, ty = 0, on = true, run = null, raf = 0, last = 0;
  const paint = () => draw(t, mx, my);
  const size = () => { stage.style.transform = `scale(${fit.clientWidth / W})`; paint(); };
  new ResizeObserver(size).observe(fit);
  new IntersectionObserver((e) => { on = e[0].isIntersecting; if (on) wake(); }).observe(fit);
  function tick(now) {
    const d = Math.min(0.05, (now - last) / 1000); last = now; raf = 0;
    if (run) { t += d * run.speed; if (t >= run.to) { t = run.to; const r = run; run = null; r.done?.(); } }
    mx += (tx - mx) * 0.08; my += (ty - my) * 0.08; paint();
    if (on && (run || Math.abs(tx - mx) + Math.abs(ty - my) > 0.002)) raf = requestAnimationFrame(tick); // rest when nothing moves
  }
  function wake() { if (!raf) { last = performance.now(); raf = requestAnimationFrame(tick); } }
  const area = card ? window : fit;
  area.addEventListener('pointermove', function move(e) { if (!fit.isConnected) { area.removeEventListener('pointermove', move); return; } const r = fit.getBoundingClientRect(); tx = (e.clientX - r.left) / r.width - 0.5; ty = (e.clientY - r.top) / r.height - 0.5; wake(); });
  fit.addEventListener('pointerleave', () => { tx = ty = 0; wake(); });
  Opening.ready.then(size);
  return {
    get t() { return t; },
    seek(x) { run = null; t = x; paint(); },
    play({ from = about.from, to = 8.6, speed = 1, done } = {}) { t = from; run = { to, speed, done }; wake(); },
  };
};
})();
Opening.about = {"name": "Veil", "line": "Use AI without giving away names.", "sub": "Hides them, then puts them back", "bg": "radial-gradient(circle at 70% 45%,#1d2735,#0d1015 65%)", "dark": true, "from": 0.3, "to": 6.4, "speed": 1.2, "still": 4};
Opening.ready = Promise.all([["Fam", 700, "familjen-grotesk-latin-700-normal"], ["Pub", 400, "public-sans-latin-400-normal"], ["Pub", 600, "public-sans-latin-600-normal"], ["News", 400, "newsreader-latin-400-normal"], ["Mono", 400, "ibm-plex-mono-latin-400-normal"]].map(([n, w, f]) => { const x = new FontFace(n, `url(fonts/${f}.woff2)`, { weight: String(w) }); document.fonts.add(x); return x.load().catch(() => {}); }));
