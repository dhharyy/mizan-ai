import React from "react";
import {
  AbsoluteFill, Easing, Freeze, interpolate, OffthreadVideo, Sequence, Series, spring, staticFile,
  useCurrentFrame, useVideoConfig,
} from "remotion";
import { loadFont as loadReadex } from "@remotion/google-fonts/ReadexPro";
import { loadFont as loadPlex } from "@remotion/google-fonts/IBMPlexSans";
import { loadFont as loadPlexAr } from "@remotion/google-fonts/IBMPlexSansArabic";
import { loadFont as loadMono } from "@remotion/google-fonts/IBMPlexMono";

const readex = loadReadex("normal", { weights: ["300", "400", "500"], subsets: ["latin", "arabic"] });
const plex = loadPlex("normal", { weights: ["400", "500", "600"], subsets: ["latin"] });
const plexAr = loadPlexAr("normal", { weights: ["400", "500"], subsets: ["arabic"] });
const mono = loadMono("normal", { weights: ["400", "500"], subsets: ["latin"] });

export const C = {
  forest950: "#0A241B", forest900: "#0F3226", forest800: "#164233", forest700: "#1F5441",
  moss: "#2E6A51", mossSoft: "#E2ECE5", paper: "#F5F3EE", surface: "#FCFBF8", surface2: "#F0EEE8",
  ink: "#18201C", graphite: "#43463F", stone: "#6B6E67", line: "#E3E0D8", lineStrong: "#D3CFC4",
  brass: "#A88142", brassLight: "#C9A45F", brassSoft: "#EFE5D2", ember: "#AE4330", emberSoft: "#F6E6E0",
};
export const F = {
  display: `${readex.fontFamily}, ${plexAr.fontFamily}, sans-serif`,
  body: `${plex.fontFamily}, ${plexAr.fontFamily}, sans-serif`,
  mono: `${mono.fontFamily}, monospace`,
  arabic: `${plexAr.fontFamily}, sans-serif`,
};

export const ease = Easing.bezier(0.2, 0.7, 0.2, 1);

export const useFade = (durationInFrames: number, inF = 12, outF = 12) => {
  const f = useCurrentFrame();
  return interpolate(f, [0, inF, durationInFrames - outF, durationInFrames], [0, 1, 1, 0], {
    extrapolateLeft: "clamp", extrapolateRight: "clamp",
  });
};

