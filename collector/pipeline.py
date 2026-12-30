"""Orquestador del Radar de Casos de Uso de IA."""

import os
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Dict, List, Optional

from collector.classifier import classify_use_case
from collector.fetcher import fetch_all_ai_use_cases
from collector.firestore_store import RadarFirestoreDB


def get_default_store(db_path: Optional[Path | str] = None):
    if os.environ.get("K_SERVICE") or os.environ.get("USE_FIRESTORE") == "1":
        return RadarFirestoreDB()
    from collector.db import DEFAULT_DB_PATH, RadarSQLiteDB

    return RadarSQLiteDB(db_path or DEFAULT_DB_PATH)


def run_radar_pipeline(
    db_path: Optional[Path | str] = None,
    days_back: int = 21,
    store: Any = None,
) -> Dict[str, Any]:
    db = store or get_default_store(db_path)
    raw_items, errors = fetch_all_ai_use_cases(days_back=days_back)

    classified: List[Dict[str, Any]] = []
    for raw in raw_items:
        cls = classify_use_case(
            raw.title,
            raw.description,
            default_scope=raw.source.scope,
            default_profile=raw.source.default_profile,
        )
        if not cls.is_relevant:
            continue

        excerpt = (raw.description or cls.summary).strip()
        if len(excerpt) > 850:
            excerpt = excerpt[:847].rsplit(" ", 1)[0] + "..."

        classified.append({
            "uid": raw.uid,
            "title": raw.title[:300],
            "summary": cls.summary,
            "excerpt": excerpt or cls.summary,
            "url": raw.url,
            "published_at": raw.published_at,
            "source_id": raw.source.id,
            "source_name": raw.source_display,
            "kind": raw.source.kind,
            "scope": cls.scope,
            "language": raw.source.language,
            "industry": cls.industry,
            "industry_label": cls.industry_label,
            "pattern": cls.pattern,
            "pattern_label": cls.pattern_label,
            "profile": cls.profile,
            "profile_label": cls.profile_label,
            "tools": cls.tools,
            "thumbnail_url": raw.thumbnail_url,
            "youtube_id": raw.youtube_id,
        })

    ran_at = datetime.now(timezone.utc).isoformat()
    db.save_items(classified, ran_at=ran_at, errors=errors, fetched_raw=len(raw_items))

    return {
        "ran_at": ran_at,
        "fetched_raw": len(raw_items),
        "relevant_saved": len(classified),
        "errors": errors,
    }
