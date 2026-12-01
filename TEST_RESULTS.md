# Test results

| Level | What is real | What is replaced | Purpose |
|---|---|---|---|
| **Offline unit tests** (`uv run pytest`) | All Mizan code: guardrails, categorizer, analytics, agent loop, ledger, HTTP API, exchange-rate error handling | Gemini → scripted `FakeLLM`; exchange-rate HTTP → mocked responses | Fast, repeatable checks of the logic |
| **Real API check** (`scripts/check_setup.py` and the calls below) | The real exchange-rate API over the internet | Nothing | Shows the external integration works |
| **Demo video** (Demo Mode) | Agent loop, tools, guardrails, ledger, analytics, exchange-rate API | The AI engine: decisions and wording are **scripted** (`mizan/demo_llm.py`) | Shows the complete workflow without any API key |

---

## 1. Offline unit tests

**Run:** 2026-12-01 18:05 (Asia/Riyadh) · Python 3.11 (uv) · Windows 11
**Result:** ✅ **67 passed, 0 failed** (0.7 s), including 5 tests that run every Demo Mode video scenario through the real agent, tools and analytics

### Issues found during development and fixed

| Found by | Issue | Fix |
|---|---|---|
| `test_pending_to_pay_and_settle` | "I need to pay 1200 for my credit card" was filed under *Bills* instead of *Debt*: no keyword rules for money owed | Added To Pay / To Receive keyword rules |
| `scripts/check_setup.py` (real run) | Running the checker created an empty ledger, so the app would skip adding sample history on first start | Sample history is added whenever the ledger is empty |
| Browser review | Switching views via the URL hash didn't update the page | `hashchange` listener |
| Browser review | Balance-beam card overflowed at 820–1080 px widths | Stacked layout at tablet widths |
| Browser review | KPI cards offset by a stray margin rule; "0% vs last month" shown in red | Margin reset; zero change is neutral |
| Setup | A stale user-level `GEMINI_API_KEY` in Windows overrode `.env` (python-dotenv default) | `load_dotenv(override=True)` |

### Full list

