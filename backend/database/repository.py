import json
import sqlite3
import threading
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from backend.core.config import settings
from backend.core.security import AuthenticatedUser


class RepositoryError(RuntimeError):
    """Raised when a local database operation fails."""


# Backwards-compatible alias while refactoring imports
SupabaseRLSError = RepositoryError


def _utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


class LocalSQLiteRepository:
    """Thread-safe SQLite repository scoped by workspace user_id."""

    def __init__(self, db_path: Optional[str] = None) -> None:
        self._db_path = Path(db_path or settings.sqlite_db_path)
        self._lock = threading.Lock()
        self._initialized = False

    def _connect(self) -> sqlite3.Connection:
        self._db_path.parent.mkdir(parents=True, exist_ok=True)
        conn = sqlite3.connect(str(self._db_path), check_same_thread=False)
        conn.row_factory = sqlite3.Row
        conn.execute("PRAGMA foreign_keys = ON;")
        return conn

    def _ensure_schema(self) -> None:
        if self._initialized:
            return
        with self._lock:
            if self._initialized:
                return
            with self._connect() as conn:
                conn.executescript(
                    """
                    CREATE TABLE IF NOT EXISTS incidents (
                        id TEXT PRIMARY KEY,
                        user_id TEXT NOT NULL,
                        title TEXT NOT NULL,
                        status TEXT NOT NULL DEFAULT 'open',
                        overall_risk INTEGER,
                        hook_risk INTEGER,
                        approach_risk INTEGER,
                        created_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_incidents_user ON incidents(user_id, created_at DESC);

                    CREATE TABLE IF NOT EXISTS analyses (
                        id TEXT PRIMARY KEY,
                        incident_id TEXT REFERENCES incidents(id) ON DELETE SET NULL,
                        user_id TEXT NOT NULL,
                        cycle_type TEXT NOT NULL,
                        module_name TEXT NOT NULL,
                        input_type TEXT NOT NULL,
                        analysis_status TEXT NOT NULL,
                        risk_score INTEGER,
                        explanation TEXT NOT NULL,
                        raw_metadata TEXT NOT NULL DEFAULT '{}',
                        created_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_analyses_user ON analyses(user_id, created_at DESC);
                    CREATE INDEX IF NOT EXISTS idx_analyses_incident ON analyses(incident_id, created_at ASC);

                    CREATE TABLE IF NOT EXISTS analysis_signals (
                        id TEXT PRIMARY KEY,
                        analysis_id TEXT NOT NULL REFERENCES analyses(id) ON DELETE CASCADE,
                        signal_name TEXT NOT NULL,
                        evidence TEXT NOT NULL DEFAULT '',
                        score REAL,
                        confidence TEXT NOT NULL DEFAULT 'unknown',
                        quality_status TEXT NOT NULL DEFAULT 'sufficient'
                    );
                    CREATE INDEX IF NOT EXISTS idx_signals_analysis ON analysis_signals(analysis_id);

                    CREATE TABLE IF NOT EXISTS trusted_contacts (
                        id TEXT PRIMARY KEY,
                        user_id TEXT NOT NULL,
                        contact_name TEXT NOT NULL,
                        verification_method TEXT NOT NULL,
                        consent_status TEXT NOT NULL DEFAULT 'pending',
                        created_at TEXT NOT NULL
                    );
                    CREATE INDEX IF NOT EXISTS idx_trusted_user ON trusted_contacts(user_id);
                    """
                )
            self._initialized = True

    async def save_analysis_with_signals(
        self,
        user: AuthenticatedUser,
        *,
        cycle_type: str,
        module_name: str,
        input_type: str,
        analysis_status: str,
        risk_score: Optional[int],
        explanation: str,
        raw_metadata: Dict[str, Any],
        signals: List[Dict[str, Any]],
        incident_id: Optional[str] = None,
    ) -> Optional[str]:
        self._ensure_schema()
        analysis_id = str(uuid.uuid4())
        created_at = _utc_now_iso()
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO analyses (
                        id, incident_id, user_id, cycle_type, module_name, input_type,
                        analysis_status, risk_score, explanation, raw_metadata, created_at
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        analysis_id,
                        incident_id,
                        user.id,
                        cycle_type,
                        module_name,
                        input_type,
                        analysis_status,
                        risk_score,
                        explanation,
                        json.dumps(raw_metadata, default=str),
                        created_at,
                    ),
                )
                for sig in signals:
                    conn.execute(
                        """
                        INSERT INTO analysis_signals (
                            id, analysis_id, signal_name, evidence, score, confidence, quality_status
                        ) VALUES (?, ?, ?, ?, ?, ?, ?)
                        """,
                        (
                            str(uuid.uuid4()),
                            analysis_id,
                            sig["signal_name"],
                            sig.get("evidence", ""),
                            sig.get("score"),
                            str(sig.get("confidence", "unknown")),
                            sig.get("quality_status", "sufficient"),
                        ),
                    )
        return analysis_id

    async def list_analyses(self, user: AuthenticatedUser, limit: int = 50) -> List[Dict[str, Any]]:
        self._ensure_schema()
        with self._lock:
            with self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM analyses WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
                    (user.id, limit),
                ).fetchall()
                results = []
                for row in rows:
                    item = dict(row)
                    item["raw_metadata"] = json.loads(item.get("raw_metadata") or "{}")
                    sig_rows = conn.execute(
                        "SELECT * FROM analysis_signals WHERE analysis_id = ?",
                        (item["id"],),
                    ).fetchall()
                    item["analysis_signals"] = [dict(s) for s in sig_rows]
                    results.append(item)
                return results

    async def list_incidents(self, user: AuthenticatedUser, limit: int = 50) -> List[Dict[str, Any]]:
        self._ensure_schema()
        with self._lock:
            with self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM incidents WHERE user_id = ? ORDER BY created_at DESC LIMIT ?",
                    (user.id, limit),
                ).fetchall()
                return [dict(r) for r in rows]

    async def delete_analysis(self, user: AuthenticatedUser, analysis_id: str) -> bool:
        self._ensure_schema()
        with self._lock:
            with self._connect() as conn:
                cur = conn.execute(
                    "DELETE FROM analyses WHERE id = ? AND user_id = ?",
                    (analysis_id, user.id),
                )
                return cur.rowcount > 0

    async def create_incident(self, user: AuthenticatedUser, title: str) -> Dict[str, Any]:
        self._ensure_schema()
        inc_id = str(uuid.uuid4())
        created_at = _utc_now_iso()
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    "INSERT INTO incidents (id, user_id, title, status, created_at) VALUES (?, ?, ?, ?, ?)",
                    (inc_id, user.id, title, "open", created_at),
                )
        return {
            "id": inc_id,
            "user_id": user.id,
            "title": title,
            "status": "open",
            "overall_risk": None,
            "hook_risk": None,
            "approach_risk": None,
            "created_at": created_at,
        }

    async def get_incident_with_analyses(
        self, user: AuthenticatedUser, incident_id: str
    ) -> Optional[Dict[str, Any]]:
        self._ensure_schema()
        with self._lock:
            with self._connect() as conn:
                inc = conn.execute(
                    "SELECT * FROM incidents WHERE id = ? AND user_id = ?",
                    (incident_id, user.id),
                ).fetchone()
                if not inc:
                    return None
                incident = dict(inc)
                ana_rows = conn.execute(
                    "SELECT * FROM analyses WHERE incident_id = ? AND user_id = ? ORDER BY created_at ASC",
                    (incident_id, user.id),
                ).fetchall()
                analyses = []
                for row in ana_rows:
                    item = dict(row)
                    item["raw_metadata"] = json.loads(item.get("raw_metadata") or "{}")
                    sig_rows = conn.execute(
                        "SELECT * FROM analysis_signals WHERE analysis_id = ?",
                        (item["id"],),
                    ).fetchall()
                    item["analysis_signals"] = [dict(s) for s in sig_rows]
                    analyses.append(item)
                incident["analyses"] = analyses
                return incident

    async def attach_analysis_to_incident(
        self, user: AuthenticatedUser, incident_id: str, analysis_id: str
    ) -> bool:
        self._ensure_schema()
        with self._lock:
            with self._connect() as conn:
                cur = conn.execute(
                    "UPDATE analyses SET incident_id = ? WHERE id = ? AND user_id = ?",
                    (incident_id, analysis_id, user.id),
                )
                return cur.rowcount > 0

    async def update_incident_scores(
        self,
        user: AuthenticatedUser,
        incident_id: str,
        *,
        hook_risk: Optional[int],
        approach_risk: Optional[int],
        overall_risk: Optional[int],
    ) -> None:
        self._ensure_schema()
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    "UPDATE incidents SET hook_risk = ?, approach_risk = ?, overall_risk = ? WHERE id = ? AND user_id = ?",
                    (hook_risk, approach_risk, overall_risk, incident_id, user.id),
                )

    async def delete_incident(self, user: AuthenticatedUser, incident_id: str) -> bool:
        self._ensure_schema()
        with self._lock:
            with self._connect() as conn:
                cur = conn.execute(
                    "DELETE FROM incidents WHERE id = ? AND user_id = ?",
                    (incident_id, user.id),
                )
                return cur.rowcount > 0

    async def list_trusted_contacts(self, user: AuthenticatedUser) -> List[Dict[str, Any]]:
        self._ensure_schema()
        with self._lock:
            with self._connect() as conn:
                rows = conn.execute(
                    "SELECT * FROM trusted_contacts WHERE user_id = ? ORDER BY created_at DESC",
                    (user.id,),
                ).fetchall()
                return [dict(r) for r in rows]

    async def create_trusted_contact(
        self, user: AuthenticatedUser, *, contact_name: str, verification_method: str, consent_status: str = "pending"
    ) -> Dict[str, Any]:
        self._ensure_schema()
        cid = str(uuid.uuid4())
        created_at = _utc_now_iso()
        with self._lock:
            with self._connect() as conn:
                conn.execute(
                    """
                    INSERT INTO trusted_contacts (id, user_id, contact_name, verification_method, consent_status, created_at)
                    VALUES (?, ?, ?, ?, ?, ?)
                    """,
                    (cid, user.id, contact_name, verification_method, consent_status, created_at),
                )
        return {
            "id": cid,
            "user_id": user.id,
            "contact_name": contact_name,
            "verification_method": verification_method,
            "consent_status": consent_status,
            "created_at": created_at,
        }

    async def delete_trusted_contact(self, user: AuthenticatedUser, contact_id: str) -> bool:
        self._ensure_schema()
        with self._lock:
            with self._connect() as conn:
                cur = conn.execute(
                    "DELETE FROM trusted_contacts WHERE id = ? AND user_id = ?",
                    (contact_id, user.id),
                )
                return cur.rowcount > 0


repo = LocalSQLiteRepository()
