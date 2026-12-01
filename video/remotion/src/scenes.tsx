import React from "react";
import { Img, OffthreadVideo, staticFile } from "remotion";
import assets from "./assets.json";
import {
  AbsoluteFill, BeamMark, C, Caption, Card, CHAT, Clip, CodePanel, F, FULL, interpolate, LiveClip, Rise, SectionTag,
  Snippet, spring, useCurrentFrame, useVideoConfig, ease,
} from "./ui";

const clips = assets.clips as unknown as Record<string, Clip>;
const snip = (i: number) => assets.snippets[i] as Snippet;
type P = { d: number };

const Paper: React.FC<{ children: React.ReactNode; dark?: boolean }> = ({ children, dark }) => (
  <AbsoluteFill style={{ background: dark ? C.forest900 : C.paper, fontFamily: F.body, color: dark ? "#E9EFEA" : C.ink }}>
    {children}
  </AbsoluteFill>
);
const H1: React.FC<{ children: React.ReactNode; dark?: boolean; size?: number }> = ({ children, dark, size = 64 }) => (
  <div style={{ font: `400 ${size}px/1.12 ${F.display}`, letterSpacing: -1, color: dark ? "#fff" : C.ink }}>{children}</div>
);

// 1 ─ Intro ─────────────────────────────────────────────────────────────
export const S1Intro: React.FC<P> = () => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  const draw = interpolate(f, [8, 50], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
  const settle = spring({ frame: f - 40, fps, config: { damping: 7, stiffness: 60, mass: 1.2 } });
  const tilt = interpolate(settle, [0, 1], [-14, 0]);
  return (
    <Paper dark>
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", flexDirection: "column", gap: 34 }}>
        <BeamMark size={220} color={C.brassLight} draw={draw} tilt={tilt} />
        <Rise delay={58}><div style={{ font: `400 132px/1 ${F.display}`, letterSpacing: -3, color: "#fff" }}>
          Mizan <span style={{ color: C.brassLight, fontWeight: 300 }}>AI</span></div></Rise>
        <Rise delay={70}><div style={{ font: `400 40px ${F.arabic}`, color: "#9DB5A9", marginTop: -10 }}>ميزان</div></Rise>
        <Rise delay={84}><div style={{ font: `400 40px ${F.body}`, color: "#D7E3DB" }}>Your Intelligent Personal Finance Agent</div></Rise>
      </AbsoluteFill>
      <Rise delay={110} style={{ position: "absolute", bottom: 70, width: "100%", textAlign: "center", font: `400 24px ${F.body}`, color: "#8FA79A" }}>
        University MIS project · AI agent demonstration · Gemini + Google Sheets
      </Rise>
    </Paper>
  );
};

// 2 ─ Problem ───────────────────────────────────────────────────────────
const Bubble: React.FC<{ text: string; rtl?: boolean; delay: number }> = ({ text, rtl, delay }) => (
  <Rise delay={delay} style={{ alignSelf: "flex-end" }}>
    <div dir={rtl ? "rtl" : "ltr"} style={{ background: C.forest900, color: "#F1F5F2", padding: "18px 26px",
      borderRadius: rtl ? "22px 22px 22px 6px" : "22px 22px 6px 22px", font: `400 30px ${rtl ? F.arabic : F.body}` }}>{text}</div>
  </Rise>
);
export const S2Problem: React.FC<P> = () => {
  const lines = ["Logging every purchase by hand is tedious.", "Simple questions need formulas and filters.", "People mix Arabic, English and other currencies."];
  return (
    <Paper>
      <SectionTag label="The problem" />
      <div style={{ position: "absolute", left: 96, top: 210, width: 900, display: "flex", flexDirection: "column", gap: 46 }}>
        {lines.map((l, i) => (
          <Rise key={i} delay={20 + i * 85} style={{ display: "flex", gap: 26, alignItems: "baseline" }}>
            <span style={{ width: 46, height: 3, background: C.brass, flex: "none", transform: "translateY(-14px)" }} />
            <H1 size={54}>{l}</H1>
          </Rise>
        ))}
        <Rise delay={300} style={{ marginTop: 30 }}>
          <div style={{ font: `500 44px ${F.display}`, color: C.moss }}>Mizan: one sentence, in either language.</div>
        </Rise>
      </div>
      <div style={{ position: "absolute", right: 120, top: 280, width: 620, display: "flex", flexDirection: "column", gap: 24 }}>
        <Bubble delay={330} text="I spent 150 SAR on groceries today." />
        <Bubble delay={360} rtl text="صرفت 75 ريال على البنزين اليوم." />
        <Bubble delay={390} text="How much is 250 USD in riyals?" />
      </div>
      <Caption text="Typing one sentence replaces forms, categories and formulas" delay={330} />
    </Paper>
  );
};

