"""
queue_manager.py — SQLite-backed script queue with status tracking.

States: generated → reviewed → assembled → scheduled → posted
"""

import json
import sqlite3
import uuid
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List, Optional


class QueueManager:
    STATUS_ORDER = ["generated", "reviewed", "assembled", "scheduled", "posted"]

    def __init__(self, db_path: str = "data/scripts.db"):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                CREATE TABLE IF NOT EXISTS scripts (
                    id              TEXT PRIMARY KEY,
                    topic           TEXT NOT NULL,
                    category        TEXT NOT NULL,
                    category_label  TEXT,
                    hook            TEXT,
                    body            TEXT,
                    cta             TEXT,
                    full_script     TEXT,
                    word_count      INTEGER DEFAULT 0,
                    energy_score    REAL    DEFAULT 0.0,
                    flagged         INTEGER DEFAULT 0,
                    flag_reason     TEXT    DEFAULT '',
                    status          TEXT    DEFAULT 'generated',
                    notes           TEXT    DEFAULT '',
                    created_at      TEXT,
                    reviewed_at     TEXT,
                    assembled_at    TEXT,
                    scheduled_at    TEXT,
                    posted_at       TEXT,
                    scheduled_date  TEXT,
                    channel         TEXT
                )
                """
            )
            conn.commit()

    @staticmethod
    def _row_to_dict(row: sqlite3.Row) -> Dict[str, Any]:
        d = dict(row)
        if d.get("body"):
            try:
                d["body"] = json.loads(d["body"])
            except (json.JSONDecodeError, TypeError):
                pass
        d["flagged"] = bool(d.get("flagged", 0))
        return d

    def add_script(self, data: Dict) -> str:
        script_id = data.get("id") or str(uuid.uuid4())[:8]
        with self._connect() as conn:
            conn.execute(
                """
                INSERT OR REPLACE INTO scripts (
                    id, topic, category, category_label,
                    hook, body, cta, full_script,
                    word_count, energy_score, flagged, flag_reason,
                    status, notes, created_at
                ) VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)
                """,
                (
                    script_id,
                    data.get("topic", ""),
                    data.get("category", ""),
                    data.get("category_label", ""),
                    data.get("hook", ""),
                    json.dumps(data.get("body", [])),
                    data.get("cta", ""),
                    data.get("full_script", ""),
                    data.get("word_count", 0),
                    data.get("energy_score", 0.0),
                    1 if data.get("flagged") else 0,
                    data.get("flag_reason", ""),
                    data.get("status", "generated"),
                    data.get("notes", ""),
                    data.get("created_at", datetime.utcnow().isoformat()),
                ),
            )
            conn.commit()
        return script_id

    def update_status(
        self,
        script_id: str,
        status: str,
        scheduled_date: Optional[str] = None,
        channel: Optional[str] = None,
    ) -> None:
        ts_field_map = {
            "reviewed": "reviewed_at",
            "assembled": "assembled_at",
            "scheduled": "scheduled_at",
            "posted": "posted_at",
        }
        fields: Dict[str, Any] = {"status": status}
        ts_field = ts_field_map.get(status)
        if ts_field:
            fields[ts_field] = datetime.utcnow().isoformat()
        if scheduled_date is not None:
            fields["scheduled_date"] = scheduled_date
        if channel is not None:
            fields["channel"] = channel

        set_clause = ", ".join(f"{k}=?" for k in fields)
        values = list(fields.values()) + [script_id]
        with self._connect() as conn:
            conn.execute(f"UPDATE scripts SET {set_clause} WHERE id=?", values)
            conn.commit()

    def flag_script(self, script_id: str, reason: str = "Manual flag") -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE scripts SET flagged=1, flag_reason=? WHERE id=?",
                (reason, script_id),
            )
            conn.commit()

    def unflag_script(self, script_id: str) -> None:
        with self._connect() as conn:
            conn.execute(
                "UPDATE scripts SET flagged=0, flag_reason='' WHERE id=?",
                (script_id,),
            )
            conn.commit()

    def get_by_id(self, script_id: str) -> Optional[Dict]:
        with self._connect() as conn:
            row = conn.execute(
                "SELECT * FROM scripts WHERE id=?", (script_id,)
            ).fetchone()
        return self._row_to_dict(row) if row else None

    def get_by_status(self, status: str) -> List[Dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM scripts WHERE status=? ORDER BY created_at", (status,)
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def get_flagged(self) -> List[Dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM scripts WHERE flagged=1 ORDER BY created_at"
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def get_recent(self, n: int = 10) -> List[Dict]:
        with self._connect() as conn:
            rows = conn.execute(
                "SELECT * FROM scripts ORDER BY created_at DESC LIMIT ?", (n,)
            ).fetchall()
        return [self._row_to_dict(r) for r in rows]

    def get_stats(self) -> Dict[str, int]:
        with self._connect() as conn:
            stats = {}
            for status in self.STATUS_ORDER:
                count = conn.execute(
                    "SELECT COUNT(*) FROM scripts WHERE status=?", (status,)
                ).fetchone()[0]
                stats[status] = count
            stats["flagged"] = conn.execute(
                "SELECT COUNT(*) FROM scripts WHERE flagged=1"
            ).fetchone()[0]
            stats["total"] = conn.execute(
                "SELECT COUNT(*) FROM scripts"
            ).fetchone()[0]
        return stats
