"""Agent loop + tool guardrails, with Gemini replaced by a scripted FakeLLM."""

from mizan.agent import LLMError, MizanAgent
from mizan.fx import FxError
from mizan.storage import InMemoryStore, StorageError
from tests.conftest import FakeFx, FakeLLM, history_store, settings, tx

REC = "record_transaction"


def last_result(llm: FakeLLM, name: str):
    return [r for n, r in llm.tool_results if n == name][-1]


def test_records_expense_with_category(agent, store, llm):
    llm.push([(REC, {"type": "expense", "amount": 150, "description": "Groceries", "category": "Food"})],
             "Saved 150 SAR for groceries.")
    s = agent.new_session()
    res = agent.chat(s, "I spent 150 SAR on groceries today.")
    assert len(store.transactions) == 1
    t = store.transactions[0]
    assert (t.amount, t.type, t.category, t.subcategory, t.date) == (150, "Expense", "Food", "Groceries", "2026-12-01")
    ev = [e for e in res.events if e["type"] == "transaction_saved"][0]
    assert ev["saved_to"].startswith("memory #")
    assert res.reply == "Saved 150 SAR for groceries."
    assert [t["tool"] for t in res.trace] == ["llm", REC, "llm"]


def test_records_income_salary(agent, store, llm):
    llm.push([(REC, {"type": "income", "amount": 8500, "description": "Monthly salary"})], "Salary recorded.")
    agent.chat(agent.new_session(), "I received my salary of 8,500 SAR.")
    t = store.transactions[0]
    assert (t.type, t.amount, t.category, t.subcategory) == ("Income", 8500, "Salary", "Regular")


def test_arabic_input_auto_categorised_by_keywords(agent, store, llm):
    llm.push([(REC, {"type": "expense", "amount": 75, "description": "بنزين", "currency": "ريال"})], "تم تسجيل 75 ريال.")
    agent.chat(agent.new_session(), "صرفت 75 ريال على البنزين اليوم.")
    t = store.transactions[0]
    assert (t.category, t.subcategory, t.category_source, t.date) == ("Transportation", "Fuel", "keywords", "2026-12-01")


def test_summary_numbers_come_from_the_ledger(agent, store, llm):
    store.transactions += [tx("2026-12-01", 150), tx("2026-12-01", 75, category="Transportation", sub="Fuel"),
                           tx("2026-11-15", 999), tx("2026-12-01", 8500, "Income", "Salary", "Regular")]
    llm.push([("get_spending_summary", {"period": "this_month"})], "You spent 225 SAR.")
    res = agent.chat(agent.new_session(), "How much did I spend this month?")
    r = last_result(llm, "get_spending_summary")
    assert r["ok"] and r["total_expenses"] == 225 and r["total_income"] == 8500
    assert [c["category"] for c in r["expenses_by_category"]] == ["Food", "Transportation"]
    assert any(e["type"] == "summary" for e in res.events)


def test_missing_amount_is_never_guessed(agent, store, llm):
    # Gemini (wrongly) invents an amount; the guardrail rejects it and nothing is written.
    llm.push([(REC, {"type": "expense", "amount": 50, "description": "Groceries"})], "How much did you spend?")
    res = agent.chat(agent.new_session(), "I bought groceries today")
    assert store.transactions == []
    assert last_result(llm, REC)["error"] == "amount_not_stated"
    assert res.reply == "How much did you spend?"


def test_clarification_follow_up_uses_the_answer(agent, store, llm):
    s = agent.new_session()
    llm.push("How much did you spend on groceries?")
    agent.chat(s, "I bought groceries")
    llm.push([(REC, {"type": "expense", "amount": 95, "description": "Groceries"})], "Saved.")
    agent.chat(s, "95")
    assert store.transactions[0].amount == 95


def test_invalid_amounts_rejected(agent, store, llm):
    for amount in (-20, 0, "abc", 5_000_000):
        llm.push([(REC, {"type": "expense", "amount": amount, "description": "x"})], "Please check the amount.")
        agent.chat(agent.new_session(), f"I spent {amount} on x")
        assert last_result(llm, REC)["ok"] is False
    assert store.transactions == []


