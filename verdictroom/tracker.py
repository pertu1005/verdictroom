"""Token usage tracker — daily budget + per-agent breakdown."""

import json
import time
from collections import defaultdict
from pathlib import Path
from threading import Lock


class TokenTracker:
    """In-memory + JSON-persisted tracker. Thread-safe via a coarse lock."""

    def __init__(self, daily_budget: int = 10_000_000, persist_path: str | None = None):
        self.daily_budget = daily_budget
        self.persist_path = Path(persist_path) if persist_path else None
        self._lock = Lock()
        self._state: dict = {"days": {}, "total": 0}
        self._load()

    def _today(self) -> str:
        return time.strftime("%Y-%m-%d", time.gmtime())

    def _load(self):
        if self.persist_path and self.persist_path.exists():
            try:
                self._state = json.loads(self.persist_path.read_text())
            except Exception:
                pass

    def _flush(self):
        if not self.persist_path:
            return
        try:
            self.persist_path.parent.mkdir(parents=True, exist_ok=True)
            self.persist_path.write_text(json.dumps(self._state, indent=2))
        except Exception:
            pass

    def record(self, tokens: int, agent: str = "", run_id: str = ""):
        if not tokens:
            return
        with self._lock:
            today = self._today()
            day = self._state["days"].setdefault(
                today, {"total": 0, "by_agent": {}, "by_run": {}}
            )
            day["total"] += tokens
            day["by_agent"][agent] = day["by_agent"].get(agent, 0) + tokens
            if run_id:
                day["by_run"][run_id] = day["by_run"].get(run_id, 0) + tokens
            self._state["total"] += tokens
            self._flush()

    def stats(self) -> dict:
        with self._lock:
            today = self._today()
            day = self._state["days"].get(today, {"total": 0, "by_agent": {}, "by_run": {}})
            return {
                "today": today,
                "today_tokens": day["total"],
                "today_budget": self.daily_budget,
                "today_pct": round(day["total"] / max(self.daily_budget, 1) * 100, 2),
                "by_agent": dict(day["by_agent"]),
                "all_time_tokens": self._state["total"],
                "days_tracked": len(self._state["days"]),
            }
