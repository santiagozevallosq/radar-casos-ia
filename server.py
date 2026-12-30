"""API FastAPI y servidor estático para Radar de Casos de Uso de IA."""

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from fastapi import FastAPI, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from collector.classifier import AI_PATTERNS, INDUSTRIES
from collector.pipeline import get_default_store, run_radar_pipeline

BASE_DIR = Path(__file__).resolve().parent
WEB_DIR = BASE_DIR / "web"

AUTO_REFRESH_HOURS = float(os.environ.get("AUTO_REFRESH_HOURS", "24"))
REFRESH_COOLDOWN_SECONDS = int(os.environ.get("REFRESH_COOLDOWN_SECONDS", "300"))

app = FastAPI(
    title="Radar de Casos de Uso de IA",
    description="Casos de uso reales de IA e IA Generativa desde YouTube, blogs técnicos globales y portales Perú/Latam.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

_bootstrap_lock = threading.Lock()
_bootstrapped = False
_refresh_lock = threading.Lock()
_bg_refresh_running = False


def get_db():
    return get_default_store()


def _parse_iso_utc(raw: Optional[str]) -> Optional[datetime]:
    if not raw:
        return None
    try:
        dt = datetime.fromisoformat(raw.replace("Z", "+00:00"))
        return dt if dt.tzinfo else dt.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def _run_background_refresh() -> None:
    global _bg_refresh_running
    try:
        with _refresh_lock:
            run_radar_pipeline(days_back=21, store=get_db())
    except Exception:
        pass
    finally:
        _bg_refresh_running = False


def maybe_trigger_stale_refresh(last_sync: Optional[dict]) -> None:
    global _bg_refresh_running
    if _bg_refresh_running or AUTO_REFRESH_HOURS <= 0:
        return
    last_dt = _parse_iso_utc((last_sync or {}).get("ran_at"))
    if not last_dt:
        return
    age_hours = (datetime.now(timezone.utc) - last_dt).total_seconds() / 3600.0
    if age_hours >= AUTO_REFRESH_HOURS:
        _bg_refresh_running = True
        threading.Thread(target=_run_background_refresh, daemon=True).start()


def ensure_initial_data(db) -> None:
    global _bootstrapped
    if _bootstrapped:
        return
    with _bootstrap_lock:
        if _bootstrapped:
            return
        try:
            if not db.query_items(limit=1):
                run_radar_pipeline(days_back=21, store=db)
        except Exception:
            pass
        finally:
            _bootstrapped = True


@app.get("/api/health")
def health():
    return {"status": "ok"}


@app.get("/api/firebase-config")
def firebase_config():
    cfg_path = BASE_DIR / "firebase-applet-config.json"
    if cfg_path.exists():
        return json.loads(cfg_path.read_text(encoding="utf-8"))
    return {}


@app.get("/api/items")
def list_items(
    kind: Optional[str] = Query(default=None),
    scope: Optional[str] = Query(default=None),
    industry: Optional[str] = Query(default=None),
    pattern: Optional[str] = Query(default=None),
    profile: Optional[str] = Query(default=None),
    tool: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    limit: int = Query(default=200, ge=1, le=300),
):
    db = get_db()
    ensure_initial_data(db)
    items = db.query_items(
        kind=kind,
        scope=scope,
        industry=industry,
        pattern=pattern,
        profile=profile,
        tool=tool,
        search=search,
        limit=limit,
    )
    return {"count": len(items), "items": items}


@app.get("/api/stats")
def stats():
    db = get_db()
    ensure_initial_data(db)
    data = db.get_stats()
    maybe_trigger_stale_refresh(data.get("last_sync"))
    data["industries_catalog"] = [{"id": k, "label": str(v["label"])} for k, v in INDUSTRIES.items()]
    data["patterns_catalog"] = [{"id": k, "label": str(v["label"])} for k, v in AI_PATTERNS.items()]
    return data


@app.post("/api/refresh")
def refresh(
    days_back: int = Query(default=21, ge=1, le=60),
    force: bool = Query(default=False),
):
    db = get_db()
    if not force and REFRESH_COOLDOWN_SECONDS > 0:
        last_sync = db.get_stats().get("last_sync")
        last_dt = _parse_iso_utc((last_sync or {}).get("ran_at"))
        if last_dt:
            elapsed = (datetime.now(timezone.utc) - last_dt).total_seconds()
            if elapsed < REFRESH_COOLDOWN_SECONDS:
                return {
                    "status": "skipped_cooldown",
                    "seconds_remaining": int(REFRESH_COOLDOWN_SECONDS - elapsed),
                    "last_sync": last_sync,
                }
    with _refresh_lock:
        result = run_radar_pipeline(days_back=days_back, store=db)
    return {"status": "updated", **result}


app.mount("/static", StaticFiles(directory=str(WEB_DIR)), name="static")


@app.get("/")
def index():
    return FileResponse(WEB_DIR / "index.html")


if __name__ == "__main__":
    import uvicorn

    port = int(os.environ.get("PORT", "8080"))
    uvicorn.run(app, host="0.0.0.0", port=port)
