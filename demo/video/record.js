// Record the demo video: drives the live console in headless Chromium, following script.json,
// and saves screencast frames plus a timeline of when each line of voiceover starts.
//
//   node demo/video/record.js <voice folder> <out folder>
//
// Needs puppeteer-core and @sparticuz/chromium (or set CHROME to a Chrome binary), and the console server
// running on 127.0.0.1:8765 (python3 demo/console/server.py).
const fs = require('fs');
const path = require('path');
const { spawn } = require('child_process');
const puppeteer = require('puppeteer-core');

const HERE = __dirname;
const DEMO = path.dirname(HERE);
const script = JSON.parse(fs.readFileSync(path.join(HERE, 'script.json'), 'utf8'));
const [voiceDir, outDir] = process.argv.slice(2);
const lengths = JSON.parse(fs.readFileSync(path.join(voiceDir, 'lengths.json'), 'utf8'));
const framesDir = path.join(outDir, 'frames');
fs.mkdirSync(framesDir, { recursive: true });

const sleep = ms => new Promise(r => setTimeout(r, ms));
const now = () => Date.now() / 1000;
const font = f => fs.readFileSync(f).toString('base64');

const FONTS = `
@font-face{font-family:V;src:url(data:font/otf;base64,${font('/usr/share/fonts/opentype/inter/Inter-Regular.otf')})}
@font-face{font-family:V;font-weight:500;src:url(data:font/otf;base64,${font('/usr/share/fonts/opentype/inter/Inter-Medium.otf')})}
@font-face{font-family:V;font-weight:700;src:url(data:font/otf;base64,${font('/usr/share/fonts/opentype/inter/Inter-Bold.otf')})}
@font-face{font-family:M;src:url(data:font/ttf;base64,${font('/usr/share/fonts/truetype/dejavu/DejaVuSansMono.ttf')})}
body,.btn,input{font-family:V,sans-serif!important}
pre,.chip,input[type=text]{font-family:M,monospace!important}
pre{font-size:12.5px!important}
#vbadge{position:fixed;top:14px;right:16px;z-index:50;background:#111;color:#f1eee9;font:500 13px V,sans-serif;padding:7px 12px;border-left:4px solid #c8371e}
#vover{position:fixed;inset:0;z-index:60;display:none}
#vover.card{display:flex;flex-direction:column;justify-content:center;padding:0 96px;background:#e7e4df;color:#111}
#vover.card h1{font:700 76px/1.02 V,sans-serif;margin:0 0 18px}
#vover.card p{font:400 26px/1.35 V,sans-serif;margin:0 0 10px;max-width:none}
#vover.card .k{color:#c8371e;font-weight:500}
#vover.card .s{font-size:18px;color:#5b5650;margin-top:28px}
#vover.term{display:block;background:#121110;color:#e9e5de;padding:28px 36px}
#vover.term pre{background:none;padding:0;font-size:13px!important;line-height:1.45;white-space:pre-wrap}
#vover.term .p{color:#7fe0a2}
`;

const CARDS = {
  title: `<p class="k">Presented by The Knowledge Crib</p><h1>AI Advisor</h1><p>Builds only what your coding agent gets wrong.</p><p>A live, end-to-end run on Northwind Freight, an invented company.</p>`,
  end: `<p class="k">Presented by The Knowledge Crib</p><h1>AI Advisor</h1><p>Build only what your coding agent gets wrong.</p><p>github.com/vishalc412/ai-advisor</p><p class="s">Northwind Freight, its people and data are invented. Trial and comparison runs were made by hand on 22 December 2026 and graded against the shipped tests; every other step ran live.</p>`,
};