/** Element that rises + fades in at `delay` frames. */
export const Rise: React.FC<{ delay?: number; children: React.ReactNode; style?: React.CSSProperties; dist?: number }> = ({
  delay = 0, children, style, dist = 18,
}) => {
  const f = useCurrentFrame();
  const p = interpolate(f - delay, [0, 18], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
  return <div style={{ opacity: p, transform: `translateY(${(1 - p) * dist}px)`, ...style }}>{children}</div>;
};

/** Small brand mark: balance beam. `tilt` in degrees. */
export const BeamMark: React.FC<{ size?: number; color?: string; tilt?: number; draw?: number }> = ({
  size = 64, color = C.brass, tilt = 0, draw = 1,
}) => {
  const len = 120;
  return (
    <svg width={size} height={size} viewBox="0 0 32 32" style={{ overflow: "visible" }}>
      <g fill="none" stroke={color} strokeLinecap="round" strokeLinejoin="round">
        <path d="M16 6v19M9 27h14" strokeWidth={2} strokeDasharray={len} strokeDashoffset={len * (1 - draw)} />
        <g transform={`rotate(${tilt} 16 10)`}>
          <path d="M4 10h24" strokeWidth={2} strokeDasharray={len} strokeDashoffset={len * (1 - draw)} />
          <g transform={`rotate(${-tilt} 4 10)`}>
            <path d="M4 10l-3 7.2a3.2 3.2 0 0 0 6 0Z" strokeWidth={1.5} opacity={draw} />
          </g>
          <g transform={`rotate(${-tilt} 28 10)`}>
            <path d="M28 10l-3 7.2a3.2 3.2 0 0 0 6 0Z" strokeWidth={1.5} opacity={draw} />
          </g>
          <circle cx={16} cy={10} r={2.1} fill={color} stroke="none" opacity={draw} />
        </g>
      </g>
    </svg>
  );
};

/** Section label shown at the top-left of explanatory scenes. */
export const SectionTag: React.FC<{ label: string; dark?: boolean }> = ({ label, dark }) => (
  <Rise style={{ position: "absolute", left: 96, top: 72, display: "flex", alignItems: "center", gap: 14 }}>
    <BeamMark size={30} color={dark ? C.brassLight : C.brass} />
    <span style={{ font: `500 22px ${F.display}`, color: dark ? "#B8CABF" : C.stone, letterSpacing: 0.3 }}>{label}</span>
  </Rise>
);

/** Caption bar at the bottom (silent video): what is happening on screen. */
export const Caption: React.FC<{ text: string; live?: boolean; demo?: boolean; delay?: number }> = ({ text, live, demo, delay = 8 }) => {
  const f = useCurrentFrame();
  const p = interpolate(f - delay, [0, 14], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
  return (
    <div style={{
      position: "absolute", left: 48, bottom: 40, maxWidth: 1180, display: "flex", alignItems: "center", gap: 14,
      padding: "14px 22px", borderRadius: 14, background: "rgba(10,36,27,.92)", color: "#F1F5F2",
      font: `500 24px ${F.body}`, opacity: p, transform: `translateY(${(1 - p) * 14}px)`,
      boxShadow: "0 10px 30px rgba(0,0,0,.25)",
    }}>
      {demo && (
        <span style={{ display: "inline-flex", alignItems: "center", gap: 8, font: `600 15px ${F.body}`, color: "#3D2600",
          background: "#F2C46D", padding: "4px 10px", borderRadius: 8, letterSpacing: 0.6, textTransform: "uppercase", whiteSpace: "nowrap" }}>
          Demo Mode
        </span>
      )}
      {live && (
        <span style={{ display: "inline-flex", alignItems: "center", gap: 8, font: `600 16px ${F.body}`, color: "#6FCF97",
          letterSpacing: 1, textTransform: "uppercase", whiteSpace: "nowrap" }}>
          <span style={{ width: 10, height: 10, borderRadius: 5, background: "#6FCF97", boxShadow: "0 0 0 4px rgba(111,207,151,.2)" }} />
          Live
        </span>
      )}
      <span>{text}</span>
    </div>
  );
};

export const Card: React.FC<{ children: React.ReactNode; style?: React.CSSProperties; dark?: boolean }> = ({ children, style, dark }) => (
  <div style={{
    background: dark ? C.forest900 : C.surface, color: dark ? "#E9EFEA" : C.ink,
    border: `1px solid ${dark ? C.forest800 : C.line}`, borderRadius: 24,
    boxShadow: "0 1px 0 rgba(24,32,28,.04), 0 24px 60px -30px rgba(15,50,38,.35)", ...style,
  }}>{children}</div>
);

// ---------------------------------------------------------------- code
const KW = /\b(def|return|if|not|for|in|raise|class|const|function|case|switch|try|catch|await|async|else|elif|and|or|None|True|False|from|import)\b/g;
const tokenize = (line: string) => {
  const parts: { t: string; c?: string }[] = [];
  const re = /(#.*$|\/\/.*$|"(?:[^"\\]|\\.)*"|'(?:[^'\\]|\\.)*'|`[^`]*`|\b\d+(?:\.\d+)?\b|\b[A-Za-z_][A-Za-z0-9_]*\b)/g;
  let last = 0; let m: RegExpExecArray | null;
  while ((m = re.exec(line))) {
    if (m.index > last) parts.push({ t: line.slice(last, m.index) });
    const s = m[0];
    let c: string | undefined;
    if (s.startsWith("#") || s.startsWith("//")) c = "#8A8D85";
    else if (/^["'`]/.test(s)) c = "#2E6A51";
    else if (/^\d/.test(s)) c = "#A06A1F";
    else if (s.match(KW)) c = "#7A3E8E";
    else if (/^[A-Z_]{3,}$/.test(s)) c = "#A06A1F";
    parts.push({ t: s, c });
    last = m.index + s.length;
  }
  if (last < line.length) parts.push({ t: line.slice(last) });
  return parts;
};

export type Snippet = { file: string; first_line: number; title: string; note: string; lines: string[]; nums?: (number | null)[]; highlight: number[] };

export const CodePanel: React.FC<{ s: Snippet; fontSize?: number; width?: number; reveal?: boolean }> = ({ s, fontSize = 21, width = 1180, reveal = true }) => {
  const f = useCurrentFrame();
  const lh = fontSize * 1.55;
  return (
    <Card style={{ width, overflow: "hidden" }}>
      <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", padding: "16px 26px",
        background: C.surface2, borderBottom: `1px solid ${C.line}` }}>
        <span style={{ font: `500 22px ${F.display}`, color: C.ink }}>{s.title}</span>
        <span style={{ font: `400 17px ${F.mono}`, color: C.stone }}>{s.file}:{s.first_line}</span>
      </div>
      <div style={{ padding: "18px 0", font: `400 ${fontSize}px/${lh}px ${F.mono}`, color: C.ink }}>
        {s.lines.map((line, i) => {
          const hl = s.highlight.includes(i);
          const hp = reveal ? interpolate(f - 25 - i * 0.6, [0, 12], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 1;
          const glow = hl ? interpolate(f, [40, 60], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp" }) : 0;
          return (
            <div key={i} style={{ display: "flex", opacity: hp, background: `rgba(168,129,66,${0.16 * glow})`,
              boxShadow: hl ? `inset 4px 0 0 rgba(168,129,66,${glow})` : undefined, paddingRight: 24 }}>
              <span style={{ width: 70, textAlign: "right", paddingRight: 20, color: "#B3B5AE", flex: "none" }}>{s.nums ? (s.nums[i] ?? "⋮") : s.first_line + i}</span>
              <span style={{ whiteSpace: "pre" }}>{tokenize(line).map((p, k) => <span key={k} style={{ color: p.c }}>{p.t}</span>)}</span>
            </div>
          );
        })}
      </div>
    </Card>
  );
};

// ---------------------------------------------------------------- live clip player
export type Clip = {
  src: string; duration: number; cuts: [number, number][];
  marks: { t: number; label: string; text?: string; box?: { x: number; y: number; w: number; h: number } | null }[];
  sheet?: { src?: string; offset_seconds: number; duration?: number };
};

type Seg = { a: number; b: number };
const segmentsOf = (clip: Clip): Seg[] => {
  const segs: Seg[] = []; let cur = 0;
  for (const [a, b] of [...clip.cuts].sort((x, y) => x[0] - y[0])) {
    if (a > cur) segs.push({ a: cur, b: a });
    cur = Math.max(cur, b);
  }
  if (clip.duration > cur) segs.push({ a: cur, b: clip.duration });
  return segs;
};
export const editedLength = (clip: Clip) => segmentsOf(clip).reduce((s, g) => s + (g.b - g.a), 0);

/** Source time (s) -> output time (s) after removing the cut waits. */
const toOut = (segs: Seg[], t: number) => {
  let acc = 0;
  for (const g of segs) {
    if (t <= g.b) return acc + Math.max(0, t - g.a);
    acc += g.b - g.a;
  }
  return acc;
};

export type Cam = { at: number; s: number; cx: number; cy: number }; // at = output seconds

const camAt = (cams: Cam[], t: number) => {
  if (!cams.length) return { s: 1, cx: 960, cy: 540 };
  let prev = cams[0];
  for (const k of cams) {
    if (t < k.at) {
      const p = interpolate(t, [k.at - 0.9, k.at], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease });
      return { s: prev.s + (k.s - prev.s) * p, cx: prev.cx + (k.cx - prev.cx) * p, cy: prev.cy + (k.cy - prev.cy) * p };
    }
    prev = k;
  }
  return prev;
};

export const FULL = { s: 1, cx: 960, cy: 540 };

/** Zoom onto a message box (page pixels) with breathing room, max 1.55×. */
const fit = (b: { x: number; y: number; w: number; h: number }) => {
  const s = Math.max(1, Math.min(1.55, 1920 / (b.w + 700), 1080 / (b.h + 260)));
  return { s, cx: b.x + b.w / 2 - 180, cy: b.y + b.h / 2 };
};

/** Automatic camera: full view while typing, zoom onto each reply as it appears. */
const autoCams = (clip: Clip, segs: Seg[]): Cam[] => {
  const cams: Cam[] = [{ at: 0, ...FULL }];
  for (const m of clip.marks) {
    const t = toOut(segs, m.t);
    if (m.label === "send") cams.push({ at: t + 0.15, ...FULL });
    else if (m.label === "report") cams.push({ at: t + 0.7, ...FULL });
    else if (m.box && ["reply", "trace", "deleted"].includes(m.label)) cams.push({ at: t + 0.9, ...fit(m.box) });
  }
  return cams.sort((a, b) => a.at - b.at);
};
export const CHAT = { s: 1.42, cx: 1920 - 960 / 1.42, cy: 1080 - 540 / 1.42 };

const Segments: React.FC<{ src: string; segs: Seg[]; shift?: number; total: number; maxSrc: number }> = ({ src, segs, shift = 0, total, maxSrc }) => {
  const { fps } = useVideoConfig();
  const used = segs.reduce((s, g) => s + Math.round((g.b - g.a) * fps), 0);
  const last = segs[segs.length - 1];
  const lastFrame = Math.max(0, Math.min(Math.round((last.b + shift) * fps) - 2, Math.round(maxSrc * fps) - 2));
  return (
    <Series>
      {segs.map((g, i) => (
        <Series.Sequence key={i} durationInFrames={Math.max(1, Math.round((g.b - g.a) * fps))}>
          <OffthreadVideo src={staticFile(src)} startFrom={Math.max(0, Math.round((g.a + shift) * fps))} muted
            style={{ width: "100%", height: "100%" }} />
        </Series.Sequence>
      ))}
      {total > used && (
        <Series.Sequence durationInFrames={total - used}>
          <Freeze frame={0}>
            <OffthreadVideo src={staticFile(src)} startFrom={lastFrame} muted style={{ width: "100%", height: "100%" }} />
          </Freeze>
        </Series.Sequence>
      )}
    </Series>
  );
};

export const LiveClip: React.FC<{
  clip?: Clip; durationInFrames: number; caption: string; camera?: (m: (label: string, n?: number) => number) => Cam[];
  sheetFrom?: string; leadIn?: number; auto?: boolean;
}> = ({ clip, durationInFrames, caption, camera, sheetFrom, leadIn = 0, auto }) => {
  const f = useCurrentFrame();
  const { fps } = useVideoConfig();
  if (!clip) return <Pending caption={caption} />;
  const segs = segmentsOf(clip);
  const mark = (label: string, n = 0) => {
    const ms = clip.marks.filter((m) => m.label === label);
    return ms[n] ? toOut(segs, ms[n].t) : 0;
  };
  const cams = auto ? autoCams(clip, segs) : camera ? camera(mark) : [];
  const t = f / fps;
  const raw = camAt(cams, t);
  // keep the zoomed view inside the recording (no blank edges)
  const clamp = (v: number, lo: number, hi: number) => Math.min(hi, Math.max(lo, v));
  const cam = { s: raw.s, cx: clamp(raw.cx, 960 / raw.s, 1920 - 960 / raw.s), cy: clamp(raw.cy, 540 / raw.s, 1080 - 540 / raw.s) };
  const tx = 960 - cam.cx * cam.s, ty = 540 - cam.cy * cam.s;
  const sheetStart = sheetFrom ? mark(sheetFrom) - 0.5 : 0;
  const sheetOn = clip.sheet?.src ? interpolate(t, [sheetStart, sheetStart + 0.6], [0, 1], { extrapolateLeft: "clamp", extrapolateRight: "clamp", easing: ease }) : 0;
  return (
    <AbsoluteFill style={{ background: C.paper }}>
      <AbsoluteFill style={{ transform: `translate(${tx}px, ${ty}px) scale(${cam.s})`, transformOrigin: "0 0" }}>
        <Segments src={clip.src} segs={segs} total={durationInFrames} maxSrc={clip.duration} />
      </AbsoluteFill>
      {clip.sheet?.src && (
        <div style={{ position: "absolute", left: 56, top: 96, width: 1000, height: 600, opacity: sheetOn,
          transform: `translateY(${(1 - sheetOn) * 24}px)`, borderRadius: 18, overflow: "hidden",
          boxShadow: "0 30px 80px -20px rgba(0,0,0,.45)", border: `2px solid ${C.forest900}`, background: "#fff" }}>
          <div style={{ height: 44, background: C.forest900, color: "#fff", display: "flex", alignItems: "center", gap: 12,
            padding: "0 18px", font: `500 18px ${F.body}` }}>
            <span style={{ width: 10, height: 10, borderRadius: 5, background: "#6FCF97" }} />
            Google Sheet · live view (read-only)
          </div>
          <div style={{ position: "absolute", top: 44, left: 0, width: 1000, height: 556, overflow: "hidden" }}>
            <div style={{ width: 1280, height: 720, transform: "scale(0.78125)", transformOrigin: "0 0" }}>
              <Segments src={clip.sheet.src} segs={segs} shift={clip.sheet.offset_seconds} total={durationInFrames}
                maxSrc={clip.sheet.duration || 9999} />
            </div>
          </div>
        </div>
      )}
      <Caption text={caption} demo delay={6 + leadIn} />
    </AbsoluteFill>
  );
};

export const Pending: React.FC<{ caption: string }> = ({ caption }) => (
  <AbsoluteFill style={{ background: C.paper, alignItems: "center", justifyContent: "center" }}>
    <div style={{ font: `400 40px ${F.display}`, color: C.stone, textAlign: "center", lineHeight: 1.4 }}>
      Live recording not available yet<br />
      <span style={{ font: `400 26px ${F.body}` }}>Run the recorder against the connected app (video/README.md)</span>
    </div>
    <Caption text={caption} live />
  </AbsoluteFill>
);

export { AbsoluteFill, Sequence, spring, interpolate, useCurrentFrame, useVideoConfig };
