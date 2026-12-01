"""Local transaction storage (a JSON file on the user's machine).

The original project stored rows in Google Sheets. For this proof of concept Mizan keeps the
same row model (Date, Amount, Type, Category, Subcategory, Description + ID, currency, audit
fields) in a local JSON file, so no account or credential is needed. Writes are atomic
(write to a temp file, then replace), so a crash can't leave a half-written ledger.
"""

from __future__ import annotations

import json
import os
import secrets
import threading
from dataclasses import asdict, dataclass, field
from pathlib import Path
from typing import Any, Protocol

SAMPLE_TAG = "sample: generated demo history"  # source_text of clearly labelled sample rows


class StorageError(Exception):
    """Reading or writing the ledger failed. `kind` is safe to show to users."""

    def __init__(self, kind: str, message: str):
        super().__init__(message)
        self.kind = kind  # io | corrupt | not_found
        self.message = message

    def to_dict(self) -> dict[str, str]:
        return {"error": "storage_unavailable", "kind": self.kind, "message": self.message}


def new_id() -> str:
    alphabet = "23456789ABCDEFGHJKLMNPQRSTUVWXYZ"
    return "MZ-" + "".join(secrets.choice(alphabet) for _ in range(6))


@dataclass
class Transaction:
    id: str
    date: str  # YYYY-MM-DD
    amount: float
    type: str  # Income | Expense
    category: str
    subcategory: str = ""
    description: str = ""
    currency: str = "SAR"
    created_at: str = ""
    source_text: str = ""
    category_source: str = ""
    row: int = field(default=0, compare=False)  # 1-based position in the ledger

    def public(self) -> dict[str, Any]:
        d = asdict(self)
        d["is_sample"] = self.source_text == SAMPLE_TAG
        d.pop("source_text", None)
        return d


@dataclass
class PendingItem:
    id: str
    date: str
    amount: float
    type: str  # To Receive | To Pay
    category: str
    description: str
    due_date: str
    status: str = "Pending"
    currency: str = "SAR"
    created_at: str = ""
    source_text: str = ""
    row: int = field(default=0, compare=False)

    def public(self) -> dict[str, Any]:
        d = asdict(self)
        d.pop("source_text", None)
        return d


class TransactionStore(Protocol):
    def ensure_schema(self) -> dict[str, Any]: ...
    def list_transactions(self) -> list[Transaction]: ...
    def append_transaction(self, tx: Transaction) -> str: ...
    def append_transactions(self, txs: list[Transaction]) -> str: ...
    def update_transaction(self, tx_id: str, changes: dict[str, Any]) -> Transaction: ...
    def delete_transactions(self, ids: list[str]) -> list[Transaction]: ...
    def list_pending(self) -> list[PendingItem]: ...
    def append_pending(self, item: PendingItem) -> str: ...
    def set_pending_status(self, item_id: str, status: str) -> PendingItem: ...


def _strip(d: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in d.items() if k != "row"}


