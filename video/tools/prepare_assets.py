"""Collect everything the Remotion composition needs - all from the real project:

* code snippets read from the actual source files (so the video shows real code)
* test numbers from TEST_RESULTS.md / test_results/live_*.json
* the architecture diagram
* recordings: webm -> 30 fps H.264 mp4, durations, wait-cuts, marks (from record/manifest.json)

    python video/tools/prepare_assets.py
"""
import json
import re
import shutil
import subprocess
from pathlib import Path

VIDEO = Path(__file__).resolve().parent.parent
ROOT = VIDEO.parent
SRC = VIDEO / "remotion" / "src"
PUB = VIDEO / "remotion" / "public"
REC = PUB / "recordings"


def snippet(rel: str, start: str, lines: int, title: str, note: str, highlight: list[str] = (), skip=None):
    """skip=(from_substring, to_substring, comment): replace that stretch with one '...' comment line."""
    text = (ROOT / rel).read_text(encoding="utf-8").splitlines()
    i = next(k for k, l in enumerate(text) if start in l)
    nums = list(range(i + 1, i + 1 + lines))
    body = text[i:i + lines]
    if skip:
        a = next(k for k, l in enumerate(body) if skip[0] in l)
        b = next(k for k, l in enumerate(body) if skip[1] in l and k > a)
        indent = body[a][: len(body[a]) - len(body[a].lstrip())]
        body = body[:a] + [f"{indent}# ... {skip[2]} (lines {nums[a]}-{nums[b - 1]})"] + body[b:]
        nums = nums[:a] + [None] + nums[b:]
    hl = [k for k, l in enumerate(body) if any(h in l for h in highlight)]
    return {"file": rel, "first_line": i + 1, "title": title, "note": note, "lines": body, "nums": nums, "highlight": hl}


def snippets():
    return [
        snippet("mizan/prompts.py", "## Rules", 23, "System instructions · rules", "Sent to Gemini with every message",
                ["Never invent numbers", "ask for it", "convert_currency (to SAR) first", "Never invent or estimate"]),
        snippet("mizan/tools.py", "    amount = _num(args.get(\"amount\"))", 16, "Guardrail · the amount must come from the user or a live conversion",
                "tools.py · record_transaction", ["converted = next", "amount_mentioned", "amount_not_stated", "needs_conversion"]),
        snippet("mizan/agent.py", "        for _step in range(MAX_STEPS):", 34, "Agent loop · AI engine ↔ tools",
                "agent.py · MizanAgent.chat", ["self.llm.generate", "run_tool", "add_tool_results", "if not reply.calls"],
                skip=("except LLMError", '"engine", "gemini"), "ok": True', "on an AI error: undo this turn and tell the user")),
        snippet("mizan/tools.py", "    token = secrets.token_urlsafe(8)", 8, "Delete only asks · code deletes after Confirm",
                "tools.py · request_delete_transactions", ["awaiting_user_confirmation", "Nothing has been deleted"]),
        snippet("mizan/fx.py", "        url = f\"{self.base_url}/{base}\"", 22, "External API client · live exchange rates",
                "fx.py · ExchangeRateClient.latest", ["urlopen", "FxError(\"network\"", "result\") != \"success\"", "self._cache[base]"]),
    ]


def env_example():
    return [l for l in (ROOT / ".env.example").read_text(encoding="utf-8").splitlines()]


def results():
    md = (ROOT / "TEST_RESULTS.md").read_text(encoding="utf-8")
    m = re.search(r"\*\*(\d+) passed, (\d+) failed\*\*", md)
    offline = {"passed": int(m.group(1)), "failed": int(m.group(2))} if m else None
    fx = re.findall(r"^\| ([\d,]+ [A-Z]{3}) → ([A-Z]{3}) \| ([\d.]+) \| \*\*([\d,.]+ [A-Z]{3})\*\* \| ([^|]+) \|", md, re.M)
    return {"offline": offline, "fx": [{"request": f"{a} → {b}", "rate": r, "result": res, "updated": u.strip()} for a, b, r, res, u in fx]}


def probe(p: Path) -> float:
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", str(p)],
                         capture_output=True, text=True).stdout.strip()
    return float(out) if out and out != "N/A" else 0.0


def recordings():
    man_path = REC / "manifest.json"
    if not man_path.exists():
        return {}
    man = json.loads(man_path.read_text(encoding="utf-8"))
    clips = {}
    for name, c in man["clips"].items():
        src = REC / c["file"]
        if not src.exists():
            continue
        mp4 = src.with_suffix(".mp4")
        if not mp4.exists() or mp4.stat().st_mtime < src.stat().st_mtime:
            subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", str(src), "-r", "30", "-c:v", "libx264",
                            "-preset", "medium", "-crf", "16", "-pix_fmt", "yuv420p", "-an", str(mp4)], check=True)
        clips[name] = {**c, "src": f"recordings/{mp4.name}", "duration": probe(mp4)}
    for name, c in clips.items():
        if c.get("sheet") and f"{name}__sheet" in clips:
            c["sheet"]["src"] = clips[f"{name}__sheet"]["src"]
            c["sheet"]["duration"] = clips[f"{name}__sheet"]["duration"]
    return clips


def main():
    SRC.mkdir(parents=True, exist_ok=True)
    PUB.mkdir(parents=True, exist_ok=True)
    shutil.copy(ROOT / "docs" / "architecture.svg", PUB / "architecture.svg")
    assets = {"snippets": snippets(), "env": env_example(), "results": results(), "clips": recordings()}
    (SRC / "assets.json").write_text(json.dumps(assets, ensure_ascii=False, indent=1), encoding="utf-8")
    print(f"snippets={len(assets['snippets'])} clips={list(assets['clips'])} results={assets['results']['offline']}")


if __name__ == "__main__":
    main()