// 3 ─ Platform ──────────────────────────────────────────────────────────
export const S3Platform: React.FC<P> = () => {
  const reasons = [
    ["Function calling", "Gemini chooses a tool and fills its arguments; Mizan's code does the work"],
    ["Arabic understanding", "Handles mixed Arabic and English input"],
    ["One free API key", "The only secret the design needs"],
    ["Demo Mode for this recording", "No key: a scripted engine replaces the AI. Tools, data and exchange rates stay real"],
  ];
  return (
    <Paper>
      <SectionTag label="AI platform" />
      <Rise delay={10} style={{ position: "absolute", left: 96, top: 200 }}>
        <Card dark style={{ width: 640, padding: "46px 50px" }}>
          <div style={{ font: `400 24px ${F.body}`, color: "#9DB5A9" }}>Agent brain</div>
          <div style={{ font: `400 72px/1.1 ${F.display}`, color: "#fff", marginTop: 10 }}>Google Gemini</div>
          <div style={{ marginTop: 26, display: "flex", gap: 12, flexWrap: "wrap" }}>
            {["google-genai SDK", "function calling", "temperature 0.2", "gemini-2.5-flash"].map((t) => (
              <span key={t} style={{ font: `400 22px ${F.mono}`, color: C.brassLight, border: "1px solid rgba(201,164,95,.4)", padding: "6px 14px", borderRadius: 10 }}>{t}</span>
            ))}
          </div>
        </Card>
      </Rise>
      <div style={{ position: "absolute", left: 830, top: 200, width: 960, display: "flex", flexDirection: "column", gap: 22 }}>
        {reasons.map(([h, b], i) => (
          <Rise key={h} delay={60 + i * 70}>
            <Card style={{ padding: "24px 32px" }}>
              <div style={{ font: `500 34px ${F.display}` }}>{h}</div>
              <div style={{ font: `400 26px ${F.body}`, color: C.graphite, marginTop: 6 }}>{b}</div>
            </Card>
          </Rise>
        ))}
      </div>
      <Rise delay={400} style={{ position: "absolute", left: 96, top: 620, width: 640, font: `400 24px/1.5 ${F.body}`, color: C.graphite }}>
        The original project also used Gemini, through the retired <code style={{ fontFamily: F.mono }}>google-generativeai</code> SDK
        and <code style={{ fontFamily: F.mono }}>gemini-1.5-flash</code>. Mizan moves to the current SDK.
      </Rise>
      <Caption text="Designed for Gemini · this video runs in clearly labelled Demo Mode" delay={30} />
    </Paper>
  );
};

