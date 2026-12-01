# Mizan AI demo video: storyboard

**Format:** 1920×1080 · 30 fps · H.264 MP4 · **length 8:30** (timestamps come from
`tools/timeline.py`; the voiced version is re-timed to the Gemini audio)
**Pipeline:** Playwright records real interactions (`record/record.mjs`). Remotion composes
titles, diagram, code, zooms and captions (`remotion/src`). FFmpeg encodes.
**Silent version:** `DEMO_VIDEO_SILENT.mp4` has section titles and captions, no voice.

## Honesty rules

- **Recorded in Demo Mode** (no API key): the AI's decisions and wording are scripted and labelled
  "Demo Mode" on screen and in every caption. Tool calls, saved data, totals and exchange rates are real.
- Earlier months on the dashboard are **labelled sample data** ("Includes labelled sample data"
  pill, "Sample" badge on each row). The narration says so.
- The API response shown in scene 6 is a real recording of `open.er-api.com`. Only the rates
  list is trimmed to 8 currencies for readability, and the clip says so on screen.
- No secrets on screen: Playwright records the page only (no address bar), and `.env` is never shown.

## Visual language

Forest `#0F3226`, paper `#F5F3EE`, brass `#A88142`. Readex Pro headings, IBM Plex body/mono.
Section title: small brass beam glyph + name. 10-frame fades. Recorded cursor: brass ring with a
click pulse. Focus zoom on the chat panel (1.42×) after each message. Caption bar states what's
happening; agent clips carry an amber "DEMO MODE" badge. The camera zooms onto each reply.

## Scenes

| # | Time | Scene | Visual | Source |
|---|---|---|---|---|
| 1 | 0:00–0:16 | **Intro** | Beam logo draws and settles; title + tagline | Remotion |
| 2 | 0:16–0:52 | **The problem** | Three statements + example chat bubbles (EN, AR, USD) | Remotion |
| 3 | 0:52–1:39 | **AI platform and Demo Mode** | Gemini card + four reasons; original project used the retired model | Remotion |
| 4 | 1:39–2:22 | **Architecture and configuration** | `architecture.svg` with guided zooms, then `.env.example` | Remotion |
| 5 | 2:22–3:08 | **System prompt and agent logic** | Real code: prompt rules, amount/conversion guard, agent loop, delete request | Remotion (code from repo) |
| 6 | 3:08–3:44 | **External integration** | `fx.py` client code + real recorded API response | Remotion + Playwright `api_raw` |
| 7 | 3:44–4:12 | **Dashboard with labelled sample data** | Overview, sample pill, trend, Transactions | Playwright `dashboard_tour` |
| 8 | 4:12–4:46 | **Scenario 1: logging the day** | Grocery 150 SAR → receipt; Arabic fuel 75 → Arabic reply | Playwright `s1_logging` |
| 9 | 4:46–5:05 | **Clarification** | "I bought coffee today." → asks → "18" → saved | Playwright `s1_clarify` |
| 10 | 5:05–5:47 | **Live currency conversion (external API)** | "How much is 250 USD in riyals?" → live-rate card; "I paid 120 USD for an online course today." → convert + record in SAR | Playwright `fx_demo` |
| 11 | 5:47–6:17 | **Scenario 2: understanding the month** | Monthly total → category bars → open the tool trace | Playwright `s2_questions` |
| 12 | 6:17–6:45 | **Unusual spending + monthly report** | 900 SAR groceries → warning; report page | Playwright `s2_report` |
| 13 | 6:45–7:08 | **Delete with confirmation** | Confirm card → Confirm → removed | Playwright `s2_delete` |
| 14 | 7:08–7:35 | **Testing** | Verified (67/67 tests) · verified live (API calls) · demonstrated (Demo Mode AI) | Remotion (from TEST_RESULTS.md) |
| 15 | 7:35–8:04 | **Challenges and solutions** | Four real challenges with fixes | Remotion |
| 16 | 8:04–8:30 | **Original vs Mizan + close** | Kept / added columns, MIT credit, logo outro | Remotion |

Live-scene lengths are adjusted automatically to the real recordings (`tools/timeline.py`).
