"""Demo Mode: the scripted AI drives the REAL agent loop, tools, guardrails and analytics."""

from mizan.agent import MizanAgent
from mizan.demo_llm import DemoLLM
from mizan.sample_data import build_sample_history
from mizan.storage import InMemoryStore
from tests.conftest import TODAY, FakeFx, settings


def make():
    store = InMemoryStore()
    store.transactions.extend(build_sample_history(TODAY))
    return MizanAgent(store, DemoLLM(think_seconds=0), settings(), FakeFx()), store


def mine(store):
    return [t for t in store.transactions if not t.public()["is_sample"]]


def test_logging_english_and_arabic():
    agent, store = make()
    r = agent.chat(agent.new_session(), "I spent 150 SAR on groceries today.")
    t = mine(store)[-1]
    assert (t.amount, t.category, t.subcategory, t.date) == (150, "Food", "Groceries", "2026-12-01")
    assert "Saved **150.00 SAR**" in r.reply and [x["tool"] for x in r.trace] == ["llm", "record_transaction", "llm"]
    assert r.trace[0]["engine"] == "demo-ai"
    r = agent.chat(agent.new_session(), "صرفت 75 ريال على البنزين اليوم.")
    t = mine(store)[-1]
    assert (t.amount, t.category, t.subcategory) == (75, "Transportation", "Fuel")
    assert "تم تسجيل" in r.reply


def test_salary_income():
    agent, store = make()
    agent.chat(agent.new_session(), "I received my salary of 8,500 SAR.")
    t = mine(store)[-1]
    assert (t.type, t.amount, t.category) == ("Income", 8500, "Salary")


def test_clarification_then_answer():
    agent, store = make()
    s = agent.new_session()
    r = agent.chat(s, "I bought coffee today.")
    assert r.reply == "How much did you spend on coffee?" and not mine(store)
    agent.chat(s, "18")
    t = mine(store)[-1]
    assert (t.amount, t.category) == (18, "Food")


def test_conversion_question_and_convert_record():
    agent, store = make()
    r = agent.chat(agent.new_session(), "How much is 250 USD in riyals?")
    assert "250.00 USD = 937.50 SAR" in r.reply and not mine(store)
    r = agent.chat(agent.new_session(), "I paid 120 USD for an online course today.")
    t = mine(store)[-1]
    assert (t.amount, t.category, t.currency) == (450, "Education", "SAR") and "120.00 USD" in t.description
    assert [e["type"] for e in r.events] == ["fx_conversion", "transaction_saved"]


def test_questions_report_anomaly_delete():
    agent, store = make()
    agent.chat(agent.new_session(), "I spent 150 SAR on groceries today.")
    r = agent.chat(agent.new_session(), "How much did I spend this month?")
    assert "**150.00 SAR**" in r.reply
    r = agent.chat(agent.new_session(), "Show my expenses by category.")
    assert "**Food**: 150.00 SAR" in r.reply
    r = agent.chat(agent.new_session(), "I spent 900 SAR on groceries today.")
    assert "Heads-up" in r.reply
    r = agent.chat(agent.new_session(), "Generate my monthly report.")
    assert "unusual item" in r.reply and any(e["type"] == "report" for e in r.events)
    s = agent.new_session()
    r = agent.chat(s, "Delete the 900 SAR grocery transaction from today, it was a mistake.")
    assert "Press **Confirm**" in r.reply and any(t.amount == 900 for t in mine(store))
    token = next(e["token"] for e in r.events if e["type"] == "confirmation_required")
    agent.confirm(s, token)
    assert not any(t.amount == 900 for t in mine(store))
