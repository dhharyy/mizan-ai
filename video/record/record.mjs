// Mizan AI demo recorder (Playwright).
// Records REAL interactions with the running app (real Gemini, real exchange-rate API).
//
//   node record/record.mjs                 # all clips
//   node record/record.mjs s1_logging      # one clip
//
// Env: MIZAN_URL (default http://localhost:8000).
// Output: remotion/public/recordings/<clip>.webm and manifest.json
import { chromium } from "playwright";
import fs from "node:fs";
import path from "node:path";
import { fileURLToPath } from "node:url";

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.resolve(HERE, "../remotion/public/recordings");
const APP = process.env.MIZAN_URL || "http://localhost:8000";
const W = 1920, H = 1080;
fs.mkdirSync(OUT, { recursive: true });
const manifestPath = path.join(OUT, "manifest.json");
const manifest = fs.existsSync(manifestPath) ? JSON.parse(fs.readFileSync(manifestPath, "utf8")) : { clips: {} };

// Visible cursor (headless video has none) + click pulse. Brand brass.
const CURSOR_JS = `
(() => {
  const add = () => {
    if (document.getElementById('__cur')) return;
    const c = document.createElement('div'); c.id='__cur';
    c.style.cssText='position:fixed;left:0;top:0;width:26px;height:26px;margin:-13px 0 0 -13px;border-radius:50%;border:2.5px solid rgba(168,129,66,.95);background:rgba(168,129,66,.18);z-index:2147483647;pointer-events:none;transition:transform .12s ease;box-shadow:0 2px 8px rgba(0,0,0,.18)';
    const dot = document.createElement('div');
    dot.style.cssText='position:absolute;left:50%;top:50%;width:5px;height:5px;margin:-2.5px 0 0 -2.5px;border-radius:50%;background:#7a5a26';
    c.appendChild(dot); document.documentElement.appendChild(c);
    addEventListener('mousemove', e => { c.style.left=e.clientX+'px'; c.style.top=e.clientY+'px'; }, true);
    addEventListener('mousedown', e => {
      c.style.transform='scale(.75)';
      const r=document.createElement('div');
      r.style.cssText='position:fixed;left:'+e.clientX+'px;top:'+e.clientY+'px;width:16px;height:16px;margin:-8px 0 0 -8px;border-radius:50%;border:2px solid rgba(168,129,66,.9);z-index:2147483646;pointer-events:none;transition:all .5s ease-out';
      document.documentElement.appendChild(r);
      requestAnimationFrame(()=>{ r.style.transform='scale(4)'; r.style.opacity='0'; });
      setTimeout(()=>r.remove(),600);
    }, true);
    addEventListener('mouseup', () => { c.style.transform='scale(1)'; }, true);
  };
  if (document.readyState === 'loading') addEventListener('DOMContentLoaded', add); else add();
})();`;

const sleep = (ms) => new Promise((r) => setTimeout(r, ms));

async function newRecorder(browser, name, viewport = { width: W, height: H }) {
  const context = await browser.newContext({
    viewport, deviceScaleFactor: 1, locale: "en-US", timezoneId: "Asia/Riyadh",
    recordVideo: { dir: path.join(OUT, "_tmp"), size: viewport },
  });
  await context.addInitScript(CURSOR_JS);
  const page = await context.newPage();
  const t0 = Date.now();
  return { context, page, t0, name, marks: [], cuts: [], now: () => (Date.now() - t0) / 1000 };
}

async function finish(rec, extra = {}) {
  const video = rec.page.video();
  await rec.context.close();
  const file = `${rec.name}.webm`;
  await video.saveAs(path.join(OUT, file));
  await video.delete();
  manifest.clips[rec.name] = { file, recorded_at: new Date(rec.t0).toISOString(), wall_seconds: rec.now(),
    marks: rec.marks, cuts: rec.cuts, ...extra };
  fs.writeFileSync(manifestPath, JSON.stringify(manifest, null, 2));
  console.log(`  saved ${file} (${rec.now().toFixed(1)}s, ${rec.cuts.length} wait cuts)`);
}

