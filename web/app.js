/* Mizan AI — front-end. Vanilla JS, no build step.
   Talks to the FastAPI backend (/api/*). All figures shown come from the backend, which
   reads them from the local ledger or the live exchange-rate API. */
(() => {
  "use strict";

  const $ = (s, el = document) => el.querySelector(s);
  const $$ = (s, el = document) => [...el.querySelectorAll(s)];
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  const state = {
    sid: safeGet("mizan.sid"),
    dash: null,
    health: null,
    ledger: [],
    ledgerFilter: "all",
    newIds: new Set(),
    busy: false,
    firstPaint: true,
    beamAngle: 0,
  };

  // ---------------------------------------------------------------- utils
  function safeGet(k) { try { return sessionStorage.getItem(k); } catch { return null; } }
  function safeSet(k, v) { try { v == null ? sessionStorage.removeItem(k) : sessionStorage.setItem(k, v); } catch { /* ignore */ } }
  const nf = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const nf0 = new Intl.NumberFormat("en-US", { maximumFractionDigits: 0 });
  const fmt = (n) => nf.format(Number(n) || 0);
  const money = (n) => `${fmt(n)} SAR`;
  const moneyHTML = (n) => `${fmt(n)}<small>SAR</small>`;
  const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const isArabic = (s) => /[؀-ۿ]/.test(s || "");
  const shortDate = (iso) => {
    const d = new Date(iso + "T00:00:00");
    return isNaN(d) ? esc(iso) : d.toLocaleDateString("en-GB", { day: "numeric", month: "short" });
  };
  const icon = (id, cls = "") => `<svg class="${cls}" aria-hidden="true"><use href="#i-${id}"/></svg>`;

  async function api(path, opts = {}) {
    const res = await fetch(path, {
      method: opts.method || "GET",
      headers: opts.body ? { "Content-Type": "application/json" } : undefined,
      body: opts.body ? JSON.stringify(opts.body) : undefined,
    });
    let data = null;
    try { data = await res.json(); } catch { /* non-JSON */ }
    if (!res.ok) {
      const detail = (data && (data.detail || data)) || {};
      const err = new Error(detail.message || `Request failed (${res.status})`);
      err.status = res.status; err.data = detail;
      throw err;
    }
    return data;
  }

  // Lightweight, safe markdown: escape first, then format.
  function md(text) {
    const lines = esc(text).split(/\n/);
    let html = "", list = null;
    const inline = (s) => s
      .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
      .replace(/(^|[^*])\*(?!\s)(.+?)\*(?!\*)/g, "$1<em>$2</em>")
      .replace(/`([^`]+)`/g, "<code>$1</code>");
    const close = () => { if (list) { html += `</${list}>`; list = null; } };
    let para = [];
    const flush = () => { if (para.length) { html += `<p dir="auto">${para.map(inline).join("<br>")}</p>`; para = []; } };
    for (const raw of lines) {
      const line = raw.trimEnd();
      const ul = line.match(/^\s*[-*•]\s+(.*)/), ol = line.match(/^\s*\d+[.)]\s+(.*)/);
      if (ul || ol) {
        flush();
        const kind = ul ? "ul" : "ol";
        if (list !== kind) { close(); html += `<${kind} dir="auto">`; list = kind; }
        html += `<li>${inline((ul || ol)[1])}</li>`;
      } else if (!line.trim()) { flush(); close(); }
      else { close(); para.push(line); }
    }
    flush(); close();
    return html;
  }

  function countUp(el, value, render) {
    if (reduceMotion || !state.firstPaint) { el.innerHTML = render(value); return; }
    const t0 = performance.now(), dur = 900;
    const step = (t) => {
      const p = Math.min(1, (t - t0) / dur), e = 1 - Math.pow(1 - p, 3);
      el.innerHTML = render(value * e);
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  // ---------------------------------------------------------------- navigation
  const titles = { overview: "Overview", ledger: "Transactions", insights: "Monthly report", connection: "Connections" };
  function show(view) {
    const app = $("#app");
    if (view === "chat") { app.classList.add("show-chat"); setNav("chat"); $("#input").focus(); return; }
    app.classList.remove("show-chat");
    if (!titles[view]) view = "overview";
    $$(".view").forEach((v) => v.classList.toggle("is-active", v.id === `view-${view}`));
    setNav(view);
    $("#pageTitle").textContent = titles[view];
    const label = state.dash ? state.dash.report.label : "";
    $("#periodEyebrow").textContent = { overview: `Month to date · ${label}`, ledger: "From your local ledger",
      insights: `Generated from your ledger · ${label}`, connection: "Integrations and configuration" }[view];
    if (view === "ledger") loadLedger();
    if (view === "insights") renderReport();
    if (view === "connection") renderConnection();
  }
  function setNav(view) { $$(".nav-link").forEach((a) => a.classList.toggle("is-active", a.dataset.view === view)); }
  document.addEventListener("click", (e) => {
    const a = e.target.closest("[data-view]");
    if (!a) return;
    e.preventDefault();
    history.replaceState(null, "", `#${a.dataset.view}`);
    show(a.dataset.view);
  });

  // ---------------------------------------------------------------- health
  async function loadHealth() {
    try {
      const h = await api("/api/health");
      state.health = h;
      const ledger = $("#connLedger"), gem = $("#connGemini");
      ledger.dataset.state = h.storage.ok ? "ok" : "error";
      $(".conn-state", ledger).textContent = h.storage.ok ? "Ready" : "Error";
      const demo = h.gemini.mode === "demo";
      state.demo = demo;
      gem.dataset.state = demo ? "demo" : h.gemini.configured ? "ok" : "error";
      $(".conn-state", gem).textContent = demo ? "Demo mode" : h.gemini.configured ? "Gemini" : "No API key";
      $("#demoPill").hidden = !demo;
      if (demo) $("#composerNote").textContent = "Demo Mode: AI replies are scripted. Tool calls, the ledger and exchange rates are real.";
      $("#agentModel").textContent = demo ? "Demo Mode · scripted AI · live exchange rates" : `${h.gemini.model} · live exchange rates`;
      checkFx();

      const banner = $("#setupBanner");
      const problems = [];
      if (h.missing_config && h.missing_config.length) problems.push(`Missing settings in <code>.env</code>: ${h.missing_config.map((m) => `<code>${esc(m)}</code>`).join(", ")}.`);
      if (!h.storage.ok) problems.push(`Ledger: ${esc(h.storage.message || "")}`);
      banner.hidden = !problems.length;
      banner.innerHTML = problems.length ? `<strong>Finish setup to use Mizan.</strong> ${problems.join(" ")} See <code>SETUP.md</code>.` : "";
    } catch (e) {
      $("#setupBanner").hidden = false;
      $("#setupBanner").textContent = "The Mizan server is not responding. Start it with: uv run uvicorn mizan.server:app --port 8000";
    }
  }

  async function checkFx() {
    const el = $("#connFx");
    try { state.fx = await api("/api/fx/check"); } catch (e) { state.fx = { ok: false }; }
    el.dataset.state = state.fx.ok ? "ok" : "error";
    $(".conn-state", el).textContent = state.fx.ok ? "Live" : "Offline";
    if ($("#view-connection").classList.contains("is-active")) renderConnection();
  }

  // ---------------------------------------------------------------- dashboard
  async function loadDashboard() {
    const btn = $("#refreshBtn");
    btn.classList.add("is-busy");
    try {
      state.dash = await api("/api/dashboard");
      renderOverview();
      if ($("#view-insights").classList.contains("is-active")) renderReport();
    } catch (e) {
      $("#beamVerdict").innerHTML = `Couldn't read your ledger: ${esc(e.message)}`;
    } finally {
      btn.classList.remove("is-busy");
    }
  }

  function renderOverview() {
    const d = state.dash, r = d.report;
    if ($("#view-overview").classList.contains("is-active")) $("#periodEyebrow").textContent = `Month to date · ${r.label}`;
    countUp($("#kIncome"), r.total_income, moneyHTML);
    countUp($("#kExpense"), r.total_expenses, moneyHTML);
    setBeam(r.total_income, r.total_expenses);

    const verdict = $("#beamVerdict");
    if (!r.transaction_count) verdict.textContent = "No transactions this month yet. Tell Mizan about your first one.";
    else if (r.total_income >= r.total_expenses) {
      const pct = r.total_income ? Math.round((r.total_expenses / r.total_income) * 100) : 0;
      verdict.innerHTML = `You're <strong>${money(r.net)} ahead</strong> this month. Spending is ${pct}% of income.`;
    } else verdict.innerHTML = `Spending is <strong>${money(-r.net)} more</strong> than income this month.`;

    const net = $("#kNet");
    net.innerHTML = moneyHTML(r.net);
    net.classList.toggle("neg", r.net < 0);
    const chg = r.change_vs_previous_pct.expenses;
    $("#kNetSub").textContent = r.transaction_count ? `${r.transaction_count} transactions` : "";
    $("#kRate").textContent = r.savings_rate_pct == null ? "—" : `${nf0.format(r.savings_rate_pct)}%`;
    $("#kDaily").innerHTML = moneyHTML(r.average_daily_spend);
    $("#kDailySub").textContent = chg == null ? "No data last month" : `${chg > 0 ? "+" : ""}${nf0.format(chg)}% spending vs ${shortMonth(r.previous_month.month)}`;
    $("#kPending").innerHTML = moneyHTML(d.pending.to_receive - d.pending.to_pay);
    $("#kPendingSub").textContent = `${money(d.pending.to_receive)} owed to you · ${money(d.pending.to_pay)} you owe`;

    const pill = $("#samplePill");
    if (d.sample && d.sample.rows) {
      const ms = d.sample.months.map(shortMonth);
      pill.textContent = `Includes labelled sample data · ${ms[0]}${ms.length > 1 ? "–" + ms[ms.length - 1] : ""}`;
      pill.title = `${d.sample.rows} generated sample rows, marked "Sample" in the ledger`;
      pill.hidden = false;
    } else pill.hidden = true;
    renderTrend(d.trend);
    renderCats($("#catList"), r.expenses_by_category, r.anomalies, 7);
    $("#catPeriod").textContent = r.label;
    renderTable($("#recentTable"), d.recent, false);
    state.firstPaint = false;
  }

  const shortMonth = (ym) => new Date(`${ym}-01T00:00:00`).toLocaleDateString("en-GB", { month: "short" });

  // Signature element: the balance beam tilts toward the heavier side.
  function setBeam(income, expense) {
    const max = Math.max(income, expense);
    const ratio = max ? (expense - income) / max : 0; // + means spending heavier (right side down)
    const target = Math.max(-14, Math.min(14, ratio * 14));
    const arm = $("#beamArm"), pl = $("#panLeft"), pr = $("#panRight");
    const apply = (a) => {
      arm.setAttribute("transform", `rotate(${a} 210 52)`);
      pl.setAttribute("transform", `translate(40 52) rotate(${-a})`);
      pr.setAttribute("transform", `translate(380 52) rotate(${-a})`);
    };
    const from = state.beamAngle;
    state.beamAngle = target;
    if (reduceMotion) return apply(target);
    const t0 = performance.now(), dur = 1500;
    const backOut = (p) => { const c1 = 1.4, c3 = c1 + 1; return 1 + c3 * Math.pow(p - 1, 3) + c1 * Math.pow(p - 1, 2); };
    const step = (t) => {
      const p = Math.min(1, (t - t0) / dur);
      apply(from + (target - from) * backOut(p));
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  }

  const tip = document.createElement("div");
  tip.className = "tooltip"; tip.setAttribute("role", "tooltip");
  document.body.appendChild(tip);

  function renderTrend(trend) {
    const W = 560, H = 220, padL = 44, padB = 26, padT = 8;
    const max = Math.max(1, ...trend.flatMap((m) => [m.income, m.expenses]));
    const nice = niceMax(max);
    const colW = (W - padL) / trend.length, bw = Math.min(22, colW / 3.2);
    const y = (v) => padT + (H - padT - padB) * (1 - v / nice);
    let g = "";
    for (let i = 0; i <= 4; i++) {
      const v = (nice / 4) * i, yy = y(v);
      g += `<line class="gridline" x1="${padL}" x2="${W}" y1="${yy}" y2="${yy}"/><text class="tick" x="${padL - 8}" y="${yy + 3}" text-anchor="end">${compact(v)}</text>`;
    }
    trend.forEach((m, i) => {
      const cx = padL + colW * i + colW / 2, cur = i === trend.length - 1;
      const hi = y(0) - y(m.income), ho = y(0) - y(m.expenses);
      g += `<g class="col${cur ? " current" : ""}" data-i="${i}">
        <rect x="${cx - colW / 2}" y="${padT}" width="${colW}" height="${H - padT - padB}" fill="transparent"/>
        <rect class="bar bar-in" x="${cx - bw - 2}" y="${y(m.income)}" width="${bw}" height="${Math.max(0, hi)}" rx="3" style="animation-delay:${i * 60}ms"/>
        <rect class="bar bar-out" x="${cx + 2}" y="${y(m.expenses)}" width="${bw}" height="${Math.max(0, ho)}" rx="3" style="animation-delay:${i * 60 + 30}ms"/>
        <text class="mlabel" x="${cx}" y="${H - 6}" text-anchor="middle">${esc(m.label)}</text></g>`;
    });
    const el = $("#trendChart");
    el.innerHTML = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Income and spending for the last ${trend.length} months">${g}</svg>`;
    $$(".col", el).forEach((col) => {
      const m = trend[+col.dataset.i];
      col.addEventListener("mousemove", (e) => {
        tip.innerHTML = `<strong>${esc(m.month)}</strong><br>Income ${money(m.income)}<br>Spending ${money(m.expenses)}`;
        tip.style.left = `${e.clientX + 14}px`; tip.style.top = `${e.clientY - 10}px`;
        tip.classList.add("is-on");
      });
      col.addEventListener("mouseleave", () => tip.classList.remove("is-on"));
    });
  }
  function niceMax(v) { const p = Math.pow(10, Math.floor(Math.log10(v))); return Math.ceil(v / p / 2) * 2 * p || 1; }
  function compact(v) { return v >= 1000 ? `${nf0.format(v / 1000)}k` : nf0.format(v); }

  function renderCats(el, cats, anomalies = [], limit = 7) {
    if (!cats || !cats.length) { el.innerHTML = `<li class="empty">No spending recorded yet.</li>`; return; }
    const flagged = new Set((anomalies || []).filter((a) => a.kind === "category_month").map((a) => a.category));
    const top = cats[0].amount || 1;
    el.innerHTML = cats.slice(0, limit).map((c, i) => `
      <li class="cat-row${flagged.has(c.category) ? " is-flag" : ""}">
        <span class="cat-name">${esc(c.category)} <span class="cat-share">${nf0.format(c.share_pct)}%</span></span>
        <span class="cat-amt">${money(c.amount)}</span>
        <span class="cat-track"><span class="cat-fill" style="width:${(c.amount / top) * 100}%;animation-delay:${i * 50}ms"></span></span>
      </li>`).join("");
  }

  function renderTable(el, rows, withId = true, compact = false) {
    if (!rows || !rows.length) { el.innerHTML = `<tbody><tr><td class="empty">Nothing here yet. Try “I spent 150 SAR on groceries today.”</td></tr></tbody>`; return; }
    el.innerHTML = `<thead><tr><th>Date</th><th>Description</th><th>Category</th>${withId ? '<th class="id-h">ID</th>' : ""}<th class="amt">Amount</th></tr></thead><tbody>` +
      rows.map((t) => {
        const inc = t.type === "Income";
        return `<tr class="${state.newIds.has(t.id) ? "is-new" : ""}">
          <td class="date">${shortDate(t.date)}</td>
          <td class="desc" dir="auto" title="${esc(t.description)}">${esc(t.description)}${t.is_sample ? ' <span class="sample-tag">Sample</span>' : ""}</td>
          <td><span class="tag${inc ? " in" : ""}">${esc(t.category)}${t.subcategory && !compact ? " · " + esc(t.subcategory) : ""}</span></td>
          ${withId ? `<td class="id">${esc(t.id)}</td>` : ""}
          <td class="amt${inc ? " in" : ""}">${inc ? "+" : "−"}${fmt(t.amount)}</td></tr>`;
      }).join("") + "</tbody>";
  }

  // ---------------------------------------------------------------- ledger
  async function loadLedger() {
    try {
      const data = await api("/api/transactions?limit=500");
      state.ledger = data.items;
      renderLedger();
    } catch (e) {
      $("#ledgerTable").innerHTML = `<tbody><tr><td class="empty">Couldn't load transactions: ${esc(e.message)}</td></tr></tbody>`;
    }
  }
  function renderLedger() {
    const q = $("#ledgerSearch").value.trim().toLowerCase();
    const rows = state.ledger.filter((t) =>
      (state.ledgerFilter === "all" || t.type === state.ledgerFilter) &&
      (!q || [t.description, t.category, t.subcategory, t.id].join(" ").toLowerCase().includes(q)));
    renderTable($("#ledgerTable"), rows, true);
    $("#ledgerCount").textContent = `${rows.length} of ${state.ledger.length} transactions · from your local ledger`;
  }
  $("#ledgerSearch").addEventListener("input", renderLedger);
  $$(".seg-btn").forEach((b) => b.addEventListener("click", () => {
    $$(".seg-btn").forEach((x) => x.classList.toggle("is-on", x === b));
    state.ledgerFilter = b.dataset.filter; renderLedger();
  }));

  // ---------------------------------------------------------------- report view
  function renderReport(report) {
    const r = report || (state.dash && state.dash.report);
    const el = $("#reportView");
    if (!r) { el.innerHTML = `<div class="card empty">Loading report…</div>`; return; }
    const ch = r.change_vs_previous_pct;
    const delta = (v, invert) => v == null ? `<span class="kpi-sub">no data for ${shortMonth(r.previous_month.month)}</span>` :
      `<span class="kpi-sub ${v === 0 ? "" : (v > 0) !== invert ? "pos" : "neg"}">${v > 0 ? "+" : ""}${nf0.format(v)}% vs ${shortMonth(r.previous_month.month)}</span>`;
    $("#periodEyebrow").textContent = `Generated from your ledger · ${r.label}`;
    el.innerHTML = `
      <div class="card report-hero">
        <div><span class="kpi-label">Income</span><span class="kpi-value num pos">${money(r.total_income)}</span>${delta(ch.income, false)}</div>
        <div><span class="kpi-label">Spending</span><span class="kpi-value num">${money(r.total_expenses)}</span>${delta(ch.expenses, true)}</div>
        <div><span class="kpi-label">Net</span><span class="kpi-value num ${r.net < 0 ? "neg" : ""}">${money(r.net)}</span><span class="kpi-sub">${r.transaction_count} transactions</span></div>
        <div><span class="kpi-label">Savings rate</span><span class="kpi-value num">${r.savings_rate_pct == null ? "—" : nf0.format(r.savings_rate_pct) + "%"}</span><span class="kpi-sub">avg ${money(r.average_daily_spend)} / day</span></div>
      </div>
      <div class="grid-2">
        <div class="card"><div class="card-head"><h2>Unusual spending</h2><span class="muted small">compared with your own history</span></div>${anomaliesHTML(r.anomalies)}</div>
        <div class="card"><div class="card-head"><h2>Daily spending</h2><span class="muted small">${esc(r.label)}</span></div>${sparkHTML(r.daily_spending || [])}</div>
      </div>
      <div class="grid-2">
        <div class="card"><div class="card-head"><h2>Spending by category</h2></div><ol class="cats" id="reportCats"></ol></div>
        <div class="card"><div class="card-head"><h2>Largest expenses</h2></div><div class="table-wrap"><table class="tx-table" id="reportTop"></table></div></div>
      </div>`;
    renderCats($("#reportCats"), r.expenses_by_category, r.anomalies, 12);
    renderTable($("#reportTop"), r.top_expenses, false, true);
  }
  function anomaliesHTML(list) {
    if (!list || !list.length) return `<div class="ok-note">${icon("check")} Nothing unusual this month.</div>`;
    return `<div class="anoms">${list.map((a) => `<div class="anom">${icon("alert")}<span>${esc(a.message)}</span></div>`).join("")}</div>`;
  }
  function sparkHTML(days) {
    if (!days.length) return `<p class="empty">No spending yet.</p>`;
    const W = 520, H = 90, max = Math.max(...days.map((d) => d.amount), 1);
    const pts = days.map((d, i) => [days.length === 1 ? W / 2 : (W * i) / (days.length - 1), H - 6 - (H - 14) * (d.amount / max)]);
    const line = pts.map((p, i) => `${i ? "L" : "M"}${p[0].toFixed(1)} ${p[1].toFixed(1)}`).join(" ");
    return `<svg class="spark" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none" role="img" aria-label="Daily spending"><path class="area" d="${line} L${W} ${H} L0 ${H} Z"/><path class="line" d="${line}"/></svg>
      <p class="muted small">Highest day: ${money(max)} · ${days.length} days with spending</p>`;
  }

  // ---------------------------------------------------------------- connection view
  function renderConnection() {
    const h = state.health;
    const el = $("#connDetail");
    if (!h) { el.innerHTML = "Checking…"; return; }
    const pill = (ok, yes, no) => `<span class="status-pill ${ok ? "ok" : "bad"}">${ok ? icon("check") : icon("alert")}${ok ? yes : no}</span>`;
    el.innerHTML = `
      <div class="card-head"><h2>Integrations</h2><button class="btn" id="retestBtn" type="button">${icon("refresh")}<span>Test exchange-rate API</span></button></div>
      <dl>
        <dt>Exchange-rate API</dt><dd>${state.fx ? pill(state.fx.ok, "Live", "Unreachable") : "Checking…"} <code>${esc(h.fx.endpoint)}/USD</code><br>
          <span class="muted small">${state.fx && state.fx.ok ? `1 USD = ${state.fx.rate} ${esc(h.currency)} · updated ${esc(state.fx.rates_updated)} · ` : ""}No API key needed · <a href="${esc(h.fx.attribution.url)}" target="_blank" rel="noopener">${esc(h.fx.attribution.text)}</a></span></dd>
        <dt>Local ledger</dt><dd>${pill(h.storage.ok, "Ready", "Error")} <code>data/${esc(h.storage.file || "")}</code> · ${h.storage.transactions ?? "?"} transactions</dd>
        <dt>AI engine</dt><dd>${h.gemini.mode === "demo" ? `<span class="status-pill demo">Demo Mode</span> Scripted AI decisions (no API key). Tool calls, ledger and exchange rates are real. Set <code>GEMINI_API_KEY</code> to use Gemini.` : `${pill(h.gemini.configured, "Gemini", "API key missing")} <code>${esc(h.gemini.model)}</code> with function calling`}</dd>
        <dt>Default currency</dt><dd>${esc(h.currency)}</dd>
        <dt>Today (Asia/Riyadh)</dt><dd>${esc(h.today)}</dd>
        <dt>Credentials</dt><dd>Read from <code>.env</code> on the server. Keys are never sent to this page.</dd>
      </dl>`;
    $("#retestBtn").addEventListener("click", async (e) => {
      const b = e.currentTarget; b.classList.add("is-busy"); b.disabled = true;
      await checkFx(); await loadHealth(); renderConnection();
    });
  }

  // ---------------------------------------------------------------- chat
  const thread = $("#thread"), input = $("#input"), form = $("#composer"), sendBtn = $("#sendBtn");

  function scrollThread() { thread.scrollTop = thread.scrollHeight; }
  function addUser(text) {
    $("#welcome")?.remove();
    const m = document.createElement("div");
    m.className = "msg msg-user";
    m.innerHTML = `<div class="bubble-user" dir="${isArabic(text) ? "rtl" : "auto"}">${esc(text)}</div>`;
    thread.appendChild(m); scrollThread();
  }
  function addTyping() {
    const m = document.createElement("div");
    m.className = "msg msg-agent";
    m.innerHTML = `<div class="typing"><span class="beat"></span><span>Working on it…</span></div>`;
    thread.appendChild(m); scrollThread();
    const labels = ["Reading your message…", "Checking your ledger…", "Working on it…"];
    let i = 0;
    const timer = setInterval(() => { const s = $(".typing span:last-child", m); if (s) s.textContent = labels[i++ % labels.length]; }, 1600);
    return () => { clearInterval(timer); m.remove(); };
  }

  function addAgent(res) {
    const m = document.createElement("div");
    m.className = "msg msg-agent";
    const hasErr = (res.events || []).some((e) => e.type === "error");
    if (hasErr && !(res.events || []).some((e) => e.type === "transaction_saved")) m.classList.add("is-error-soft");
    let html = `<div class="text" dir="auto">${md(res.reply || "")}</div>`;
    for (const ev of res.events || []) html += eventHTML(ev);
    html += traceHTML(res.trace || []);
    m.innerHTML = html;
    thread.appendChild(m);
    wireConfirm(m);
    $$("[data-open-report]", m).forEach((b) => b.addEventListener("click", () => {
      const ev = (res.events || []).find((e) => e.type === "report");
      history.replaceState(null, "", "#insights"); show("insights"); renderReport(ev && ev.data);
    }));
    scrollThread();
    const changed = (res.events || []).filter((e) => ["transaction_saved", "deleted", "transaction_updated", "pending_saved"].includes(e.type));
    if (changed.length) {
      changed.forEach((e) => e.transaction && state.newIds.add(e.transaction.id));
      loadDashboard();
      if ($("#view-ledger").classList.contains("is-active")) loadLedger();
    }
  }

  function receipt(t, range, extra = "") {
    const inc = t.type === "Income";
    return `<div class="receipt">
      <div class="receipt-top"><span class="ok">${icon("check")}Saved to your ledger</span><span class="range">${esc(range || "")}</span></div>
      <div class="receipt-body">
        <span class="receipt-desc" dir="auto">${esc(t.description)}</span>
        <span class="receipt-amt num${inc ? " in" : ""}">${inc ? "+" : "−"}${fmt(t.amount)}</span>
        <span class="receipt-meta"><span class="tag${inc ? " in" : ""}">${esc(t.category)} · ${esc(t.subcategory)}</span>${shortDate(t.date)}</span>
      </div>${extra}
      <div class="receipt-foot"><span>${esc(t.type)} · ${esc(t.currency || "SAR")}</span><span class="num">${esc(t.id)}</span></div>
    </div>`;
  }

  function eventHTML(ev) {
    switch (ev.type) {
      case "transaction_saved": {
        const flag = ev.anomaly ? `<div class="flag">${icon("alert")}<span>${esc(ev.anomaly.message)}</span></div>` : "";
        const mtd = ev.month_to_date ? `<div class="receipt-foot"><span>This month</span><span class="num">in ${fmt(ev.month_to_date.total_income)} · out ${fmt(ev.month_to_date.total_expenses)}</span></div>` : "";
        return receipt(ev.transaction, ev.saved_to, flag + mtd);
      }
      case "pending_saved": {
        const p = ev.item;
        return `<div class="receipt"><div class="receipt-top"><span class="ok">${icon("check")}Saved to pending items</span><span class="range">${esc(ev.saved_to)}</span></div>
          <div class="receipt-body"><span class="receipt-desc" dir="auto">${esc(p.description)}</span><span class="receipt-amt num">${fmt(p.amount)}</span>
          <span class="receipt-meta"><span class="tag">${esc(p.type)}</span>due ${shortDate(p.due_date)}</span></div>
          <div class="receipt-foot"><span>${esc(p.status)}</span><span class="num">${esc(p.id)}</span></div></div>`;
      }
      case "fx_conversion": {
        const c = ev.data;
        const rateTxt = `1 ${esc(c.from_currency)} = ${c.rate.toFixed(4)} ${esc(c.to_currency)}`;
        return `<div class="fx">
          <div class="receipt-top"><span class="ok">${icon("globe")}Live exchange rate</span><span class="range">${c.fetched_live ? "fetched now" : "cached ≤ 1 h"}</span></div>
          <div class="fx-body"><span class="num fx-from">${fmt(c.amount)} ${esc(c.from_currency)}</span>${icon("send", "fx-arrow")}<span class="num fx-to">${fmt(c.converted)} ${esc(c.to_currency)}</span></div>
          <div class="receipt-foot"><span class="num">${rateTxt}</span><span>updated ${esc(String(c.rates_updated).replace(/ \+0000$/, " UTC"))}</span></div>
          <div class="fx-src">Source: <span class="num">${esc(c.source)}</span> · <a href="${esc(c.attribution.url)}" target="_blank" rel="noopener">${esc(c.attribution.text)}</a></div>
        </div>`;
      }
      case "summary": {
        const d = ev.data;
        const cats = (d.expenses_by_category || []).slice(0, 6);
        const top = cats.length ? cats[0].amount : 1;
        return `<div class="mini"><div class="mini-head"><span>Summary · ${esc(d.period)}</span><span>${esc(d.start_date)} → ${esc(d.end_date)}</span></div>
          <div class="mini-totals"><div><span>Income</span><b class="pos">${fmt(d.total_income)}</b></div><div><span>Spending</span><b>${fmt(d.total_expenses)}</b></div><div><span>Net</span><b class="${d.net < 0 ? "neg" : ""}">${fmt(d.net)}</b></div></div>
          ${cats.length ? `<ol class="cats">${cats.map((c) => `<li class="cat-row"><span class="cat-name">${esc(c.category)} <span class="cat-share">${nf0.format(c.share_pct)}%</span></span><span class="cat-amt">${fmt(c.amount)}</span><span class="cat-track"><span class="cat-fill" style="width:${(c.amount / top) * 100}%"></span></span></li>`).join("")}</ol>` : `<p class="muted small">No spending in this period.</p>`}</div>`;
      }
      case "transactions": {
        if (!ev.items.length) return `<div class="mini muted">No matching transactions.</div>`;
        return `<div class="mini"><div class="mini-head"><span>${ev.total_matches} matching</span><span>from your ledger</span></div><div class="mini-list">${ev.items.slice(0, 8).map((t) =>
          `<div class="li"><span class="num small muted">${esc(t.id)}</span><span dir="auto">${esc(t.description)} <span class="muted small">· ${shortDate(t.date)}</span></span><span class="num ${t.type === "Income" ? "pos" : ""}">${t.type === "Income" ? "+" : "−"}${fmt(t.amount)}</span></div>`).join("")}</div></div>`;
      }
      case "report": {
        const r = ev.data;
        return `<div class="mini"><div class="mini-head"><span>Monthly report · ${esc(r.label)}</span><span>${r.transaction_count} transactions</span></div>
          <div class="mini-totals"><div><span>Income</span><b class="pos">${fmt(r.total_income)}</b></div><div><span>Spending</span><b>${fmt(r.total_expenses)}</b></div><div><span>Savings rate</span><b>${r.savings_rate_pct == null ? "—" : nf0.format(r.savings_rate_pct) + "%"}</b></div></div>
          <button class="btn" type="button" data-open-report>${icon("insights")}<span>Open full report</span></button></div>`;
      }
      case "anomalies":
        return `<div class="mini"><div class="mini-head"><span>Unusual spending · ${esc(ev.month)}</span><span>${ev.items.length} found</span></div>${anomaliesHTML(ev.items)}</div>`;
      case "confirmation_required":
        return `<div class="confirm" data-token="${esc(ev.token)}"><div class="confirm-title">${icon("trash")}Confirm deletion</div>
          <div class="mini-list">${ev.items.map((t) => `<div class="li"><span class="num small muted">${esc(t.id)}</span><span dir="auto">${esc(t.description)} · ${shortDate(t.date)}</span><span class="num">${fmt(t.amount)}</span></div>`).join("")}</div>
          <div class="confirm-actions"><button class="btn btn-danger" type="button" data-act="confirm">${icon("trash")}<span>Delete ${ev.items.length === 1 ? "transaction" : ev.items.length + " transactions"}</span></button><button class="btn" type="button" data-act="cancel">Keep</button></div></div>`;
      case "deleted":
        return `<div class="receipt"><div class="receipt-top"><span class="ok">${icon("check")}Deleted from your ledger</span><span class="range">${ev.items.length} row${ev.items.length > 1 ? "s" : ""}</span></div>
          <div class="mini-list" style="padding:4px 14px">${ev.items.map((t) => `<div class="li"><span class="num small muted">${esc(t.id)}</span><span dir="auto"><s>${esc(t.description)}</s></span><span class="num">${fmt(t.amount)}</span></div>`).join("")}</div></div>`;
      case "transaction_updated": {
        const b = ev.before, a = ev.after;
        const rows = ["amount", "category", "subcategory", "description", "date"].filter((k) => String(b[k]) !== String(a[k]));
        return `<div class="receipt"><div class="receipt-top"><span class="ok">${icon("check")}Updated in your ledger</span><span class="range">${esc(a.id)}</span></div>
          <div class="mini-list" style="padding:4px 14px">${rows.map((k) => `<div class="li"><span class="small muted">${k}</span><span dir="auto"><s class="muted">${esc(k === "amount" ? fmt(b[k]) : b[k])}</s> → <strong>${esc(k === "amount" ? fmt(a[k]) : a[k])}</strong></span><span></span></div>`).join("")}</div></div>`;
      }
      case "pending_list":
        if (!ev.items.length) return `<div class="mini muted">No open pending items.</div>`;
        return `<div class="mini"><div class="mini-head"><span>Pending</span></div><div class="mini-list">${ev.items.map((p) => `<div class="li"><span class="num small muted">${esc(p.id)}</span><span dir="auto">${esc(p.type)} · ${esc(p.description)} · due ${shortDate(p.due_date)}</span><span class="num">${fmt(p.amount)}</span></div>`).join("")}</div></div>`;
      case "error": {
        const what = ev.error === "storage_unavailable" ? "Ledger unavailable — nothing was saved." :
          ev.error === "exchange_rates_unavailable" ? "Live exchange rate unavailable — nothing was converted." :
          ev.error === "gemini_unavailable" ? "Gemini AI unavailable." : "Something went wrong.";
        return `<div class="err-card">${icon("alert")}<span><strong>${esc(what)}</strong><br>${esc(ev.message || "")}</span></div>`;
      }
      default: return "";
    }
  }

  function traceHTML(trace) {
    if (!trace.length) return "";
    const isLlm = (t) => t.tool === "llm" || t.tool === "gemini";
    const engineName = (t) => (t.engine === "demo-ai" ? "demo AI (scripted)" : "gemini");
    const demo = trace.some((t) => t.engine === "demo-ai");
    const tools = trace.filter((t) => !isLlm(t)).length;
    const total = trace.reduce((s, t) => s + (t.ms || 0), 0);
    const args = (a) => a ? Object.entries(a).filter(([, v]) => v !== "" && v != null).slice(0, 4)
      .map(([k, v]) => `${k}=${typeof v === "string" ? JSON.stringify(v.length > 28 ? v.slice(0, 26) + "…" : v) : Array.isArray(v) ? `[${v.length}]` : v}`).join(", ") : "";
    return `<details class="trace"><summary>${icon("chevron")}How Mizan handled this · ${tools} tool call${tools === 1 ? "" : "s"} · ${(total / 1000).toFixed(1)}s${demo ? " · Demo Mode" : ""}</summary><ol>${trace.map((t) =>
      `<li class="${t.ok ? "" : "bad"}">${isLlm(t) ? `${engineName(t)}${t.calls && t.calls.length ? " → " + esc(t.calls.join(", ")) : " → reply"}` : `${esc(t.tool)}(${esc(args(t.args))})${t.ok ? "" : " ✕ " + esc(t.error || "")}`} <span class="ms">${t.ms} ms</span></li>`).join("")}</ol></details>`;
  }

  function wireConfirm(scope) {
    $$(".confirm", scope).forEach((card) => {
      card.addEventListener("click", async (e) => {
        const b = e.target.closest("[data-act]");
        if (!b || card.classList.contains("is-done")) return;
        $$("button", card).forEach((x) => (x.disabled = true));
        card.classList.add("is-done");
        await send(null, { act: b.dataset.act, token: card.dataset.token, label: b.dataset.act === "confirm" ? "Confirm delete" : "Keep it" });
      });
    });
  }

  async function send(text, action) {
    if (state.busy) return;
    state.busy = true; sendBtn.disabled = true;
    addUser(action ? action.label : text);
    const done = addTyping();
    try {
      const res = action
        ? await api(`/api/${action.act === "confirm" ? "confirm" : "cancel"}`, { method: "POST", body: { session_id: state.sid, token: action.token } })
        : await api("/api/chat", { method: "POST", body: { session_id: state.sid, message: text } });
      state.sid = res.session_id; safeSet("mizan.sid", state.sid);
      done(); addAgent(res);
      // A new message expires any older confirmation cards.
      if (!action) $$(".confirm:not(.is-done)").forEach((c) => { if (!res.events.some((e) => e.token === c.dataset.token)) { c.classList.add("is-done"); $$("button", c).forEach((x) => (x.disabled = true)); } });
    } catch (e) {
      done();
      addAgent({ reply: e.data && e.data.error === "gemini_not_configured" ? "Gemini isn't configured yet. Add GEMINI_API_KEY to .env and restart the server." : `The request failed: ${e.message}`, events: [], trace: [] });
    } finally {
      state.busy = false; sendBtn.disabled = false; input.focus();
    }
  }

  form.addEventListener("submit", (e) => {
    e.preventDefault();
    const text = input.value.trim();
    if (!text) return;
    input.value = ""; autosize();
    send(text);
  });
  input.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey && !e.isComposing) { e.preventDefault(); form.requestSubmit(); }
  });
  function autosize() { input.style.height = "auto"; input.style.height = Math.min(input.scrollHeight, 140) + "px"; }
  input.addEventListener("input", autosize);
  $("#chips").addEventListener("click", (e) => { const c = e.target.closest(".chip"); if (c) send(c.textContent.trim()); });
  $("#newChatBtn").addEventListener("click", () => {
    state.sid = null; safeSet("mizan.sid", null);
    thread.innerHTML = "";
    const w = document.createElement("div");
    w.className = "welcome"; w.innerHTML = `<p class="welcome-title">New conversation.</p><p class="welcome-sub">Your records stay in your local ledger.</p>`;
    thread.appendChild(w); input.focus();
  });
  $("#refreshBtn").addEventListener("click", () => { loadHealth(); loadDashboard(); if ($("#view-ledger").classList.contains("is-active")) loadLedger(); });

  // ---------------------------------------------------------------- boot
  window.addEventListener("hashchange", () => show((location.hash || "#overview").slice(1)));
  show((location.hash || "#overview").slice(1));
  loadHealth().then(loadDashboard);
})();