async function main() {
  const chromium = require('@sparticuz/chromium');
  const exe = process.env.CHROME || await chromium.executablePath();
  const browser = await puppeteer.launch({ executablePath: exe, args: [...chromium.args, '--window-size=1280,720'],
    headless: true, defaultViewport: { width: 1280, height: 720 } });
  const page = await browser.newPage();
  await page.goto('http://127.0.0.1:8765/', { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => document.querySelectorAll('#scenes button').length === 6, { timeout: 120000 });
  await page.addStyleTag({ content: FONTS });
  await page.evaluate(() => {
    const b = document.createElement('div'); b.id = 'vbadge'; b.textContent = 'Live on this machine · Northwind Freight is invented';
    const o = document.createElement('div'); o.id = 'vover';
    document.body.append(b, o);
  });
  await sleep(800);

  const cdp = await page.createCDPSession();
  const frames = [];
  cdp.on('Page.screencastFrame', async f => {
    const name = 'f' + String(frames.length).padStart(6, '0') + '.jpg';
    fs.writeFileSync(path.join(framesDir, name), Buffer.from(f.data, 'base64'));
    frames.push({ name, t: f.metadata.timestamp });
    try { await cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }); } catch (e) { /* closing */ }
  });
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 88, maxWidth: 1280, maxHeight: 720, everyNthFrame: 1 });
  const t0 = now();
  const timeline = [];

  const clickText = sel => page.evaluate(s => document.querySelector(s).click(), sel);
  const count = () => page.evaluate(() => +(document.getElementById('count').textContent.split(' ')[0] || 0));
  const scrollTo = what => page.evaluate(w => {
    const el = w === 'top' ? document.body : w === 'lock' ? document.getElementById('cmd').closest('.band')
      : w === 'figs' ? document.getElementById('figs').closest('.band') : document.getElementById('mode');
    const y = w === 'top' ? 0 : el.getBoundingClientRect().top + scrollY - 16;
    scrollTo({ top: y, behavior: 'smooth' });
  }, what);

  const acts = {
    async scroll(w) { await scrollTo(w); await sleep(700); },
    async scene(i) {
      await page.evaluate(i => document.querySelector(`#scenes button[data-i="${i}"]`).click(), i);
      await scrollTo('scene'); await sleep(600);
    },
    async play() {
      await clickText('#play');
      await page.waitForFunction(() => /ran just now|stopped/.test(document.getElementById('mode').textContent), { timeout: 120000 });
      await sleep(150);
      if (await page.evaluate(() => document.getElementById('play').textContent === 'Pause')) await clickText('#play');
    },
    async step(n) {
      while (await count() < n + 1) { await clickText('#next'); await sleep(420); }
      await page.evaluate(n => {
        const s = document.querySelectorAll('#steps .step')[n].getBoundingClientRect();
        const floor = document.getElementById('mode').getBoundingClientRect().top + scrollY - 16;
        const room = innerHeight - 120;
        const y = s.height > room ? s.top + scrollY - 20 : s.bottom + scrollY - room;
        scrollTo({ top: Math.max(floor, y), behavior: 'smooth' });
      }, n);
      await sleep(700);
    },
    async scrollby(px, secs) {
      const n = Math.max(1, Math.round(secs * 10));
      for (let i = 0; i < n; i++) { await page.evaluate(d => scrollBy(0, d), px / n); await sleep(100); }
    },
    async lock(command) {
      await page.evaluate(() => { document.getElementById('cmd').value = ''; });
      await page.type('#cmd', command, { delay: 28 });
      await sleep(250);
      const before = await page.evaluate(() => document.getElementById('lr').textContent + document.getElementById('lv').textContent);
      await clickText('#try');
      await page.waitForFunction(b => document.getElementById('lr').textContent + document.getElementById('lv').textContent !== b
        || true, { timeout: 5000 }, before);
      await sleep(900);
    },
    async run() {
      const pre = 'vterm';
      await page.evaluate(id => { document.getElementById(id).textContent = ''; }, pre);
      const child = spawn('python3', [path.join(DEMO, 'run_demo.py'), '--workspace', path.join(outDir, 'terminal-run')],
        { env: { ...process.env, PYTHONUNBUFFERED: '1', NO_COLOR: '1' } });
      let buf = '';
      const flush = async () => {
        if (!buf) return; const chunk = buf; buf = '';
        await page.evaluate((id, c) => { const p = document.getElementById(id); p.textContent += c; scrollTo(0, document.body.scrollHeight);
          const o = document.getElementById('vover'); o.scrollTop = o.scrollHeight; }, pre, chunk);
      };
      child.stdout.on('data', d => { buf += d.toString(); });
      const timer = setInterval(flush, 120);
      await new Promise(r => child.on('close', r));
      clearInterval(timer); await flush();
    },
  };

  async function view(v) {
    if (v.startsWith('card:')) {
      await page.evaluate(html => { const o = document.getElementById('vover'); o.className = 'card'; o.innerHTML = html; o.style.display = 'flex'; },
        CARDS[v.slice(5)]);
    } else if (v === 'terminal') {
      await page.evaluate(() => { const o = document.getElementById('vover'); o.className = 'term'; o.style.display = 'block'; o.style.overflow = 'hidden';
        o.innerHTML = '<pre><span class="p">northwind-demo $</span> python3 demo/run_demo.py\n<span id="vterm"></span></pre>'; });
    } else {
      await page.evaluate(() => { const o = document.getElementById('vover'); o.style.display = 'none'; o.className = ''; });
    }
  }

  for (const seg of script.segments) {
    await view(seg.view);
    await page.evaluate(t => { document.getElementById('vbadge').textContent = t; document.getElementById('vbadge').style.display = t ? 'block' : 'none'; },
      seg.id === 's4' ? 'Comparison runs made by hand · graded against the shipped tests'
        : seg.view === 'console' || seg.view === 'terminal' ? 'Live on this machine · Northwind Freight is invented' : '');
    for (let i = 0; i < seg.lines.length; i++) {
      const key = `${seg.id}-${String(i).padStart(2, '0')}`;
      const start = now();
      timeline.push({ key, start: start - t0, say: seg.lines[i].say });
      for (const [name, ...args] of seg.lines[i].act) await acts[name](...args);
      const left = lengths[key] + 0.45 - (now() - start);
      if (left > 0) await sleep(left * 1000);
    }
    await sleep(seg.view.startsWith('card') ? 900 : 400);
  }
  await sleep(1200);
  const t1 = now();
  await cdp.send('Page.stopScreencast');
  await sleep(300);
  fs.writeFileSync(path.join(outDir, 'timeline.json'), JSON.stringify({ t0, t1, frames, lines: timeline }, null, 1));
  console.log('frames', frames.length, 'seconds', (t1 - t0).toFixed(1));
  await browser.close();
}

main().catch(e => { console.error(e); process.exit(1); });