// 4 ─ Architecture ──────────────────────────────────────────────────────
export const S4Architecture: React.FC<P> = ({ d }) => {
  const f = useCurrentFrame();
  const t = f / d;
  // camera keyframes over the 1280×720 diagram rendered at 1.5× (1920×1080)
  const keys = [
    { at: 0.0, s: 1, x: 640, y: 360 }, { at: 0.16, s: 1, x: 640, y: 360 },
    { at: 0.24, s: 1.3, x: 420, y: 330 }, { at: 0.4, s: 1.3, x: 420, y: 330 },
    { at: 0.48, s: 1.3, x: 690, y: 400 }, { at: 0.62, s: 1.3, x: 690, y: 400 },
    { at: 0.7, s: 1.3, x: 860, y: 430 }, { at: 0.8, s: 1.3, x: 860, y: 430 },
    { at: 0.86, s: 1, x: 640, y: 360 }, { at: 1, s: 1, x: 640, y: 360 },
  ];
  const k = keys.findIndex((q) => q.at > t);
  const a = keys[Math.max(0, k - 1)], b = keys[k === -1 ? keys.length - 1 : k];
  const p = b.at === a.at ? 1 : ease(Math.min(1, Math.max(0, (t - a.at) / (b.at - a.at))));
  const s = a.s + (b.s - a.s) * p, x = a.x + (b.x - a.x) * p, y = a.y + (b.y - a.y) * p;
  const base = 1.5;
  const envOn = interpolate(t, [0.86, 0.9], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const caps = ["Browser → Python server (FastAPI)", "Agent loop: instructions + conversation + 10 tools → AI engine (Gemini, or Demo Mode)", "Tools with guardrails use the local ledger or the exchange-rate API", "External services: the live exchange-rate API (and Gemini when a key is set)"];
  const cap = t < 0.4 ? caps[0] : t < 0.62 ? caps[1] : t < 0.8 ? caps[2] : caps[3];
  return (
    <Paper>
      <AbsoluteFill style={{ transform: `translate(${960 - x * base * s}px, ${540 - y * base * s}px) scale(${base * s})`, transformOrigin: "0 0", opacity: 1 - envOn * 0.85 }}>
        <Img src={staticFile("architecture.svg")} style={{ width: 1280, height: 720 }} />
      </AbsoluteFill>
      <div style={{ position: "absolute", right: 110, top: 190, opacity: envOn, transform: `translateY(${(1 - envOn) * 20}px)` }}>
        <Card style={{ width: 1100, padding: "26px 34px" }}>
          <div style={{ font: `500 28px ${F.display}`, marginBottom: 14 }}>Configuration · <span style={{ fontFamily: F.mono, fontSize: 24 }}>.env</span> <span style={{ font: `400 22px ${F.body}`, color: C.stone }}>(template with placeholders, never the real file)</span></div>
          <div style={{ font: `400 21px/1.6 ${F.mono}`, whiteSpace: "pre" }}>
            {(assets.env as string[]).filter((l) => l.trim()).map((l, i) => (
              <div key={i} style={{ color: l.startsWith("#") ? "#8A8D85" : C.ink }}>{l}</div>
            ))}
          </div>
        </Card>
      </div>
      <Caption text={envOn > 0.5 ? "Optional Gemini key in .env; without it Mizan runs in Demo Mode" : cap} delay={10} />
    </Paper>
  );
};

// 5 ─ Prompt + logic ────────────────────────────────────────────────────
export const S5Logic: React.FC<P> = ({ d }) => {
  const f = useCurrentFrame();
  const order = [0, 1, 2, 3];
  const per = d / order.length;
  const idx = Math.min(order.length - 1, Math.floor(f / per));
  const local = f - idx * per;
  const op = interpolate(local, [0, 12, per - 12, per], [0, 1, 1, 0], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const capts = ["The system prompt defines the role and the rules", "Enforced in code: the amount comes from the user or a live conversion",
    "The agent loop: Gemini chooses tools, code runs them, results go back", "Deleting only creates a request; the user must press Confirm"];
  return (
    <Paper>
      <SectionTag label="System prompt and agent logic" />
      <AbsoluteFill style={{ alignItems: "center", justifyContent: "center", paddingTop: 30 }}>
        <div key={idx} style={{ opacity: op, transform: `translateY(${(1 - op) * 16}px)` }}>
          <ResetFrame offset={idx * per}><CodePanel s={snip(order[idx])} fontSize={idx === 2 ? 19 : 22} width={1500} /></ResetFrame>
        </div>
      </AbsoluteFill>
      <Caption text={capts[idx]} delay={0} />
    </Paper>
  );
};

/** Re-bases useCurrentFrame for children (so each code panel animates from its own start). */
import { Sequence } from "remotion";
const ResetFrame: React.FC<{ offset: number; children: React.ReactNode }> = ({ offset, children }) => (
  <Sequence from={Math.round(offset)} layout="none">{children}</Sequence>
);

// 6 ─ External integration ────────────────────────────────────────────
export const S6External: React.FC<P> = () => {
  const raw = clips.api_raw;
  const chips = ["GET https://open.er-api.com/v6/latest/USD", "No account, no API key", "Live rates + last-update time (JSON)", "1-hour cache · honest error if unreachable"];
  return (
    <Paper>
      <SectionTag label="External integration · live exchange rates" />
      <Rise delay={8} style={{ position: "absolute", left: 80, top: 150 }}>
        <CodePanel s={snip(4)} fontSize={14} width={raw ? 950 : 1180} />
      </Rise>
      {raw && (
        <Rise delay={70} style={{ position: "absolute", right: 50, top: 160 }}>
          <Card style={{ width: 800, height: 500, overflow: "hidden", padding: 0 }}>
            <div style={{ height: 46, background: C.forest900, color: "#fff", display: "flex", alignItems: "center", gap: 10, padding: "0 18px", font: `500 18px ${F.body}` }}>
              <span style={{ width: 10, height: 10, borderRadius: 5, background: "#6FCF97" }} />Real API response (recorded)</div>
            <div style={{ width: 1280, height: 720, transform: "scale(0.625)", transformOrigin: "0 0" }}>
              <OffthreadVideo src={staticFile(raw.src)} muted style={{ width: 1280, height: 720 }} />
            </div>
          </Card>
        </Rise>
      )}
      <div style={{ position: "absolute", right: 70, ...(raw ? { top: 690 } : { top: 200 }), display: "flex", flexWrap: "wrap", gap: 12, width: raw ? 800 : 560 }}>
        {chips.map((c, i) => (
          <Rise key={c} delay={150 + i * 35}>
            <div style={{ font: `500 20px ${i === 0 ? F.mono : F.body}`, background: C.mossSoft, color: C.forest700, padding: "9px 16px", borderRadius: 12 }}>{c}</div>
          </Rise>
        ))}
      </div>
      <Caption text="Mizan → HTTPS → ExchangeRate-API (open access) → live rates in JSON" delay={20} />
    </Paper>
  );
};

// 7–13 ─ live clips ─────────────────────────────────────────────────────
export const S7Dashboard: React.FC<P> = ({ d }) => (
  <LiveClip clip={clips.dashboard_tour} durationInFrames={d}
    caption="Dashboard · earlier months are labelled sample data · Demo Mode badge at the top"
    camera={(m) => [{ at: 0, ...FULL }, { at: 2.5, s: 1.6, cx: 600, cy: 300 }, { at: 6, s: 1.6, cx: 600, cy: 300 }, { at: 7, ...FULL }]} />
);
export const S8Logging: React.FC<P> = ({ d }) => (
  <LiveClip clip={clips.s1_logging} durationInFrames={d}
    caption="Scenario 1 · scripted AI → real record_transaction → saved to the ledger" auto />
);
export const S9Clarify: React.FC<P> = ({ d }) => (
  <LiveClip clip={clips.s1_clarify} durationInFrames={d} caption="Missing amount → the agent asks instead of guessing" auto />
);
export const S10Fx: React.FC<P> = ({ d }) => (
  <LiveClip clip={clips.fx_demo} durationInFrames={d}
    caption="Real external API call · convert_currency → live rate from open.er-api.com" auto />
);
export const S11Questions: React.FC<P> = ({ d }) => (
  <LiveClip clip={clips.s2_questions} durationInFrames={d} caption="Scenario 2 · totals computed by code from the saved transactions" auto />
);
export const S12Report: React.FC<P> = ({ d }) => (
  <LiveClip clip={clips.s2_report} durationInFrames={d} caption="Unusual spending flagged · monthly report from real transactions"
    auto />
);
export const S13Delete: React.FC<P> = ({ d }) => (
  <LiveClip clip={clips.s2_delete} durationInFrames={d}
    caption="Delete needs confirmation · removed only after Confirm" auto />
);

// 14 ─ Testing ──────────────────────────────────────────────────────────
export const S14Testing: React.FC<P> = () => {
  const r = assets.results as { offline: { passed: number; failed: number } | null; fx: { request: string; rate: string; result: string; updated: string }[] };
  const Col: React.FC<{ tag: string; tone: "ok" | "demo"; title: string; delay: number; children: React.ReactNode }> = ({ tag, tone, title, delay, children }) => (
    <Rise delay={delay}>
      <Card style={{ width: 540, minHeight: 560, padding: "30px 34px" }}>
        <span style={{ display: "inline-block", font: `600 16px ${F.body}`, letterSpacing: 0.8, textTransform: "uppercase", padding: "5px 12px", borderRadius: 8,
          background: tone === "ok" ? C.mossSoft : "#FFF1D6", color: tone === "ok" ? C.forest700 : "#7A4B00" }}>{tag}</span>
        <div style={{ font: `500 32px/1.2 ${F.display}`, margin: "18px 0 14px" }}>{title}</div>
        {children}
      </Card>
    </Rise>
  );
  return (
    <Paper>
      <SectionTag label="Testing · verified vs demonstrated" />
      <div style={{ position: "absolute", left: 96, top: 190, display: "flex", gap: 34 }}>
        <Col tag="Verified" tone="ok" title="Offline unit tests" delay={10}>
          <div style={{ font: `500 96px/1.1 ${F.mono}`, color: C.moss }}>{r.offline ? `${r.offline.passed}/${r.offline.passed + r.offline.failed}` : "—"}</div>
          <div style={{ font: `400 23px/1.45 ${F.body}`, color: C.graphite, marginTop: 10 }}>Guardrails, Arabic input, conversion rules, storage and API failures, delete confirmation, and every Demo Mode scenario.</div>
        </Col>
        <Col tag="Verified live" tone="ok" title="Exchange-rate API (real calls)" delay={45}>
          {r.fx.map((x) => (
            <div key={x.request} style={{ padding: "10px 0", borderTop: `1px solid ${C.line}` }}>
              <div style={{ font: `500 25px ${F.mono}` }}>{x.request}</div>
              <div style={{ font: `500 25px ${F.mono}`, color: C.moss }}>= {x.result}</div>
            </div>
          ))}
          <div style={{ font: `400 18px ${F.body}`, color: C.stone, marginTop: 10 }}>No API key · Rates By Exchange Rate API</div>
        </Col>
        <Col tag="Demonstrated" tone="demo" title="Demo Mode AI" delay={80}>
          <div style={{ font: `400 24px/1.5 ${F.body}`, color: C.graphite }}>
            In this video the AI's choices and wording are <b>scripted</b>.<br /><br />
            The tool calls, saved data, totals and exchange rates shown are <b>real</b>.<br /><br />
            The Gemini connection was <b>not exercised</b> in this recording.
          </div>
        </Col>
      </div>
      <Caption text="Full test list and API evidence: TEST_RESULTS.md" delay={30} />
    </Paper>
  );
};

// 15 ─ Challenges ───────────────────────────────────────────────────────
export const S15Challenges: React.FC<P> = () => {
  const rows = [
    ["The original Gemini model and SDK were retired", "Moved to google-genai with a configurable model"],
    ["Google Sheets + Cloud credentials too heavy for a demo", "Local ledger + a public API that needs no key"],
    ["No API key available to record the demo", "Demo Mode: scripted AI, clearly labelled, real tools"],
    ["Tests found credit-card debts filed as Bills", "Added keyword rules for money owed"],
  ];
  return (
    <Paper>
      <SectionTag label="Challenges and solutions" />
      <div style={{ position: "absolute", left: 96, right: 96, top: 210, display: "flex", flexDirection: "column", gap: 22 }}>
        {rows.map(([c, s], i) => (
          <Rise key={c} delay={10 + i * 55}>
            <Card style={{ display: "grid", gridTemplateColumns: "1fr 60px 1fr", alignItems: "center", padding: "26px 36px" }}>
              <div style={{ font: `400 30px ${F.body}`, color: C.graphite }}>{c}</div>
              <div style={{ font: `400 34px ${F.body}`, color: C.brass, textAlign: "center" }}>→</div>
              <div style={{ font: `500 30px ${F.body}`, color: C.forest700 }}>{s}</div>
            </Card>
          </Rise>
        ))}
      </div>
      <Caption text="Real problems from this project, and how they were solved" delay={20} />
    </Paper>
  );
};

// 16 ─ Credits ──────────────────────────────────────────────────────────
export const S16Credits: React.FC<P> = ({ d }) => {
  const f = useCurrentFrame();
  const outro = interpolate(f, [d - 150, d - 120], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" });
  const kept = ["Idea: natural-language entry with Gemini", "Transaction layout and types", "Base category list, relative dates", "MIT license and credit"];
  const added = ["Function-calling agent with 10 tools", "Live currency conversion (external API)", "Questions, reports, unusual-spending checks", "Safe delete, Arabic, SAR, new design, tests"];
  const Col: React.FC<{ title: string; items: string[]; delay: number; dark?: boolean }> = ({ title, items, delay, dark }) => (
    <Rise delay={delay}>
      <Card dark={dark} style={{ width: 820, padding: "34px 40px" }}>
        <div style={{ font: `500 32px ${F.display}`, color: dark ? C.brassLight : C.ink, marginBottom: 20 }}>{title}</div>
        {items.map((t) => <div key={t} style={{ font: `400 28px/1.5 ${F.body}`, marginBottom: 12, display: "flex", gap: 14 }}><span style={{ color: C.brass }}>—</span>{t}</div>)}
      </Card>
    </Rise>
  );
  return (
    <Paper>
      <div style={{ opacity: 1 - outro }}>
        <SectionTag label="Original project and our contribution" />
        <div style={{ position: "absolute", left: 96, top: 190, display: "flex", gap: 48 }}>
          <Col delay={10} title="Kept from Spritan/expense_tracker (MIT)" items={kept} />
          <Col delay={60} dark title="Built for Mizan AI" items={added} />
        </div>
        <Rise delay={120} style={{ position: "absolute", left: 96, bottom: 130, font: `400 24px ${F.body}`, color: C.stone }}>
          Original copyright and MIT license preserved · see NOTICE.md
        </Rise>
      </div>
      <AbsoluteFill style={{ background: C.forest900, opacity: outro, alignItems: "center", justifyContent: "center", flexDirection: "column", gap: 26 }}>
        <BeamMark size={150} color={C.brassLight} />
        <div style={{ font: `400 96px ${F.display}`, color: "#fff" }}>Mizan <span style={{ color: C.brassLight, fontWeight: 300 }}>AI</span></div>
        <div style={{ font: `400 34px ${F.body}`, color: "#D7E3DB" }}>Thank you for watching</div>
      </AbsoluteFill>
    </Paper>
  );
};

export const SCENES: Record<number, React.FC<P>> = {
  1: S1Intro, 2: S2Problem, 3: S3Platform, 4: S4Architecture, 5: S5Logic, 6: S6External, 7: S7Dashboard, 8: S8Logging,
  9: S9Clarify, 10: S10Fx, 11: S11Questions, 12: S12Report, 13: S13Delete, 14: S14Testing, 15: S15Challenges, 16: S16Credits,
};