```
test_agent.py::test_records_expense_with_category PASSED
test_agent.py::test_records_income_salary PASSED
test_agent.py::test_arabic_input_auto_categorised_by_keywords PASSED
test_agent.py::test_summary_numbers_come_from_the_ledger PASSED
test_agent.py::test_missing_amount_is_never_guessed PASSED
test_agent.py::test_clarification_follow_up_uses_the_answer PASSED
test_agent.py::test_invalid_amounts_rejected PASSED
test_agent.py::test_foreign_currency_must_be_converted_first PASSED
test_agent.py::test_convert_then_record_in_sar PASSED
test_agent.py::test_converted_amount_must_match_the_live_rate PASSED
test_agent.py::test_conversion_question_only PASSED
test_agent.py::test_exchange_api_failure_is_reported PASSED
test_agent.py::test_bad_currency_codes PASSED
test_agent.py::test_future_dated_expense_rejected PASSED
test_agent.py::test_same_call_twice_in_one_turn_writes_once PASSED
test_agent.py::test_unusual_spending_reported_on_record PASSED
test_agent.py::test_storage_failure_is_reported_not_hidden PASSED
test_agent.py::test_delete_requires_confirmation_then_yes_deletes PASSED
test_agent.py::test_delete_cancel_and_arabic_confirm PASSED
test_agent.py::test_changing_topic_expires_pending_delete PASSED
test_agent.py::test_update_transaction PASSED
test_agent.py::test_gemini_outage_rolls_back_and_explains PASSED
test_agent.py::test_pending_to_pay_and_settle PASSED
test_agent.py::test_empty_and_overlong_messages PASSED
test_analytics.py::test_summary_totals_and_categories PASSED
test_analytics.py::test_period_bounds PASSED
test_analytics.py::test_unusual_transaction_is_flagged_against_own_history PASSED
test_analytics.py::test_no_flag_without_enough_history PASSED
test_analytics.py::test_category_month_anomaly_and_report PASSED
test_analytics.py::test_dashboard_shape PASSED
test_demo_mode.py::test_logging_english_and_arabic PASSED
test_demo_mode.py::test_salary_income PASSED
test_demo_mode.py::test_clarification_then_answer PASSED
test_demo_mode.py::test_conversion_question_and_convert_record PASSED
test_demo_mode.py::test_questions_report_anomaly_delete PASSED
test_storage_fx_server.py::test_ledger_roundtrip_update_delete PASSED
test_storage_fx_server.py::test_corrupt_ledger_is_an_error_not_silent_data_loss PASSED
test_storage_fx_server.py::test_sample_history_is_labelled_and_never_this_month PASSED
test_storage_fx_server.py::test_fx_convert_and_cache PASSED
test_storage_fx_server.py::test_fx_errors[down-network] PASSED
test_storage_fx_server.py::test_fx_errors[500-api] PASSED
test_storage_fx_server.py::test_fx_errors[bad_code-unsupported_currency] PASSED
test_storage_fx_server.py::test_api_health_chat_dashboard PASSED
test_storage_fx_server.py::test_api_reports_storage_outage PASSED
test_storage_fx_server.py::test_api_fx_check_failure PASSED
test_text_and_categories.py::test_extract_numbers[I spent 150 SAR on groceries today.-expected0] PASSED
test_text_and_categories.py::test_extract_numbers[I received my salary of 8,500 SAR.-expected1] PASSED
test_text_and_categories.py::test_extract_numbers[\u0635\u0631\u0641\u062a 75 \u0631\u064a\u0627\u0644 \u0639\u0644\u0649 \u0627\u0644\u0628\u0646\u0632\u064a\u0646 \u0627\u0644\u064a\u0648\u0645.-expected2] PASSED
test_text_and_categories.py::test_extract_numbers[\u0635\u0631\u0641\u062a \u0667\u0665 \u0631\u064a\u0627\u0644 \u0639\u0644\u0649 \u0627\u0644\u0628\u0646\u0632\u064a\u0646-expected3] PASSED
test_text_and_categories.py::test_extract_numbers[paid 12.50 for coffee-expected4] PASSED
test_text_and_categories.py::test_extract_numbers[bonus of 1.5k-expected5] PASSED
test_text_and_categories.py::test_extract_numbers[no numbers here-expected6] PASSED
test_text_and_categories.py::test_arabic_digits_and_separators PASSED
test_text_and_categories.py::test_relative_dates[I spent 150 SAR on groceries today.-0] PASSED
test_text_and_categories.py::test_relative_dates[\u0635\u0631\u0641\u062a 75 \u0631\u064a\u0627\u0644 \u0639\u0644\u0649 \u0627\u0644\u0628\u0646\u0632\u064a\u0646 \u0627\u0644\u064a\u0648\u0645.-0] PASSED
test_text_and_categories.py::test_relative_dates[paid 40 for lunch yesterday--1] PASSED
test_text_and_categories.py::test_relative_dates[\u062f\u0641\u0639\u062a 30 \u0631\u064a\u0627\u0644 \u0623\u0645\u0633--1] PASSED
test_text_and_categories.py::test_relative_dates[day before yesterday I paid 20--2] PASSED
test_text_and_categories.py::test_explicit_dates_and_none PASSED
test_text_and_categories.py::test_keyword_categoriser[groceries at Panda-Expense-expected0] PASSED
test_text_and_categories.py::test_keyword_categoriser[\u0635\u0631\u0641\u062a 75 \u0631\u064a\u0627\u0644 \u0639\u0644\u0649 \u0627\u0644\u0628\u0646\u0632\u064a\u0646 \u0627\u0644\u064a\u0648\u0645-Expense-expected1] PASSED
test_text_and_categories.py::test_keyword_categoriser[\u0645\u0637\u0639\u0645 \u0627\u0644\u0628\u064a\u0643-Expense-expected2] PASSED
test_text_and_categories.py::test_keyword_categoriser[monthly salary-Income-expected3] PASSED
test_text_and_categories.py::test_keyword_categoriser[\u0627\u0633\u062a\u0644\u0645\u062a \u0627\u0644\u0631\u0627\u062a\u0628-Income-expected4] PASSED
test_text_and_categories.py::test_keyword_categoriser[Netflix subscription-Expense-expected5] PASSED
test_text_and_categories.py::test_keyword_categoriser[\u0632\u0643\u0627\u0629 \u0627\u0644\u0645\u0627\u0644-Expense-expected6] PASSED
test_text_and_categories.py::test_categorise_prefers_valid_gemini_category_and_validates PASSED
============================= 67 passed in 0.70s ==============================
```

