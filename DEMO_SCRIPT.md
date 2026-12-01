# Demo script: presenting Mizan AI yourself

The full word-for-word narration with timestamps is in
[video/NARRATION_SCRIPT.md](video/NARRATION_SCRIPT.md). This page is the short version: **what
to say** in simple English, **what to show**, and **what to type**.

## Before you start (2 minutes)

1. `uv run python scripts/check_setup.py`: every line shows `[ OK ]`.
2. `uv run uvicorn mizan.server:app --port 8000` and open <http://localhost:8000>.
3. Close the `.env` file and anything else that shows your key.

## The talk

| Part | Say (simple version) | Show / type |
|---|---|---|
| Intro | "This is Mizan AI, a personal finance agent. Mizan means balance in Arabic." | Dashboard |
| Problem | "Tracking money is boring, questions need formulas, and people mix languages and currencies." | — |
| Platform | "It runs on Google Gemini because it supports function calling, understands Arabic, and needs only one free key." | Connections page |
| Architecture | "The web page talks to a Python server. The server sends my message, the rules and ten tools to Gemini. Gemini picks a tool; my code runs it." | `docs/architecture.svg` |
| Prompt + rules | "The prompt says: never invent numbers, ask if the amount is missing, never make up an exchange rate. The key rules are also checked in code." | `mizan/prompts.py`, `mizan/tools.py` |
| External API | "For the integration I use a free public exchange-rate API. No account, no key, just HTTPS and JSON." | Connections page → *Test exchange-rate API* |
| Sample data | "The earlier months are labelled sample data so the charts have history." | "Sample" badges |
| Record | type **I spent 150 SAR on groceries today.** | Receipt card |
| Arabic | type **صرفت 75 ريال على البنزين اليوم.** | Arabic reply, Fuel category |
| Missing info | type **I bought coffee today.** then **18** | Agent asks first, saves after |
| **External API** | type **How much is 250 USD in riyals?** | Live exchange-rate card (rate, update time, source) |
| Convert + record | type **I paid 120 USD for an online course today.** | Conversion card + receipt in SAR |
| Question | type **How much did I spend this month?** then **Show my expenses by category.** | Summary card; open "How Mizan handled this" |
| Unusual + report | type **I spent 900 SAR on groceries today.** then **Generate my monthly report.** | Warning on the receipt; report page |
| Delete | type **Delete the 900 SAR grocery transaction from today, it was a mistake.** → **Confirm** | Removed only after Confirm |
| Tests | "62 offline unit tests, plus real calls to the exchange-rate API." | TEST_RESULTS.md |
| Credit | "It's based on the MIT-licensed Smart Finance Tracker. I kept the idea and the transaction layout, and rebuilt the agent, the design and the features." | README comparison |

## If something goes wrong live

- **"Live exchange rate unavailable":** say "this is the honest error: nothing was converted",
  then check the internet connection.
- **"Couldn't reach the Gemini AI service (rate_limited)":** the free quota is per minute. Wait 30–60 s.
- **The agent asks a question you didn't expect:** answer it. That's the clarification feature.
