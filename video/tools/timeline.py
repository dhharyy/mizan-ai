"""Compute scene durations and keep the narration timestamps in sync with the video.

    python video/tools/timeline.py              # durations from word-count estimates (silent cut)
    python video/tools/timeline.py --audio DIR  # durations from DIR/scene01.wav ... scene16.wav (final cut)

Writes video/remotion/src/timeline.json (read by the Remotion composition) and rewrites the
"· m:ss–m:ss" timestamps in NARRATION_SCRIPT.md headings.
"""
import json
import re
import subprocess
import sys
from pathlib import Path

VIDEO = Path(__file__).resolve().parent.parent
NARR = VIDEO / "NARRATION_SCRIPT.md"
OUT = VIDEO / "remotion" / "src" / "timeline.json"
FPS = 30
WPS = 2.35          # ~140 words per minute
LEAD, TAIL = 1.0, 2.0   # silence before / after the voice in each scene
# Visual minimums (seconds), e.g. the intro animation. Live scenes also get at least the edited
# length of their recording (from remotion/src/assets.json, written by prepare_assets.py).
MIN = {1: 16}
CLIP_OF = {7: "dashboard_tour", 8: "s1_logging", 9: "s1_clarify", 10: "fx_demo", 11: "s2_questions",
           12: "s2_report", 13: "s2_delete"}


def clip_minimums():
    p = VIDEO / "remotion" / "src" / "assets.json"
    if not p.exists():
        return {}
    clips = json.loads(p.read_text(encoding="utf-8")).get("clips", {})
    out = {}
    for scene, name in CLIP_OF.items():
        c = clips.get(name)
        if c:
            cut = sum(b - a for a, b in c.get("cuts", []))
            out[scene] = c["duration"] - cut + 0.8
    return out


def scenes():
    src = NARR.read_text(encoding="utf-8")
    for m in re.finditer(r"^### Scene (\d+): (.+?) · [\d:–-]+\n(.*?)(?=^### |\Z)", src, re.S | re.M):
        yield int(m.group(1)), m.group(2).strip(), m.group(3)


def audio_len(path: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(path)],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def main():
    audio_dir = Path(sys.argv[sys.argv.index("--audio") + 1]) if "--audio" in sys.argv else None
    rows, t = [], 0.0
    mins = {**MIN, **clip_minimums()}
    for n, title, body in scenes():
        if audio_dir:
            voice = audio_len(audio_dir / f"scene{n:02d}.wav")
        else:
            words = len(re.sub(r"\[(long )?pause\]", "", body).split())
            voice = words / WPS + body.count("[pause]") * 0.8 + body.count("[long pause]") * 1.5
        dur = max(voice + LEAD + TAIL, mins.get(n, 0))
        frames = round(dur * FPS)
        rows.append({"scene": n, "title": title, "start": round(t, 2), "seconds": round(frames / FPS, 2),
                     "frames": frames, "voice_seconds": round(voice, 2), "voice_offset": LEAD})
        t += frames / FPS
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({"fps": FPS, "total_seconds": round(t, 2), "scenes": rows}, indent=2), encoding="utf-8")

    def mmss(x):
        return f"{int(x // 60)}:{int(round(x % 60)) if round(x % 60) < 60 else 59:02d}"
    src = NARR.read_text(encoding="utf-8")
    for r in rows:
        src = re.sub(rf"^(### Scene {r['scene']}: .+? · )[\d:–-]+$",
                     lambda m: m.group(1) + f"{mmss(r['start'])}–{mmss(r['start'] + r['seconds'])}", src, flags=re.M)
    NARR.write_text(src, encoding="utf-8")
    print(f"{len(rows)} scenes, total {mmss(t)} ({t:.1f}s) -> {OUT.relative_to(VIDEO)}")
    for r in rows:
        print(f"  {r['scene']:2d} {mmss(r['start'])} {r['seconds']:5.1f}s  {r['title']}")


if __name__ == "__main__":
    main()