def test_foreign_currency_must_be_converted_first(agent, store, llm):
    llm.push([(REC, {"type": "expense", "amount": 20, "description": "Lunch"})], "Let me convert that first.")
    agent.chat(agent.new_session(), "I spent 20 dollars on lunch")
    assert last_result(llm, REC)["error"] == "needs_conversion" and store.transactions == []


def test_convert_then_record_in_sar(agent, store, llm):
    llm.push([("convert_currency", {"amount": 120, "from_currency": "USD"})],
             [(REC, {"type": "expense", "amount": 450, "description": "Online course", "category": "Education"})],
             "Recorded 450.00 SAR (120 USD at 3.75).")
    res = agent.chat(agent.new_session(), "I paid 120 USD for an online course today, record it in riyals")
    conv = last_result(llm, "convert_currency")
    assert conv["ok"] and conv["converted"] == 450 and conv["rate"] == 3.75
    t = store.transactions[0]
    assert (t.amount, t.currency, t.category) == (450, "SAR", "Education")
    assert "120.00 USD @ 3.7500" in t.description
    assert [e["type"] for e in res.events] == ["fx_conversion", "transaction_saved"]


def test_converted_amount_must_match_the_live_rate(agent, store, llm):
    # Gemini converts, then tries to record a different (made-up) SAR amount -> rejected.
    llm.push([("convert_currency", {"amount": 120, "from_currency": "USD"})],
             [(REC, {"type": "expense", "amount": 460, "description": "Course"})], "Sorry.")
    agent.chat(agent.new_session(), "I paid 120 USD for a course")
    assert last_result(llm, REC)["ok"] is False and store.transactions == []


def test_conversion_question_only(agent, store, llm):
    llm.push([("convert_currency", {"amount": 1000, "from_currency": "SAR", "to_currency": "EUR"})], "About 244.90 EUR.")
    res = agent.chat(agent.new_session(), "How much is 1,000 SAR in euros?")
    assert last_result(llm, "convert_currency")["converted"] == 244.9 and store.transactions == []
    assert res.events[0]["data"]["attribution"]["text"] == "Rates By Exchange Rate API"


def test_exchange_api_failure_is_reported():
    llm = FakeLLM([[("convert_currency", {"amount": 50, "from_currency": "USD"})], "The live rate is unavailable."])
    agent = MizanAgent(InMemoryStore(), llm, settings(), FakeFx(fail=FxError("network", "Could not reach the exchange-rate service.")))
    res = agent.chat(agent.new_session(), "How much is 50 USD in SAR?")
    r = last_result(llm, "convert_currency")
    assert r["ok"] is False and r["error"] == "exchange_rates_unavailable"
    assert any(e["type"] == "error" for e in res.events)


def test_bad_currency_codes(agent, llm):
    llm.push([("convert_currency", {"amount": 5, "from_currency": "dollars"})], "Which currency?")
    agent.chat(agent.new_session(), "convert 5 dollars")
    assert last_result(llm, "convert_currency")["error"] == "invalid_currency"


def test_future_dated_expense_rejected(agent, store, llm):
    llm.push([(REC, {"type": "expense", "amount": 40, "description": "Dinner", "date": "2026-12-05"})], "That date is in the future.")
    agent.chat(agent.new_session(), "I spent 40 on dinner")
    assert last_result(llm, REC)["error"] == "future_date"


def test_same_call_twice_in_one_turn_writes_once(agent, store, llm):
    call = (REC, {"type": "expense", "amount": 30, "description": "Coffee"})
    llm.push([call, call], "Saved.")
    agent.chat(agent.new_session(), "coffee 30 SAR")
    assert len(store.transactions) == 1


def test_unusual_spending_reported_on_record():
    store = history_store()
    llm = FakeLLM([[(REC, {"type": "expense", "amount": 600, "description": "Groceries", "category": "Food"})], "Saved."])
    a = MizanAgent(store, llm, settings(), FakeFx())
    res = a.chat(a.new_session(), "spent 600 on groceries")
    ev = [e for e in res.events if e["type"] == "transaction_saved"][0]
    assert ev["anomaly"]["category"] == "Food"


