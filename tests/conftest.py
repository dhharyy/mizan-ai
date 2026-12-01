"""Shared fixtures for the OFFLINE unit tests.

These tests replace Gemini with a scripted FakeLLM, storage with InMemoryStore and the exchange-rate
API with FakeFx, so the
agent's deterministic logic (validation, categorisation, confirmation, error handling) can be
checked quickly and repeatably. The real exchange-rate API is exercised by scripts/check_setup.py
and shown in the demo video.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from typing import Any

import pytest

from mizan.agent import LLMError, LLMReply, MizanAgent, ToolCall
from mizan.config import Settings
from mizan.fx import Conversion, FxError
from mizan.storage import InMemoryStore, Transaction, new_id

TODAY = date(2026, 12, 1)


@dataclass(frozen=True)
class FixedSettings(Settings):
    def today(self) -> date:  # type: ignore[override]
        return TODAY

    def now(self) -> datetime:  # type: ignore[override]
        return datetime(2026, 12, 1, 10, 30, tzinfo=self.tz)


def settings() -> FixedSettings:
    return FixedSettings(gemini_api_key="test", gemini_model="fake-model", data_file="unused.json",
                         fx_base_url="https://example.invalid", currency="SAR", timezone="Asia/Riyadh")


class FakeFx:
    """Stands in for ExchangeRateClient in offline tests (fixed rates, or a failure)."""

    RATES = {("USD", "SAR"): 3.75, ("EUR", "SAR"): 4.0838, ("SAR", "EUR"): 0.2449}
    base_url = "https://example.invalid"

    def __init__(self, fail: FxError | None = None):
        self.fail = fail
        self.calls = 0

    def convert(self, amount, src, dst):
        self.calls += 1
        if self.fail:
            raise self.fail
        rate = self.RATES[(src, dst)]
        return Conversion(amount, src, dst, rate, round(amount * rate, 2), "Tue, 01 Dec 2026 00:02:31 +0000",
                          "https://example.invalid", True)


class FakeLLM:
    """Replays a script. Each step: list of (tool_name, args) to call, a str reply, or an LLMError."""

    model = "fake-model"

    def __init__(self, script: list[Any] | None = None):
        self.script = list(script or [])
        self.tool_results: list[tuple[str, dict[str, Any]]] = []
        self.user_messages: list[str] = []
        self.calls = 0

    def push(self, *steps: Any) -> None:
        self.script.extend(steps)

    def new_history(self) -> list[Any]:
        return []

    def add_user(self, history: list[Any], text: str) -> None:
        self.user_messages.append(text)
        history.append({"role": "user", "text": text})

    def generate(self, history: list[Any], system: str) -> LLMReply:
        self.calls += 1
        assert "Mizan AI" in system
        step = self.script.pop(0) if self.script else "OK."
        if isinstance(step, LLMError):
            raise step
        history.append({"role": "model", "step": step})
        if isinstance(step, str):
            return LLMReply(text=step, calls=[])
        return LLMReply(text="", calls=[ToolCall(n, a) for n, a in step])

    def add_tool_results(self, history: list[Any], results: list[tuple[ToolCall, dict[str, Any]]]) -> None:
        for call, res in results:
            self.tool_results.append((call.name, res))
        history.append({"role": "tool", "results": [r for _, r in results]})


def tx(d: str, amount: float, type_: str = "Expense", category: str = "Food", sub: str = "Groceries",
       desc: str = "test") -> Transaction:
    return Transaction(id=new_id(), date=d, amount=amount, type=type_, category=category, subcategory=sub,
                       description=desc, created_at=f"{d}T09:00:00")


@pytest.fixture
def store() -> InMemoryStore:
    return InMemoryStore()


@pytest.fixture
def llm() -> FakeLLM:
    return FakeLLM()


@pytest.fixture
def agent(store: InMemoryStore, llm: FakeLLM) -> MizanAgent:
    return MizanAgent(store, llm, settings(), FakeFx())


def history_store() -> InMemoryStore:
    """Three months of realistic history for anomaly tests."""
    s = InMemoryStore()
    start = TODAY - timedelta(days=90)
    for i in range(0, 90, 7):
        d = (start + timedelta(days=i)).isoformat()
        s.transactions.append(tx(d, 150 + (i % 3) * 10, desc="Weekly groceries"))
        s.transactions.append(tx(d, 60, category="Transportation", sub="Fuel", desc="Fuel"))
    return s
