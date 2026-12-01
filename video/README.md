# Mizan AI demo video: how it's produced

| File | What |
|---|---|
| `STORYBOARD.md` | Scene-by-scene plan |
| `NARRATION_SCRIPT.md` | Timestamped narration (timestamps are written by `tools/timeline.py`) |
| `GEMINI_TTS_PROMPT.txt` | Ready-to-paste Gemini text-to-speech prompt (generated from the narration) |
| `record/record.mjs` | Playwright recorder: real interactions with the running app |
| `remotion/src/` | Editable Remotion source (scenes, theme, live-clip player) |
| `remotion/public/recordings/` | Original screen recordings (`.webm`) + converted `.mp4` + `manifest.json` |
| `out/` | Rendered videos |

## 1. Silent video

Start the app from the project root (`mizan-ai/`). It needs `GEMINI_API_KEY` in `.env`:

```powershell
uv run uvicorn mizan.server:app --port 8000
```

Then, in `video/`:

```powershell
npm install
npx playwright install chromium
node record/record.mjs
python tools/prepare_assets.py
python tools/timeline.py
npx remotion render remotion/src/index.ts MizanDemo out/DEMO_VIDEO_SILENT.mp4 --codec=h264 --crf=18
```

`npx remotion studio remotion/src/index.ts` opens an editor preview of every scene.

## 2. Adding the Gemini voiceover

1. Generate one WAV per scene with `GEMINI_TTS_PROMPT.txt` and save them as
   `remotion/public/audio/scene01.wav` … `scene16.wav`.
2. Re-time every scene to its audio, then render the final video and subtitles:

```powershell
python tools/timeline.py --audio remotion/public/audio
python tools/make_srt.py
npx remotion render remotion/src/index.ts MizanDemo out/DEMO_VIDEO_FINAL.mp4 --codec=h264 --crf=18 --props='{\"withAudio\":true}'
```

Each scene becomes at least as long as its narration (plus 1 s lead-in and 2 s tail). Live clips are
never cut short, and if a scene is longer than its recording, the last frame is held.