class LocalJsonStore:
    """TransactionStore backed by a JSON file: {"transactions": [...], "pending": [...]}."""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self._lock = threading.Lock()

    # ---- file I/O ------------------------------------------------------------------------
    def _load(self) -> dict[str, list[dict[str, Any]]]:
        if not self.path.exists():
            return {"transactions": [], "pending": []}
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            raise StorageError("corrupt", f"The ledger file {self.path.name} is not valid JSON.") from None
        except OSError as e:
            raise StorageError("io", f"Could not read {self.path.name} ({type(e).__name__}).") from None
        data.setdefault("transactions", [])
        data.setdefault("pending", [])
        return data

    def _save(self, data: dict[str, Any]) -> None:
        try:
            self.path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self.path.with_suffix(".tmp")
            tmp.write_text(json.dumps(data, ensure_ascii=False, indent=1), encoding="utf-8")
            os.replace(tmp, self.path)
        except OSError as e:
            raise StorageError("io", f"Could not write {self.path.name} ({type(e).__name__}).") from None

    def _txs(self, data: dict[str, Any]) -> list[Transaction]:
        return [Transaction(**{**t, "row": i}) for i, t in enumerate(data["transactions"], start=1)]

    def _pend(self, data: dict[str, Any]) -> list[PendingItem]:
        return [PendingItem(**{**p, "row": i}) for i, p in enumerate(data["pending"], start=1)]

    # ---- TransactionStore ---------------------------------------------------------------
    def ensure_schema(self) -> dict[str, Any]:
        with self._lock:
            data = self._load()
            if not self.path.exists():
                self._save(data)
            return {"title": self.path.name, "transactions": len(data["transactions"])}

    def list_transactions(self, fresh: bool = False) -> list[Transaction]:
        with self._lock:
            return self._txs(self._load())

    def append_transactions(self, txs: list[Transaction]) -> str:
        with self._lock:
            data = self._load()
            data["transactions"].extend(_strip(asdict(t)) for t in txs)
            self._save(data)
            n = len(data["transactions"])
            for i, t in enumerate(txs):
                t.row = n - len(txs) + 1 + i
            return f"{self.path.name} #{n}" if len(txs) == 1 else f"{self.path.name} #{n - len(txs) + 1}-{n}"

    def append_transaction(self, tx: Transaction) -> str:
        return self.append_transactions([tx])

    def update_transaction(self, tx_id: str, changes: dict[str, Any]) -> Transaction:
        with self._lock:
            data = self._load()
            for i, t in enumerate(data["transactions"]):
                if t["id"] == tx_id:
                    t.update(changes)
                    self._save(data)
                    return Transaction(**{**t, "row": i + 1})
            raise KeyError(tx_id)

    def delete_transactions(self, ids: list[str]) -> list[Transaction]:
        with self._lock:
            data = self._load()
            current = {t.id: t for t in self._txs(data)}
            missing = [i for i in ids if i not in current]
            if missing:
                raise KeyError(", ".join(missing))
            data["transactions"] = [t for t in data["transactions"] if t["id"] not in set(ids)]
            self._save(data)
            return [current[i] for i in ids]

    def list_pending(self, fresh: bool = False) -> list[PendingItem]:
        with self._lock:
            return self._pend(self._load())

    def append_pending(self, item: PendingItem) -> str:
        with self._lock:
            data = self._load()
            data["pending"].append(_strip(asdict(item)))
            self._save(data)
            item.row = len(data["pending"])
            return f"{self.path.name} pending #{item.row}"

    def set_pending_status(self, item_id: str, status: str) -> PendingItem:
        with self._lock:
            data = self._load()
            for i, p in enumerate(data["pending"]):
                if p["id"] == item_id:
                    p["status"] = status
                    self._save(data)
                    return PendingItem(**{**p, "row": i + 1})
            raise KeyError(item_id)


class InMemoryStore:
    """Test double used ONLY by the offline unit tests."""

    def __init__(self, fail_with: StorageError | None = None):
        self.transactions: list[Transaction] = []
        self.pending: list[PendingItem] = []
        self.fail_with = fail_with

    def _check(self) -> None:
        if self.fail_with:
            raise self.fail_with

    def ensure_schema(self) -> dict[str, Any]:
        self._check()
        return {"title": "in-memory", "transactions": len(self.transactions)}

    def list_transactions(self, fresh: bool = False) -> list[Transaction]:
        self._check()
        return list(self.transactions)

    def append_transaction(self, tx: Transaction) -> str:
        self._check()
        self.transactions.append(tx)
        tx.row = len(self.transactions)
        return f"memory #{tx.row}"

    def append_transactions(self, txs: list[Transaction]) -> str:
        for t in txs:
            self.append_transaction(t)
        return f"memory #{len(self.transactions)}"

    def update_transaction(self, tx_id: str, changes: dict[str, Any]) -> Transaction:
        self._check()
        for tx in self.transactions:
            if tx.id == tx_id:
                for k, v in changes.items():
                    setattr(tx, k, v)
                return tx
        raise KeyError(tx_id)

    def delete_transactions(self, ids: list[str]) -> list[Transaction]:
        self._check()
        found = [t for t in self.transactions if t.id in ids]
        if len(found) != len(set(ids)):
            raise KeyError(",".join(set(ids) - {t.id for t in found}))
        self.transactions = [t for t in self.transactions if t.id not in ids]
        return found

    def list_pending(self, fresh: bool = False) -> list[PendingItem]:
        self._check()
        return list(self.pending)

    def append_pending(self, item: PendingItem) -> str:
        self._check()
        self.pending.append(item)
        return f"memory pending #{len(self.pending)}"

    def set_pending_status(self, item_id: str, status: str) -> PendingItem:
        self._check()
        for p in self.pending:
            if p.id == item_id:
                p.status = status
                return p
        raise KeyError(item_id)