def test_storage_failure_is_reported_not_hidden():
    store = InMemoryStore(fail_with=StorageError("io", "Could not write ledger.json (PermissionError)."))
    llm = FakeLLM([[(REC, {"type": "expense", "amount": 150, "description": "Groceries"})], "Nothing was saved."])
    agent = MizanAgent(store, llm, settings())
    res = agent.chat(agent.new_session(), "I spent 150 SAR on groceries today.")
    r = last_result(llm, REC)
    assert r["ok"] is False and r["error"] == "storage_unavailable" and r["saved"] is False
    assert any(e["type"] == "error" and e["error"] == "storage_unavailable" for e in res.events)
    assert not any(e["type"] == "transaction_saved" for e in res.events)


def _setup_delete(agent, store, llm):
    t = tx("2026-12-01", 150, desc="Groceries")
    store.transactions.append(t)
    llm.push([("request_delete_transactions", {"transaction_ids": [t.id]})], "Please confirm the deletion.")
    s = agent.new_session()
    res = agent.chat(s, "delete my groceries transaction")
    return s, t, res


def test_delete_requires_confirmation_then_yes_deletes(agent, store, llm):
    s, t, res = _setup_delete(agent, store, llm)
    assert len(store.transactions) == 1, "must not delete before confirmation"
    assert last_result(llm, "request_delete_transactions")["deleted"] is False
    token = [e for e in res.events if e["type"] == "confirmation_required"][0]["token"]
    calls_before = llm.calls
    res2 = agent.chat(s, "yes")
    assert store.transactions == [] and llm.calls == calls_before  # decided by code, not by the model
    assert res2.events[0]["type"] == "deleted"
    assert agent.confirm(s, token).events[0]["error"] == "confirmation_expired"  # tokens are single-use


def test_delete_cancel_and_arabic_confirm(agent, store, llm):
    s, t, _ = _setup_delete(agent, store, llm)
    agent.chat(s, "لا")
    assert len(store.transactions) == 1
    s, t2, _ = _setup_delete(agent, store, llm)
    agent.chat(s, "نعم")
    assert t2.id not in [x.id for x in store.transactions]


def test_changing_topic_expires_pending_delete(agent, store, llm):
    s, t, res = _setup_delete(agent, store, llm)
    llm.push("Sure.")
    agent.chat(s, "actually, how much did I spend?")
    llm.push("There is nothing to confirm.")
    agent.chat(s, "yes")
    assert len(store.transactions) == 1


def test_update_transaction(agent, store, llm):
    t = tx("2026-12-01", 150, desc="Groceries")
    store.transactions.append(t)
    llm.push([("update_transaction", {"transaction_id": t.id, "amount": 165})], "Updated.")
    res = agent.chat(agent.new_session(), f"Change {t.id} to 165")
    assert store.transactions[0].amount == 165
    assert any(e["type"] == "transaction_updated" for e in res.events)


def test_gemini_outage_rolls_back_and_explains(agent, store, llm):
    llm.push(LLMError("unavailable", "Gemini request failed (ServerError 503)."))
    s = agent.new_session()
    res = agent.chat(s, "I spent 150 SAR on groceries today.")
    assert "Gemini" in res.reply and s.history == [] and store.transactions == []


def test_pending_to_pay_and_settle(agent, store, llm):
    llm.push([(REC, {"type": "to_pay", "amount": 1200, "description": "Credit card bill", "due_date": "2026-12-10"})], "Noted.")
    agent.chat(agent.new_session(), "I need to pay 1200 for my credit card by Dec 10")
    p = store.pending[0]
    assert (p.type, p.due_date, p.status, p.category) == ("To Pay", "2026-12-10", "Pending", "Debt")
    llm.push([("settle_pending", {"pending_id": p.id})], "Marked as paid.")
    agent.chat(agent.new_session(), f"I paid {p.id}")
    assert store.pending[0].status == "Paid" and store.transactions[0].amount == 1200


def test_empty_and_overlong_messages(agent, llm):
    s = agent.new_session()
    assert agent.chat(s, "   ").reply == "Please type a message."
    assert "too long" in agent.chat(s, "x" * 2500).reply
    assert llm.calls == 0
