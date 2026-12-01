"""Check that Mizan AI is ready - without printing any secret.

    uv run python scripts/check_setup.py
"""

from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from mizan.config import load_settings  # noqa: E402
from mizan.fx import ExchangeRateClient, FxError  # noqa: E402
from mizan.storage import LocalJsonStore, StorageError  # noqa: E402

OK, BAD = "[ OK ]", "[FAIL]"


def main() -> int:
    s = load_settings()
    failures = 0
    print("Mizan AI - setup check (secret values are never printed)\n")

    if s.missing():
        print(f"{BAD} GEMINI_API_KEY is missing in .env (see SETUP.md)")
        failures += 1
    else:
        try:
            from google import genai

            client = genai.Client(api_key=s.gemini_api_key)
            names = sorted(m.name.removeprefix("models/") for m in client.models.list()
                           if "generateContent" in (m.supported_actions or []))
            flash = [n for n in names if "flash" in n and not any(x in n for x in ("image", "tts", "live", "audio"))]
            print(f"{OK} Gemini API key accepted. Flash models: {', '.join(flash[:6])}")
            if s.gemini_model not in names:
                print(f"{BAD} GEMINI_MODEL={s.gemini_model} is not available to this key - pick one listed above")
                failures += 1
            else:
                resp = client.models.generate_content(model=s.gemini_model, contents="Reply with the single word: ready")
                print(f"{OK} {s.gemini_model} answered: {resp.text.strip()[:30]!r}")
        except Exception as e:
            print(f"{BAD} Gemini check failed: {type(e).__name__}: {str(e)[:160]}")
            failures += 1

    try:
        conv = ExchangeRateClient(s.fx_base_url).convert(100, "USD", "SAR")
        print(f"{OK} Exchange-rate API: 100 USD = {conv.converted:,.2f} SAR (rates updated {conv.rates_updated})")
    except FxError as e:
        print(f"{BAD} Exchange-rate API: [{e.kind}] {e.message}")
        failures += 1

    try:
        info = LocalJsonStore(s.data_path()).ensure_schema()
        print(f"{OK} Local ledger {info['title']}: {info['transactions']} transactions")
    except StorageError as e:
        print(f"{BAD} Local ledger: {e.message}")
        failures += 1

    print("\nReady - start the app with: uv run uvicorn mizan.server:app --port 8000"
          if not failures else f"\n{failures} problem(s) found. See SETUP.md.")
    return 1 if failures else 0


if __name__ == "__main__":
    raise SystemExit(main())
