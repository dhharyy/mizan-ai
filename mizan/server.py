"""FastAPI server: JSON API for the agent + the static Mizan AI web interface.

Run:  uv run uvicorn mizan.server:app --port 8000
"""

from __future__ import annotations

import secrets
import threading
from collections import OrderedDict
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any

from fastapi import FastAPI, HTTPException
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from . import analytics
from .agent import GeminiLLM, MizanAgent, Session
from .demo_llm import DemoLLM
from .config import PROJECT_ROOT, Settings, load_settings
from .fx import ATTRIBUTION, ExchangeRateClient, FxError
from .logging_utils import setup_logging
from .sample_data import build_sample_history
from .storage import SAMPLE_TAG, LocalJsonStore, StorageError, TransactionStore

log = setup_logging("mizan.server")
WEB_DIR = PROJECT_ROOT / "web"


class ChatIn(BaseModel):
    session_id: str | None = None
    message: str = Field(max_length=4000)


class TokenIn(BaseModel):
    session_id: str
    token: str


class AppState:
    def __init__(self, settings: Settings, store: TransactionStore | None = None, llm: Any | None = None,
                 fx: ExchangeRateClient | None = None):
        self.settings = settings
        self.store: TransactionStore = store or LocalJsonStore(settings.data_path())
        self.fx = fx or ExchangeRateClient(settings.fx_base_url)
        self.llm = llm
        if self.llm is None:
            if settings.demo_mode:
                self.llm = DemoLLM()
                log.warning("DEMO MODE: AI decisions are scripted (no Gemini key). Tools, ledger and exchange rates are real.")
            else:
                self.llm = GeminiLLM(settings.gemini_api_key or "", settings.gemini_model)
        self.agent = MizanAgent(self.store, self.llm, settings, self.fx) if self.llm else None
        self.sessions: OrderedDict[str, Session] = OrderedDict()
        self.lock = threading.Lock()

    def init_ledger(self) -> None:
        """Create the ledger on first run, pre-filled with clearly labelled sample history."""
        if isinstance(self.store, LocalJsonStore) and not self.store.list_transactions():
            rows = build_sample_history(self.settings.today())
            self.store.append_transactions(rows)
            log.info("Ledger was empty: added %d labelled sample transactions", len(rows))

    def session(self, sid: str | None) -> tuple[str, Session]:
        assert self.agent
        if sid and sid in self.sessions:
            self.sessions.move_to_end(sid)
            return sid, self.sessions[sid]
        sid = secrets.token_urlsafe(12)
        self.sessions[sid] = self.agent.new_session()
        while len(self.sessions) > 200:
            self.sessions.popitem(last=False)
        return sid, self.sessions[sid]


def create_app(state: AppState | None = None) -> FastAPI:
    st = state or AppState(load_settings())

    @asynccontextmanager
    async def lifespan(_app: FastAPI) -> AsyncIterator[None]:
        st.init_ledger()
        if st.settings.missing() and state is None and not st.settings.demo_mode:
            log.warning("Missing configuration: %s (see SETUP.md)", ", ".join(st.settings.missing()))
        yield

    app = FastAPI(title="Mizan AI", version="1.1.0", docs_url="/api/docs", lifespan=lifespan)
    app.state.mizan = st

    @app.get("/api/health")
    def health() -> dict[str, Any]:
        s = st.settings
        try:
            info = st.store.ensure_schema()
            storage = {"ok": True, "file": info.get("title"), "transactions": info.get("transactions")}
        except StorageError as e:
            storage = {"ok": False, **e.to_dict()}
        return {
            "app": "Mizan AI",
            "missing_config": [] if state is not None or s.demo_mode else s.missing(),
            "gemini": {"configured": st.agent is not None,
                       "mode": "demo" if isinstance(st.llm, DemoLLM) else "gemini",
                       "model": DemoLLM.model if isinstance(st.llm, DemoLLM) else s.gemini_model},
            "storage": storage,
            "fx": {"provider": "ExchangeRate-API open access", "endpoint": st.fx.base_url, "attribution": ATTRIBUTION},
            "currency": s.currency,
            "today": s.today().isoformat(),
        }

    @app.get("/api/fx/check")
    def fx_check() -> dict[str, Any]:
        """Real call to the exchange-rate API (used by the Connections page)."""
        try:
            conv = st.fx.convert(1, "USD", st.settings.currency)
            return {"ok": True, **conv.to_dict()}
        except FxError as e:
            return {"ok": False, **e.to_dict()}

    def _need_agent() -> MizanAgent:
        if not st.agent:
            raise HTTPException(503, detail={"error": "gemini_not_configured",
                                             "message": "Set GEMINI_API_KEY in .env and restart the server."})
        return st.agent

    @app.post("/api/chat")
    def chat(body: ChatIn) -> dict[str, Any]:
        agent = _need_agent()
        with st.lock:
            sid, session = st.session(body.session_id)
        result = agent.chat(session, body.message)
        return {"session_id": sid, **result.to_dict()}

    @app.post("/api/confirm")
    def confirm(body: TokenIn) -> dict[str, Any]:
        agent = _need_agent()
        sid, session = st.session(body.session_id)
        return {"session_id": sid, **agent.confirm(session, body.token).to_dict()}

    @app.post("/api/cancel")
    def cancel(body: TokenIn) -> dict[str, Any]:
        agent = _need_agent()
        sid, session = st.session(body.session_id)
        return {"session_id": sid, **agent.cancel(session, body.token).to_dict()}

    @app.get("/api/dashboard")
    def dashboard() -> Any:
        try:
            txs = st.store.list_transactions()
            pending = st.store.list_pending()
        except StorageError as e:
            return JSONResponse(status_code=503, content=e.to_dict())
        data = analytics.dashboard(txs, st.settings.today())
        samples = [t for t in txs if t.source_text == SAMPLE_TAG]
        data["sample"] = {"rows": len(samples), "months": sorted({t.date[:7] for t in samples})}
        open_items = [p for p in pending if p.status.lower() == "pending"]
        data["pending"] = {
            "to_receive": round(sum(p.amount for p in open_items if p.type == "To Receive"), 2),
            "to_pay": round(sum(p.amount for p in open_items if p.type == "To Pay"), 2),
            "items": [p.public() for p in sorted(open_items, key=lambda p: p.due_date)[:6]],
        }
        return data

    @app.get("/api/transactions")
    def transactions(limit: int = 100) -> Any:
        try:
            txs = st.store.list_transactions()
        except StorageError as e:
            return JSONResponse(status_code=503, content=e.to_dict())
        txs.sort(key=lambda t: (t.date, t.created_at), reverse=True)
        return {"items": [t.public() for t in txs[: max(1, min(limit, 500))]], "total": len(txs)}

    @app.get("/")
    def index() -> FileResponse:
        return FileResponse(WEB_DIR / "index.html")

    app.mount("/", StaticFiles(directory=WEB_DIR), name="web")
    return app


app = create_app()  # uvicorn entry point
