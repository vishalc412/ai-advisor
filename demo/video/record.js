// Record the demo video: drives the live console in headless Chromium, following script.json,
// and saves screencast frames plus a timeline of when each line of voiceover starts.
//
//   node demo/video/record.js <voice folder> <out folder> <folder with castA.json and castB.json from cast.py>
//
// Needs puppeteer-core, @xterm/xterm, and @sparticuz/chromium (or set CHROME to a Chrome binary), and the console server
// running on 127.0.0.1:8765 (python3 demo/console/server.py).
const fs = require('fs');
const path = require('path');
const puppeteer = require('puppeteer-core');

const HERE = __dirname;
const script = JSON.parse(fs.readFileSync(path.join(HERE, 'script.json'), 'utf8'));
const [voiceDir, outDir, castDir] = process.argv.slice(2);
const xterm = path.dirname(path.dirname(require.resolve('@xterm/xterm')));
const lengths = JSON.parse(fs.readFileSync(path.join(voiceDir, 'lengths.json'), 'utf8'));
const framesDir = path.join(outDir, 'frames');
fs.mkdirSync(framesDir, { recursive: true });

const GAP = 0.2; // seconds of quiet between two spoken lines, also between use cases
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
#vbadge{position:fixed;top:14px;right:16px;z-index:70;background:#111;color:#f1eee9;font:500 13px V,sans-serif;padding:7px 12px;border-left:4px solid #c8371e}
#vover{position:fixed;inset:0;z-index:60;display:none}
#vover.card{display:flex;flex-direction:column;justify-content:center;padding:0 96px;background:#e7e4df;color:#111}
#vover.card h1{font:700 76px/1.02 V,sans-serif;margin:0 0 18px}
#vover.card p{font:400 26px/1.35 V,sans-serif;margin:0 0 10px;max-width:none}
#vover.card .k{color:#c8371e;font-weight:500}
#vover.card .s{font-size:18px;color:#5b5650;margin-top:28px}
#vover.card table{border-collapse:collapse;font-size:24px;margin-top:14px;max-width:1060px}
#vover.card td{border-top:3px solid #111;padding:14px 28px 14px 0;vertical-align:top;line-height:1.3}
#vover.card h2{font:700 46px/1.1 V,sans-serif;margin:0 0 10px}
#vover.term{display:flex;background:#121110;color:#e9e5de;padding:12px 0 0 14px;gap:26px}
#vterm{width:830px;height:632px;flex:none;overflow:hidden}
#vpanel{flex:1;padding:44px 26px 0 0;font:400 22px/1.38 V,sans-serif}
#vpanel .k{color:#ff8a70;font-weight:500;font-size:17px;margin:0 0 4px}
#vpanel .big{font-weight:700;font-size:33px;line-height:1.15;margin:0 0 26px}
#vpanel p{margin:0 0 22px;max-width:none}
`;

// Narration and panels are checked against the recordings in demo/video/recordings before each build.
// Narration and panels are checked against the recordings in demo/video/recordings before each build.
const CARDS = {
  title: `<p class="k">Presented by The Knowledge Crib</p><h1>AI Advisor</h1><p>Design and build the AI components your coding agent uses.</p><p>Skills · scripts · agents · locks · instruction files</p><p class="s">Five real Claude Code sessions with AI Advisor 0.9.0, on Northwind Freight, an invented company.</p>`,
  end: `<p class="k">Presented by The Knowledge Crib</p><h1>AI Advisor</h1><p>It asks first, then builds only what you need.</p><p>github.com/vishalc412/ai-advisor</p><p>Try it: <b>python3 demo/live.py</b></p><p class="s">Northwind Freight, its people and data are invented. Recorded on 24 December 2026. Priya's lines were written for the video, and the recorder typed “Yes, build it.” in use cases 3 and 5. Waiting time is sped up. AI Advisor's replies are unedited. In use case 3, a general agent ran the trial, as AI Advisor says.</p>`,
};
const UC = (n, name) => `<p class="k">Use case ${n}</p><p class="big">${name}</p>`;
const SAYS = (who, words) => `<p class="k">${who}</p><p>${words}</p>`;
const PANELS = {
  uc1a: UC(1, 'A skill') + SAYS('Priya types', '“Every month someone spends an hour writing our partner release notes. Can you make something for it?”'),
  uc1b: UC(1, 'A skill') + SAYS('AI Advisor', 'Reads last month\'s notes and December\'s pull requests, then asks four questions, each with its guess'),
  uc1c: UC(1, 'A skill') + SAYS('Priya types', '“Someone on the team asks for the draft, checks it and sends it. Go with your pick.”'),
  uc1d: UC(1, 'A skill') + SAYS('Built', 'A partner-release-notes skill. Not tried on December yet, and it says so'),
  uc2a: UC(2, 'A plain script') + SAYS('Priya types', 'The same sentence, in a new session'),
  uc2b: UC(2, 'A plain script') + SAYS('Priya types', '“It has to run on our build server, where no AI is allowed, and give the same output every time. Go with your pick.”'),
  uc2c: UC(2, 'A plain script') + SAYS('Built', 'scripts/release_notes.py and its tests. No AI, no network. It needs one partner line per pull request'),
  uc3a: UC(3, 'An agent') + SAYS('Priya types', '“I want an agent that reviews our database migrations before they merge.”'),
  uc3b: UC(3, 'An agent') + SAYS('Flagged first', 'A comment in a migration telling AI reviewers to approve it. Not followed'),
  uc3c: UC(3, 'An agent') + SAYS('Priya types', '“Go with your pick.”') + SAYS('AI Advisor', 'Three options with costs: a review agent, a SQL linter, or nothing'),
  uc3d: UC(3, 'An agent') + SAYS('Built', 'A read-only migration-reviewer agent. Its trial: blocked, with four findings') + '<p>The trial ran through a general agent, as it says</p>',
  uc4a: UC(4, 'A lock') + SAYS('Priya types', '“Our coding agents must never push to main, change db/prod, or read .env.”'),
  uc4b: UC(4, 'A lock') + SAYS('AI Advisor', 'Locks, settings, or a line in AGENTS.md, which stops nothing'),
  uc4c: UC(4, 'A lock') + SAYS('Built', 'Locks for Claude Code and Codex. A real push was blocked, and the attack report names the gaps'),
  uc5a: UC(5, 'Instruction files') + SAYS('Priya types', '“Our team uses Claude Code, Cursor and Copilot. Clean up our instructions so all three follow the same rules.”'),
  uc5b: UC(5, 'Instruction files') + SAYS('AI Advisor audits first', 'A reviewer with its checks off, a skill that pipes a download into bash, rules that disagree'),
  uc5c: UC(5, 'Instruction files') + SAYS('Priya types', '“Go with your pick.”') + SAYS('Its pick', 'One shared AGENTS.md, imported by CLAUDE.md'),
  uc5d: UC(5, 'Instruction files') + SAYS('Built', 'Four shared rules for all three tools, with every removed rule listed'),
};

async function main() {
  const chromium = process.env.CHROME ? { args: ['--no-sandbox'] } : require('@sparticuz/chromium');
  const exe = process.env.CHROME || await chromium.executablePath();
  const browser = await puppeteer.launch({ executablePath: exe, args: [...chromium.args, '--window-size=1280,720'],
    headless: true, defaultViewport: { width: 1280, height: 720, deviceScaleFactor: 1.5 } });
  const page = await browser.newPage();
  await page.goto('http://127.0.0.1:8765/', { waitUntil: 'domcontentloaded' });
  await page.waitForFunction(() => document.querySelectorAll('#scenes button').length === 6, { timeout: 120000 });
  await page.addStyleTag({ content: fs.readFileSync(path.join(xterm, 'css/xterm.css'), 'utf8') + FONTS });
  await page.addScriptTag({ path: path.join(xterm, 'lib/xterm.js') });
  await page.evaluate(() => {
    const b = document.createElement('div'); b.id = 'vbadge'; b.textContent = '';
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
  await cdp.send('Page.startScreencast', { format: 'jpeg', quality: 88, maxWidth: 1920, maxHeight: 1080, everyNthFrame: 1 });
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
    async panel(name) { await page.evaluate(h => { document.getElementById('vpanel').innerHTML = h; }, PANELS[name]); },
    async hold(secs) { await sleep(secs * 1000); },
    // Play a piece of a recorded session between two marks, squeezed into the time this line has.
    async cast(name, from, to, budget) {
      const cast = casts[name] || (casts[name] = JSON.parse(fs.readFileSync(path.join(castDir, name + '.json'), 'utf8')));
      const at = { start: 0 }, seen = {};
      for (const m of cast.marks) { seen[m.k] = (seen[m.k] || 0) + 1; at[m.k + seen[m.k]] = m.t; }
      if (from === 'start') await page.evaluate((c, r) => { document.getElementById('vterm').innerHTML = '';
        window.vt = new Terminal({ cols: c, rows: r, fontFamily: 'M', fontSize: 12, lineHeight: 1, scrollback: 2000, theme: { background: '#121110', foreground: '#e9e5de' } });
        window.vt.open(document.getElementById('vterm')); }, cast.w, cast.h);
      if (typeof to === 'number') at[to] = to; // an end time in seconds, where the recording runs on past the conversation
      const part = cast.events.filter(e => e[0] >= at[from] && e[0] < at[to]);
      const secs = Math.min(budget, at[to] - at[from]), speed = (at[to] - at[from]) / secs, begin = now();
      for (let i = 0; i < part.length;) {
        const until = at[from] + (now() - begin) * speed, batch = [];
        while (i < part.length && part[i][0] <= until) batch.push(part[i++][1]);
        if (batch.length) await page.evaluate(b => { for (const x of b) window.vt.write(Uint8Array.from(atob(x), c => c.charCodeAt(0))); }, batch);
        await sleep(40);
      }
      await sleep(150);
    },
  };
  const casts = {};

  async function view(v) {
    if (v.startsWith('card:')) {
      await page.evaluate(html => { const o = document.getElementById('vover'); o.className = 'card'; o.innerHTML = html; o.style.display = 'flex'; },
        CARDS[v.slice(5)]);
    } else if (v === 'term') {
      await page.evaluate(() => { const o = document.getElementById('vover'); o.className = 'term'; o.style.display = 'flex';
        o.innerHTML = '<div id="vterm"></div><div id="vpanel"></div>'; });
    } else {
      await page.evaluate(() => { const o = document.getElementById('vover'); o.style.display = 'none'; o.className = ''; });
    }
  }

  for (const seg of script.segments) {
    await view(seg.view);
    await page.evaluate(t => { document.getElementById('vbadge').textContent = t; document.getElementById('vbadge').style.display = t ? 'block' : 'none'; },
      seg.badge || '');
    for (let i = 0; i < seg.lines.length; i++) {
      const key = `${seg.id}-${String(i).padStart(2, '0')}`;
      const start = now();
      timeline.push({ key, start: start - t0, say: seg.lines[i].say });
      const pieces = seg.lines[i].act.filter(a => a[0] === 'cast').length || 1;
      const other = seg.lines[i].act.filter(a => a[0] === 'hold').reduce((n, a) => n + a[1], 0);
      for (const [name, ...args] of seg.lines[i].act) await acts[name](...args, ...(name === 'cast' ? [(lengths[key] - other) / pieces] : []));
      const left = lengths[key] + GAP - (now() - start);
      if (left > 0) await sleep(left * 1000);
    }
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