async function glide(rec, locator, { click = false } = {}) {
  const box = await locator.boundingBox().catch(() => null);
  if (!box) { console.log("  (skipped glide: element not visible)"); return; }
  await rec.page.mouse.move(box.x + box.width / 2, box.y + box.height / 2, { steps: 28 });
  await sleep(250);
  if (click) { await rec.page.mouse.down(); await sleep(90); await rec.page.mouse.up(); }
}

// Where the newest agent message is on screen (used by the editor to zoom onto it).
async function lastBox(p) {
  const b = await p.locator(".msg-agent").last().boundingBox().catch(() => null);
  return b ? { x: Math.round(b.x), y: Math.round(b.y), w: Math.round(b.width), h: Math.round(b.height) } : null;
}

async function openApp(rec, url = APP, hash = "#overview") {  // eslint-disable-line
  await rec.page.goto(`${url}/${hash}`, { waitUntil: "networkidle" });
  await rec.page.mouse.move(W * 0.55, H * 0.45);
  await sleep(1800);
}

// Type a message like a person, send it, wait for Mizan's real reply.
async function ask(rec, text, { read = 3200 } = {}) {
  const p = rec.page;
  const input = p.locator("#input");
  await glide(rec, input, { click: true });
  await p.keyboard.type(text, { delay: 42 });
  await sleep(450);
  const before = await p.locator(".msg-agent").count();
  const tSend = rec.now();
  rec.marks.push({ t: tSend, label: "send", text });
  await p.keyboard.press("Enter");
  await p.waitForFunction((n) => document.querySelectorAll(".msg-agent").length > n && !document.querySelector(".typing"),
    before, { timeout: 90_000, polling: 100 });
  const tReply = rec.now();
  await sleep(350); // let the card animation settle before measuring
  rec.marks.push({ t: tReply, label: "reply", box: await lastBox(p), text: (await p.locator(".msg-agent .text").last().innerText()).slice(0, 300) });
  // Long model waits are trimmed in the edit, keeping ~1.2 s of the "Working on it" indicator.
  if (tReply - tSend > 2.4) rec.cuts.push([+(tSend + 1.0).toFixed(2), +(tReply - 0.4).toFixed(2)]);
  await sleep(read);
}

