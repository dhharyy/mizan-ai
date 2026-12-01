"""Generate SUBTITLES.srt from NARRATION_SCRIPT.md + the scene timeline.

Run after `timeline.py --audio remotion/public/audio` so each scene's timing is the real audio length.
Inside a scene, each caption's time is proportional to its length (pauses count as extra time),
and silence at the start/end of each WAV is detected with ffmpeg so captions start with the voice.

    python video/tools/make_srt.py
"""
import json
import re
import subprocess
from pathlib import Path

VIDEO = Path(__file__).resolve().parent.parent
AUDIO = VIDEO / "remotion" / "public" / "audio"
timeline = json.loads((VIDEO / "remotion" / "src" / "timeline.json").read_text(encoding="utf-8"))
src = (VIDEO / "NARRATION_SCRIPT.md").read_text(encoding="utf-8")
bodies = {int(m.group(1)): m.group(2) for m in
          re.finditer(r"^### Scene (\d+): .+? · [\d:–-]+\n(.*?)(?=^### |\Z)", src, re.S | re.M)}


def speech_bounds(wav: Path, total: float) -> tuple[float, float]:
    """(first, last) second with voice, via ffmpeg silencedetect."""
    if not wav.exists():
        return 0.0, total
    log = subprocess.run(["ffmpeg", "-hide_banner", "-i", str(wav), "-af", "silencedetect=n=-38dB:d=0.35", "-f", "null", "-"],
                         capture_output=True, text=True).stderr
    starts = [float(x) for x in re.findall(r"silence_start: ([\d.]+)", log)]
    ends = [float(x) for x in re.findall(r"silence_end: ([\d.]+)", log)]
    first = ends[0] if starts and starts[0] < 0.05 and ends else 0.0
    last = starts[-1] if starts and (len(ends) < len(starts)) else total
    return first, max(first + 0.5, last)


def chunks(body: str):
    """Split into caption units (sentences, long ones halved); each carries its pause weight."""
    text = re.sub(r"\*\*?(.+?)\*\*?", r"\1", body).replace("`", "")
    parts = re.split(r"(\[long pause\]|\[pause\])", text)
    out = []
    for i in range(0, len(parts), 2):
        seg = " ".join(parts[i].split())
        pause = parts[i + 1] if i + 1 < len(parts) else ""
        w_pause = 1.5 if pause == "[long pause]" else 0.8 if pause == "[pause]" else 0
        for sent in [s for s in re.split(r"(?<=[.?!:])\s+", seg) if s]:
            words = sent.split()
            pieces = [sent] if len(words) <= 16 else [" ".join(words[: len(words) // 2]), " ".join(words[len(words) // 2:])]
            for p in pieces:
                out.append([p, 0.0])
        if out:
            out[-1][1] += w_pause
    return out


def ts(x: float) -> str:
    ms = int(round(x * 1000))
    return f"{ms // 3600000:02d}:{ms // 60000 % 60:02d}:{ms // 1000 % 60:02d},{ms % 1000:03d}"


lines, n = [], 0
for sc in timeline["scenes"]:
    body = bodies[sc["scene"]]
    wav = AUDIO / f"scene{sc['scene']:02d}.wav"
    first, last = speech_bounds(wav, sc["voice_seconds"])
    t0 = sc["start"] + sc["voice_offset"] + first
    span = last - first
    units = chunks(body)
    weights = [len(u[0]) / 14.0 + u[1] for u in units]  # ~14 chars/sec
    scale = span / sum(weights)
    t = t0
    for (text, pause), w in zip(units, weights):
        dur = w * scale
        speak = dur - pause * scale
        n += 1
        lines.append(f"{n}\n{ts(t)} --> {ts(t + max(0.8, speak))}\n{text}\n")
        t += dur
(VIDEO / "SUBTITLES.srt").write_text("\n".join(lines), encoding="utf-8")
print(f"SUBTITLES.srt: {n} captions over {timeline['total_seconds']:.0f}s")
