import threading
from datetime import datetime, timezone

_lock = threading.Lock()

_state = {
    "running": False,
    "phase": "idle",  # idle | listing | details | indexing | done | error
    "gp_codes": [],
    "total_known": None,
    "list_collected": 0,
    "details_done": 0,
    "details_total": None,
    "index_done": 0,
    "index_total": None,
    "started_at": None,
    "finished_at": None,
    "error": None,
    "last_stats": None,
}


def snapshot() -> dict:
    with _lock:
        return dict(_state)


def start(gp_codes: list[str]) -> bool:
    """Returns False if a run is already in progress."""
    with _lock:
        if _state["running"]:
            return False
        _state.update(
            running=True,
            phase="listing",
            gp_codes=gp_codes,
            total_known=None,
            list_collected=0,
            details_done=0,
            details_total=None,
            index_done=0,
            index_total=None,
            started_at=datetime.now(timezone.utc).isoformat(),
            finished_at=None,
            error=None,
        )
        return True


def update(**kwargs) -> None:
    with _lock:
        _state.update(kwargs)


def finish(stats: dict | None = None, error: str | None = None) -> None:
    with _lock:
        _state.update(
            running=False,
            phase="error" if error else "done",
            finished_at=datetime.now(timezone.utc).isoformat(),
            error=error,
            last_stats=stats,
        )