### Scenario coverage (offline)

| Assignment scenario | Test(s) |
|---|---|
| "I spent 150 SAR on groceries today." | `test_records_expense_with_category`, `test_api_health_chat_dashboard` |
| "I received my salary of 8,500 SAR." | `test_records_income_salary`, `test_extract_numbers` |
| "How much did I spend this month?" / by category | `test_summary_numbers_come_from_the_ledger`, `test_summary_totals_and_categories` |
| "صرفت 75 ريال على البنزين اليوم." | `test_arabic_input_auto_categorised_by_keywords`, `test_relative_dates`, `test_keyword_categoriser` |
| Currency conversion (external API) | `test_convert_then_record_in_sar`, `test_converted_amount_must_match_the_live_rate`, `test_conversion_question_only`, `test_fx_convert_and_cache` |
| Missing information | `test_missing_amount_is_never_guessed`, `test_clarification_follow_up_uses_the_answer` |
| Invalid inputs | `test_invalid_amounts_rejected`, `test_foreign_currency_must_be_converted_first`, `test_bad_currency_codes`, `test_future_dated_expense_rejected`, `test_empty_and_overlong_messages` |
| External service / storage failures | `test_exchange_api_failure_is_reported`, `test_fx_errors` (network / HTTP 500 / unknown currency), `test_api_fx_check_failure`, `test_storage_failure_is_reported_not_hidden`, `test_corrupt_ledger_is_an_error_not_silent_data_loss`, `test_api_reports_storage_outage` |
| Delete confirmation | `test_delete_requires_confirmation_then_yes_deletes`, `test_delete_cancel_and_arabic_confirm`, `test_changing_topic_expires_pending_delete` |
| Unusual spending | `test_unusual_transaction_is_flagged_against_own_history`, `test_category_month_anomaly_and_report`, `test_unusual_spending_reported_on_record` |
| Labelled sample data | `test_sample_history_is_labelled_and_never_this_month` |

---

## 2. Real exchange-rate API calls

Made through Mizan's own client (`mizan/fx.py`) against `https://open.er-api.com/v6/latest/{BASE}`
on 2026-12-01 17:27 (Asia/Riyadh). No API key was used.

| Request | Rate | Result | Rates updated (provider) | Source |
|---|---|---|---|---|
| 100 USD → SAR | 3.75 | **375.00 SAR** | Tue, 01 Dec 2026 00:02:31 +0000 | live |
| 1,000 SAR → EUR | 0.244871 | **244.87 EUR** | Tue, 01 Dec 2026 00:02:31 +0000 | live |
| 250 AED → SAR | 1.021103 | **255.28 SAR** | Tue, 01 Dec 2026 00:02:31 +0000 | live |

`scripts/check_setup.py` on the same day: `[ OK ] Exchange-rate API: 100 USD = 375.00 SAR (rates updated Tue, 01 Dec 2026 00:02:31 +0000)`.

## 3. Verified vs demonstrated

| Capability | Status | Evidence |
|---|---|---|
| Guardrails, categorization, Arabic parsing, analytics, ledger, delete confirmation | ✅ **Verified** | 67 offline tests (above) |
| Exchange-rate API integration (real HTTPS, no key) | ✅ **Verified live** | Real calls in section 2; real response recorded in the video |
| Complete agent workflow (message → tool calls → saved data → reply) | 🟡 **Demonstrated in Demo Mode** | Video. AI decisions and wording are scripted and labelled "Demo Mode" on screen; tool execution and data are real |
| Gemini as the AI engine (`GeminiLLM`, function calling) | ⚪ **Implemented, not exercised in the recording** | Code in `mizan/agent.py`; no Gemini API key was available. Set `GEMINI_API_KEY` to use it |