const CLIPS = {
  async dashboard_tour(b) {
    const rec = await newRecorder(b, "dashboard_tour");
    await openApp(rec);
    await sleep(1500);
    await glide(rec, rec.page.locator("#samplePill"));
    rec.marks.push({ t: rec.now(), label: "pill" });
    await sleep(2200);
    for (const i of [1, 3, 5]) { await glide(rec, rec.page.locator("#trendChart .col").nth(i)); await sleep(500); }
    await glide(rec, rec.page.locator('.nav-link[data-view="ledger"]'), { click: true });
    rec.marks.push({ t: rec.now(), label: "ledger" });
    await sleep(2600);
    await glide(rec, rec.page.locator('.nav-link[data-view="overview"]'), { click: true });
    await sleep(1200);
    await finish(rec);
  },
  // The raw JSON the external API returns (opened directly, no app involved).
  async api_raw(b) {
    const rec = await newRecorder(b, "api_raw", { width: 1280, height: 720 });
    await rec.page.goto("https://open.er-api.com/v6/latest/USD", { waitUntil: "load" });
    await rec.page.addStyleTag({ content: "body,pre{font:20px/1.5 Consolas,monospace;margin:24px;white-space:pre-wrap;word-break:break-all;color:#18201C;background:#FCFBF8}" }).catch(() => {});
    await sleep(1200);
    // Pretty-print for readability (same data, just indented).
    await rec.page.evaluate(() => { try { const pre = document.querySelector("pre") || document.body; const d = JSON.parse(pre.innerText);
      d.rates = Object.fromEntries(Object.entries(d.rates).filter(([k]) => ["USD","SAR","EUR","GBP","AED","KWD","EGP","INR"].includes(k)));
      pre.innerText = JSON.stringify(d, null, 2) + "\n… (160+ other currencies trimmed for display)";
      for (const el of [document.body, pre]) { el.style.fontSize = "23px"; el.style.lineHeight = "1.4"; el.style.margin = "14px 26px"; }
      document.querySelectorAll("body > div").forEach((x) => { if (!x.contains(pre)) x.style.display = "none"; }); } catch (e) {} });
    await sleep(6500);
    await finish(rec);
  },
  async s1_logging(b) {
    const rec = await newRecorder(b, "s1_logging");
    await openApp(rec);
    await ask(rec, "I spent 150 SAR on groceries today.", { read: 4200 });
    await ask(rec, "صرفت 75 ريال على البنزين اليوم.", { read: 4200 });
    await finish(rec);
  },
  async s1_clarify(b) {
    const rec = await newRecorder(b, "s1_clarify");
    await openApp(rec);
    await ask(rec, "I bought coffee today.", { read: 2600 });
    await ask(rec, "18", { read: 3600 });
    await finish(rec);
  },
  async fx_demo(b) {
    const rec = await newRecorder(b, "fx_demo");
    await openApp(rec);
    await ask(rec, "How much is 250 USD in riyals?", { read: 4800 });
    await ask(rec, "I paid 120 USD for an online course today.", { read: 5200 });
    await finish(rec);
  },
  async s2_questions(b) {
    const rec = await newRecorder(b, "s2_questions");
    await openApp(rec);
    await ask(rec, "How much did I spend this month?", { read: 3800 });
    await ask(rec, "Show my expenses by category.", { read: 2500 });
    const trace = rec.page.locator(".trace summary").last();
    await glide(rec, trace, { click: true });
    await sleep(400);
    rec.marks.push({ t: rec.now(), label: "trace", box: await lastBox(rec.page) });
    await sleep(3800);
    await finish(rec);
  },
  async s2_report(b) {
    const rec = await newRecorder(b, "s2_report");
    await openApp(rec);
    await ask(rec, "I spent 900 SAR on groceries today.", { read: 4200 });
    await ask(rec, "Generate my monthly report.", { read: 2200 });
    const btn = rec.page.locator("[data-open-report]").last();
    if (await btn.count()) { await glide(rec, btn, { click: true }); rec.marks.push({ t: rec.now(), label: "report" }); await sleep(5000); }
    await finish(rec);
  },
  async s2_delete(b) {
    const rec = await newRecorder(b, "s2_delete");
    await openApp(rec);
    await ask(rec, "Delete the 900 SAR grocery transaction from today, it was a mistake.", { read: 3200 });
    const confirm = rec.page.locator('.confirm [data-act="confirm"]').last();
    if (await confirm.count()) {
      await glide(rec, confirm);
      await sleep(900);
      const before = await rec.page.locator(".msg-agent").count();
      rec.marks.push({ t: rec.now(), label: "confirm" });
      await rec.page.mouse.down(); await sleep(90); await rec.page.mouse.up();
      await rec.page.waitForFunction((n) => document.querySelectorAll(".msg-agent").length > n && !document.querySelector(".typing"), before, { timeout: 60_000 });
      await sleep(350);
      rec.marks.push({ t: rec.now(), label: "deleted", box: await lastBox(rec.page) });
      await sleep(3500);
    } else console.log("  WARNING: no confirmation card appeared - check the clip");
    await finish(rec);
  },
};

const wanted = process.argv.slice(2);
const names = wanted.length ? wanted : Object.keys(CLIPS);
const browser = await chromium.launch();
try {
  const needsApp = names.some((n) => n !== "api_raw");
  const h = needsApp ? await (await fetch(`${APP}/api/health`)).json() : { storage: { ok: true }, gemini: { configured: true, model: "-" } };
  console.log(`App: ledger ok=${h.storage.ok} gemini=${h.gemini.configured} model=${h.gemini.model}`);
  if (!h.storage.ok || !h.gemini.configured) { console.log("STOP: Gemini is not configured - refusing to record an agent that can't answer."); process.exit(2); }
  for (const n of names) {
    if (!CLIPS[n]) { console.log(`unknown clip ${n}`); continue; }
    console.log(`Recording ${n} ...`);
    await CLIPS[n](browser);
  }
} finally {
  await browser.close();
  fs.rmSync(path.join(OUT, "_tmp"), { recursive: true, force: true });
}
