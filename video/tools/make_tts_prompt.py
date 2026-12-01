"""Build GEMINI_TTS_PROMPT.txt from NARRATION_SCRIPT.md so the two never drift apart.

    python video/tools/make_tts_prompt.py
"""
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
src = (HERE / "NARRATION_SCRIPT.md").read_text(encoding="utf-8")

STYLE = """\
GEMINI TEXT-TO-SPEECH PROMPT - Mizan AI demo narration
=======================================================

HOW TO USE
- Google AI Studio -> "Generate speech" (model: a Gemini TTS model, e.g. gemini-2.5-pro-preview-tts
  or gemini-2.5-flash-preview-tts - use whichever TTS model your account lists).
- Mode: Single-speaker. Suggested voice: "Iapetus" (clear) - alternatives: "Charon" (informative),
  "Achird" (friendly). Pick one and use the SAME voice for every scene.
- Generate ONE AUDIO FILE PER SCENE (paste the style block + one scene's text each time).
  Save them as scene01.wav ... scene16.wav. Per-scene files make it easy to sync each scene exactly.
- Do not change the wording; the subtitles are generated from this text.

STYLE INSTRUCTIONS (paste this above each scene's text)
-------------------------------------------------------
Read the following as a university student presenting his own project to classmates and a
professor. Voice: natural young adult male, clear standard English pronunciation, calm and
confident. Speaking speed: moderate, a little slower than normal conversation. Tone: friendly,
genuine and conversational - like explaining something you built and are proud of, NOT an
advertisement, no hype, no exaggerated excitement, no radio-announcer voice.
Pause naturally at full stops. Where you see "...", pause briefly (about one second).
Where a new paragraph starts, pause a little longer. A word between *asterisks* gets light,
natural stress (never read the asterisks aloud).
Pronounce: "Mizan" as MEE-zahn; "Gemini" as JEM-in-eye; "SAR" as "S-A-R" or "riyals" as written;
"FastAPI" as "fast A-P-I"; ".env" as "dot env". Read the Arabic sentence in Scene 8 in natural
Modern Standard Arabic, then continue in English.
"""


def clean(text: str) -> str:
    text = re.sub(r"\*\*(.+?)\*\*", r"\1", text)        # bold -> plain
    text = re.sub(r"`([^`]+)`", r"\1", text)              # code -> plain
    text = text.replace("[long pause]", "\n").replace("[pause]", "...")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\.\.\.\s*\n", "\n", text)
    return "\n".join(line.strip() for line in text.splitlines() if line.strip())


out = [STYLE, ""]
for m in re.finditer(r"^### (Scene \d+): (.+?) · ([\d:–-]+)\n(.*?)(?=^### |^---|\Z)", src, re.S | re.M):
    scene, title, _times, body = m.groups()
    out.append(f"===== {scene.upper()} - {title} =====\n{clean(body)}\n")
(HERE / "GEMINI_TTS_PROMPT.txt").write_text("\n".join(out), encoding="utf-8")
print(f"Wrote GEMINI_TTS_PROMPT.txt with {len(out) - 2} scenes")
