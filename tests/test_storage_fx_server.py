"""Local ledger, exchange-rate client (HTTP mocked) and the HTTP API."""

import io
import json
import urllib.error

import pytest
from fastapi.testclient import TestClient

from mizan.fx import ExchangeRateClient, FxError
from mizan.sample_data import build_sample_history
from mizan.server import AppState, create_app
from mizan.storage import SAMPLE_TAG, InMemoryStore, LocalJsonStore, StorageError
from tests.conftest import TODAY, FakeFx, FakeLLM, settings, tx


# ---- local ledger -----------------------------------------------------------------------------
def test_ledger_roundtrip_update_delete(tmp_path):
    store = LocalJsonStore(tmp_path / "ledger.json")
    t = tx("2026-12-01", 150, desc="Groceries")
    assert store.append_transaction(t) == "ledger.json #1"
    again = LocalJsonStore(tmp_path / "ledger.json").list_transactions()  # persisted on disk
    assert (again[0].id, again[0].amount) == (t.id, 150)
    store.update_transaction(t.id, {"amount": 160})
    assert store.list_transactions()[0].amount == 160
    store.delete_transactions([t.id])
    assert store.list_transactions() == []
    with pytest.raises(KeyError):
        store.delete_transactions(["MZ-NOPE00"])


def test_corrupt_ledger_is_an_error_not_silent_data_loss(tmp_path):
    p = tmp_path / "ledger.json"
    p.write_text("{not json", encoding="utf-8")
    with pytest.raises(StorageError) as e:
        LocalJsonStore(p).list_transactions()
    assert e.value.kind == "corrupt"


def test_sample_history_is_labelled_and_never_this_month():
    rows = build_sample_history(TODAY, months=3)
    assert rows and all(r.source_text == SAMPLE_TAG for r in rows)
    assert all(r.date < "2026-12-01" for r in rows)
    assert all(r.public()["is_sample"] for r in rows)


# ---- exchange-rate client (urllib mocked; scripts/check_setup.py calls the real API) ----------
OK_BODY = {"result": "success", "base_code": "USD", "time_last_update_utc": "Tue, 01 Dec 2026 00:02:31 +0000",
           "rates": {"USD": 1, "SAR": 3.75, "EUR": 0.918265}}


def fake_urlopen(mode, calls):
    def _open(req, timeout=None):
        calls.append(req.full_url)
        if mode == "down":
            raise urllib.error.URLError("getaddrinfo failed")
        if mode == "500":
            raise urllib.error.HTTPError(req.full_url, 500, "err", {}, None)
        if mode == "bad_code":
            return io.BytesIO(json.dumps({"result": "error", "error-type": "unsupported-code"}).encode())
        return io.BytesIO(json.dumps(OK_BODY).encode())
    return _open


def test_fx_convert_and_cache(monkeypatch):
    calls: list[str] = []
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen("ok", calls))
    fx = ExchangeRateClient("https://open.er-api.com/v6/latest")
    c = fx.convert(120, "usd", "sar")
    assert (c.rate, c.converted, c.fetched_live) == (3.75, 450.0, True)
    assert calls == ["https://open.er-api.com/v6/latest/USD"]
    assert fx.convert(10, "USD", "EUR").fetched_live is False  # served from the 1-hour cache
    assert len(calls) == 1
    with pytest.raises(FxError) as e:
        fx.convert(1, "USD", "XYZ")
    assert e.value.kind == "unsupported_currency"


@pytest.mark.parametrize("mode,kind", [("down", "network"), ("500", "api"), ("bad_code", "unsupported_currency")])
def test_fx_errors(monkeypatch, mode, kind):
    monkeypatch.setattr("urllib.request.urlopen", fake_urlopen(mode, []))
    with pytest.raises(FxError) as e:
        ExchangeRateClient().convert(1, "USD", "SAR")
    assert e.value.kind == kind


# ---- HTTP API ---------------------------------------------------------------------------------
def client(store=None, llm=None, fx=None) -> TestClient:
    return TestClient(create_app(AppState(settings(), store=store or InMemoryStore(), llm=llm or FakeLLM(), fx=fx or FakeFx())))


def test_api_health_chat_dashboard():
    store = InMemoryStore()
    llm = FakeLLM([[("record_transaction", {"type": "expense", "amount": 150, "description": "Groceries"})], "Saved."])
    with client(store, llm) as c:
        h = c.get("/api/health").json()
        assert h["storage"]["ok"] is True and h["fx"]["attribution"]["text"] == "Rates By Exchange Rate API"
        r = c.post("/api/chat", json={"message": "I spent 150 SAR on groceries today."}).json()
        assert r["reply"] == "Saved." and r["session_id"]
        assert c.get("/api/dashboard").json()["report"]["total_expenses"] == 150
        assert c.get("/api/fx/check").json()["converted"] == 3.75
        assert "Mizan" in c.get("/").text


def test_api_reports_storage_outage():
    with client(InMemoryStore(fail_with=StorageError("io", "disk full"))) as c:
        r = c.get("/api/dashboard")
        assert r.status_code == 503 and r.json()["error"] == "storage_unavailable"
        assert c.get("/api/health").json()["storage"]["ok"] is False


def test_api_fx_check_failure():
    with client(fx=FakeFx(fail=FxError("network", "offline"))) as c:
        assert c.get("/api/fx/check").json() == {"ok": False, "error": "exchange_rates_unavailable", "kind": "network", "message": "offline"}
