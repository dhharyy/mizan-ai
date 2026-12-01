"""The Mizan AI agent loop.

Flow for each user message:
  1. Deterministic pre-checks (pending delete confirmation: "yes"/"نعم" or "no"/"لا").
  2. Send the conversation + system prompt + tool declarations to Gemini.
  3. If Gemini requests tool calls, run them (validated, against the local ledger and the exchange-rate API) and send the
     results back. Repeat (max MAX_STEPS).
  4. Return Gemini's final text plus structured "events" the UI renders as cards
     (saved transaction, summary, report, confirmation request, error) and a tool trace.

The LLM is behind a small adapter interface so the offline tests can replay scripted model
responses while the app itself always talks to the real Gemini API.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field
from typing import Any, Protocol

from .config import Settings
from .logging_utils import setup_logging
from .prompts import build_system_prompt
from .fx import ExchangeRateClient
from .storage import StorageError, TransactionStore
from .textnorm import normalize_arabic
from .tools import TOOL_DECLARATIONS, PendingAction, ToolContext, run_tool

log = setup_logging("mizan.agent")

MAX_STEPS = 6
_YES = re.compile(r"^\s*(yes|y|yeah|yep|confirm|confirmed|ok|okay|sure|go ahead|delete it|نعم|اي|ايوه|ايه|اكد|اكيد|تمام|موافق|احذف|احذفها|احذفه)\s*[.!]?\s*$")
_NO = re.compile(r"^\s*(no|n|nope|cancel|stop|don'?t|لا|الغاء|الغ|لا تحذف|خلاص لا)\s*[.!]?\s*$")


# ---------------------------------------------------------------------------------------------
# LLM adapter
# ---------------------------------------------------------------------------------------------
@dataclass
class ToolCall:
    name: str
    args: dict[str, Any]
    id: str | None = None


@dataclass
class LLMReply:
    text: str
    calls: list[ToolCall]


class LLM(Protocol):
    model: str

    def new_history(self) -> list[Any]: ...
    def add_user(self, history: list[Any], text: str) -> None: ...
    def generate(self, history: list[Any], system: str) -> LLMReply: ...
    def add_tool_results(self, history: list[Any], results: list[tuple[ToolCall, dict[str, Any]]]) -> None: ...


class LLMError(Exception):
    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind, self.message = kind, message


class GeminiLLM:
    """Adapter for the Google Gen AI SDK (google-genai) with manual function calling."""

    engine = "gemini"

    def __init__(self, api_key: str, model: str):
        from google import genai
        from google.genai import types

        self._types = types
        self.model = model
        self._client = genai.Client(api_key=api_key)
        self._tools = [types.Tool(function_declarations=[
            types.FunctionDeclaration(name=d["name"], description=d["description"], parameters_json_schema=d["parameters"])
            for d in TOOL_DECLARATIONS])]

    def new_history(self) -> list[Any]:
        return []

    def add_user(self, history: list[Any], text: str) -> None:
        history.append(self._types.Content(role="user", parts=[self._types.Part.from_text(text=text)]))

    def generate(self, history: list[Any], system: str) -> LLMReply:
        t = self._types
        try:
            resp = self._client.models.generate_content(
                model=self.model, contents=history,
                config=t.GenerateContentConfig(
                    system_instruction=system, tools=self._tools, temperature=0.2,
                    automatic_function_calling=t.AutomaticFunctionCallingConfig(disable=True),
                ))
        except Exception as e:  # google.genai.errors.APIError, network errors ...
            code = getattr(e, "code", None)
            kind = {400: "bad_request", 401: "auth", 403: "auth", 404: "model_not_found", 429: "rate_limited"}.get(code, "unavailable")
            log.error("Gemini call failed: %s %s", type(e).__name__, code)
            raise LLMError(kind, f"Gemini request failed ({type(e).__name__}{' ' + str(code) if code else ''}).") from None
        cand = resp.candidates[0] if resp.candidates else None
        if cand is None or cand.content is None:
            raise LLMError("empty", "Gemini returned no answer (possibly blocked by safety filters).")
        history.append(cand.content)  # keeps thought signatures intact for the next call
        calls = [ToolCall(p.function_call.name, dict(p.function_call.args or {}), getattr(p.function_call, "id", None))
                 for p in (cand.content.parts or []) if p.function_call]
        text = "".join(p.text for p in (cand.content.parts or []) if p.text and not getattr(p, "thought", False))
        return LLMReply(text=text.strip(), calls=calls)

    def add_tool_results(self, history: list[Any], results: list[tuple[ToolCall, dict[str, Any]]]) -> None:
        t = self._types
        parts = []
        for call, result in results:
            fr = t.FunctionResponse(name=call.name, response=_jsonable(result))
            if call.id:
                fr.id = call.id
            parts.append(t.Part(function_response=fr))
        history.append(t.Content(role="user", parts=parts))


def _jsonable(obj: dict[str, Any]) -> dict[str, Any]:
    return json.loads(json.dumps(obj, default=str))


# ---------------------------------------------------------------------------------------------
# Agent
# ---------------------------------------------------------------------------------------------
@dataclass
class Session:
    history: list[Any]
    user_messages: list[str] = field(default_factory=list)
    pending_actions: dict[str, PendingAction] = field(default_factory=dict)
    notes: list[str] = field(default_factory=list)


@dataclass
class AgentResult:
    reply: str
    events: list[dict[str, Any]]
    trace: list[dict[str, Any]]
    model: str

    def to_dict(self) -> dict[str, Any]:
        return {"reply": self.reply, "events": self.events, "trace": self.trace, "model": self.model}


class MizanAgent:
    def __init__(self, store: TransactionStore, llm: LLM, settings: Settings, fx: ExchangeRateClient | None = None):
        self.store, self.llm, self.settings, self.fx = store, llm, settings, fx

    def new_session(self) -> Session:
        return Session(history=self.llm.new_history())

    # ---- confirmations (deterministic, never decided by the LLM) -----------------------
    def confirm(self, session: Session, token: str) -> AgentResult:
        action = session.pending_actions.pop(token, None)
        if not action:
            return AgentResult("That confirmation has expired or was already used. Nothing was deleted.",
                               [{"type": "error", "error": "confirmation_expired"}], [], self.llm.model)
        ids = [i["id"] for i in action.items]
        t0 = time.perf_counter()
        try:
            deleted = self.store.delete_transactions(ids)
        except StorageError as e:
            return AgentResult(f"I couldn't delete anything: {e.message} Your data is unchanged.",
                               [{"type": "error", **e.to_dict()}],
                               [{"tool": "delete_transactions", "ok": False, "ms": _ms(t0)}], self.llm.model)
        except KeyError as e:
            return AgentResult(f"Nothing was deleted: transaction {e} is no longer in the sheet.",
                               [{"type": "error", "error": "not_found"}], [], self.llm.model)
        summary = ", ".join(f"{t.id} ({t.amount:,.2f} SAR, {t.description})" for t in deleted)
        session.notes.append(f"The user confirmed and these transactions were deleted from the ledger: {summary}.")
        arabic = bool(session.user_messages) and any("؀" <= c <= "ۿ" for c in session.user_messages[-1])
        reply = (f"تم حذف {len(deleted)} عملية من السجل: {summary}" if arabic
                 else f"Deleted {len(deleted)} transaction{'s' if len(deleted) != 1 else ''} from your ledger: {summary}.")
        return AgentResult(reply, [{"type": "deleted", "items": [t.public() for t in deleted]}],
                           [{"tool": "delete_transactions", "args": {"ids": ids}, "ok": True, "ms": _ms(t0)}],
                           self.llm.model)

    def cancel(self, session: Session, token: str) -> AgentResult:
        action = session.pending_actions.pop(token, None)
        if action:
            session.notes.append("The user cancelled the deletion request; nothing was deleted.")
        return AgentResult("Okay, cancelled. Nothing was deleted.", [{"type": "cancelled", "token": token}], [],
                           self.llm.model)

    # ---- main entry -------------------------------------------------------------------------
    def chat(self, session: Session, message: str) -> AgentResult:
        message = (message or "").strip()
        if not message:
            return AgentResult("Please type a message.", [], [], self.llm.model)
        if len(message) > 2000:
            return AgentResult("That message is too long. Please keep it under 2,000 characters.", [], [], self.llm.model)

        norm = normalize_arabic(message)
        if session.pending_actions:
            token = next(reversed(session.pending_actions))
            if _YES.match(norm):
                session.user_messages.append(message)
                return self.confirm(session, token)
            if _NO.match(norm):
                session.user_messages.append(message)
                return self.cancel(session, token)
            # Any other message expires the pending request, so a later "yes" can't delete by surprise.
            session.pending_actions.clear()
            session.notes.append("The previous deletion request expired because the user changed the topic; nothing was deleted.")

        session.user_messages.append(message)
        prefix = ""
        if session.notes:
            prefix = "[System notes since your last turn: " + " ".join(session.notes) + "]\n"
            session.notes.clear()
        base_len = len(session.history)
        self.llm.add_user(session.history, prefix + message)

        ctx = ToolContext(store=self.store, today=self.settings.today(), now_iso=self.settings.now().isoformat(timespec="seconds"),
                          currency=self.settings.currency, recent_user_messages=session.user_messages[-3:],
                          pending_actions=session.pending_actions, fx=self.fx)
        system = build_system_prompt(ctx.today, self.settings.timezone, self.settings.currency)
        trace: list[dict[str, Any]] = []

        for _step in range(MAX_STEPS):
            t0 = time.perf_counter()
            try:
                reply = self.llm.generate(session.history, system)
            except LLMError as e:
                trace.append({"tool": "llm", "engine": getattr(self.llm, "engine", "gemini"), "ok": False, "error": e.kind, "ms": _ms(t0)})
                # Roll back this turn so the conversation history stays valid for the next message.
                del session.history[base_len:]
                ctx.events.append({"type": "error", "error": "gemini_unavailable", "kind": e.kind, "message": e.message})
                saved = [ev for ev in ctx.events if ev["type"] in ("transaction_saved", "pending_saved")]
                if saved:
                    session.notes.append("Before an AI service error, these were saved to the ledger: " + "; ".join(
                        json.dumps(ev.get("transaction") or ev.get("item"), default=str) for ev in saved))
                note = " Anything shown above as saved was written to your ledger before the error." if saved else ""
                return AgentResult(f"I couldn't reach the Gemini AI service ({e.kind}).{note} Please try again.",
                                   ctx.events, trace, self.llm.model)
            trace.append({"tool": "llm", "engine": getattr(self.llm, "engine", "gemini"), "ok": True, "ms": _ms(t0),
                          "calls": [c.name for c in reply.calls]})
            if not reply.calls:
                text = reply.text or "Done."
                return AgentResult(text, ctx.events, trace, self.llm.model)
            results = []
            for call in reply.calls:
                t1 = time.perf_counter()
                result = run_tool(ctx, call.name, call.args)
                trace.append({"tool": call.name, "args": call.args, "ok": bool(result.get("ok")),
                              "error": result.get("error"), "ms": _ms(t1)})
                log.info("tool %s ok=%s %s", call.name, result.get("ok"), result.get("error") or "")
                results.append((call, result))
            self.llm.add_tool_results(session.history, results)

        return AgentResult("I needed too many steps to answer that. Please rephrase or split the request.",
                           ctx.events, trace, self.llm.model)


def _ms(t0: float) -> int:
    return int((time.perf_counter() - t0) * 1000)
