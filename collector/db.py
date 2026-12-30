"""Persistencia SQLite local para desarrollo y pruebas del Radar de Casos de Uso de IA."""

import json
import sqlite3
from pathlib import Path
from typing import Any, Dict, List, Optional

from collector.sources import CURATED_SOURCES

DEFAULT_DB_PATH = Path(__file__).resolve().parent.parent / "data" / "radar_ia.db"


class RadarSQLiteDB:
    def __init__(self, db_path: Path | str = DEFAULT_DB_PATH):
        self.db_path = Path(db_path)
        self.db_path.parent.mkdir(parents=True, exist_ok=True)
        self._init_schema()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_schema(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS items (
                    uid TEXT PRIMARY KEY,
                    title TEXT NOT NULL,
                    summary TEXT NOT NULL,
                    excerpt TEXT NOT NULL,
                    url TEXT NOT NULL,
                    published_at TEXT NOT NULL,
                    source_id TEXT NOT NULL,
                    source_name TEXT NOT NULL,
                    kind TEXT NOT NULL,
                    scope TEXT NOT NULL,
                    language TEXT NOT NULL,
                    industry TEXT NOT NULL,
                    industry_label TEXT NOT NULL,
                    pattern TEXT NOT NULL,
                    pattern_label TEXT NOT NULL,
                    profile TEXT NOT NULL,
                    profile_label TEXT NOT NULL,
                    tools_json TEXT NOT NULL,
                    thumbnail_url TEXT NOT NULL DEFAULT '',
                    youtube_id TEXT NOT NULL DEFAULT ''
                );

                CREATE TABLE IF NOT EXISTS sync_runs (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    ran_at TEXT NOT NULL,
                    items_fetched INTEGER NOT NULL,
                    items_saved INTEGER NOT NULL,
                    errors_json TEXT NOT NULL
                );
                """
            )

    def save_items(self, items: List[Dict[str, Any]], ran_at: str, errors: List[str], fetched_raw: int) -> None:
        with self._connect() as conn:
            for it in items:
                conn.execute(
                    """
                    INSERT OR REPLACE INTO items (
                        uid, title, summary, excerpt, url, published_at,
                        source_id, source_name, kind, scope, language,
                        industry, industry_label, pattern, pattern_label,
                        profile, profile_label, tools_json, thumbnail_url, youtube_id
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
                    """,
                    (
                        it["uid"], it["title"], it["summary"], it["excerpt"], it["url"], it["published_at"],
                        it["source_id"], it["source_name"], it["kind"], it["scope"], it["language"],
                        it["industry"], it["industry_label"], it["pattern"], it["pattern_label"],
                        it["profile"], it["profile_label"], json.dumps(it["tools"], ensure_ascii=False),
                        it.get("thumbnail_url", ""), it.get("youtube_id", ""),
                    ),
                )
            conn.execute(
                "INSERT INTO sync_runs (ran_at, items_fetched, items_saved, errors_json) VALUES (?, ?, ?, ?)",
                (ran_at, fetched_raw, len(items), json.dumps(errors, ensure_ascii=False)),
            )

    def query_items(
        self,
        kind: Optional[str] = None,
        scope: Optional[str] = None,
        industry: Optional[str] = None,
        pattern: Optional[str] = None,
        profile: Optional[str] = None,
        tool: Optional[str] = None,
        search: Optional[str] = None,
        limit: int = 200,
    ) -> List[Dict[str, Any]]:
        with self._connect() as conn:
            rows = conn.execute("SELECT * FROM items ORDER BY published_at DESC LIMIT 400").fetchall()

        results: List[Dict[str, Any]] = []
        q = (search or "").strip().lower()
        for r in rows:
            item = dict(r)
            item["tools"] = json.loads(item.pop("tools_json", "[]"))
            if kind and kind != "todos" and item["kind"] != kind:
                continue
            if scope and scope != "todos" and item["scope"] != scope:
                continue
            if industry and industry != "todas" and item["industry"] != industry:
                continue
            if pattern and pattern != "todos" and item["pattern"] != pattern:
                continue
            if profile and profile != "todos" and item["profile"] != profile:
                continue
            if tool and tool != "todas" and tool not in item["tools"]:
                continue
            if q:
                hay = f"{item['title']} {item['summary']} {item['excerpt']} {item['source_name']} {' '.join(item['tools'])}".lower()
                if q not in hay:
                    continue
            results.append(item)
            if len(results) >= limit:
                break
        return results

    def get_stats(self) -> Dict[str, Any]:
        items = self.query_items(limit=400)
        with self._connect() as conn:
            last_run = conn.execute(
                "SELECT ran_at, items_fetched, items_saved, errors_json FROM sync_runs ORDER BY id DESC LIMIT 1"
            ).fetchone()
        return _build_stats_payload(
            items,
            {
                "ran_at": last_run["ran_at"],
                "items_fetched": last_run["items_fetched"],
                "items_saved": last_run["items_saved"],
                "errors": json.loads(last_run["errors_json"]),
            }
            if last_run
            else None,
        )


def _build_stats_payload(items: List[Dict[str, Any]], last_sync: Optional[Dict[str, Any]]) -> Dict[str, Any]:
    by_industry: Dict[str, Dict[str, Any]] = {}
    by_pattern: Dict[str, Dict[str, Any]] = {}
    tool_counts: Dict[str, int] = {}
    src_counts: Dict[str, int] = {}

    yt_count = 0
    peru_count = 0
    for it in items:
        if it["kind"] == "youtube":
            yt_count += 1
        if it["scope"] == "peru_latam":
            peru_count += 1

        ind = by_industry.setdefault(it["industry"], {"id": it["industry"], "label": it["industry_label"], "count": 0})
        ind["count"] += 1

        pat = by_pattern.setdefault(it["pattern"], {"id": it["pattern"], "label": it["pattern_label"], "count": 0})
        pat["count"] += 1

        for t in it.get("tools", []):
            tool_counts[t] = tool_counts.get(t, 0) + 1

        sid = it.get("source_id")
        if sid:
            src_counts[sid] = src_counts.get(sid, 0) + 1

    top_tools = sorted(
        [{"name": k, "count": v} for k, v in tool_counts.items()],
        key=lambda x: x["count"],
        reverse=True,
    )[:14]

    return {
        "total_items": len(items),
        "youtube_count": yt_count,
        "peru_latam_count": peru_count,
        "global_count": len(items) - peru_count,
        "by_industry": sorted(by_industry.values(), key=lambda x: x["count"], reverse=True),
        "by_pattern": sorted(by_pattern.values(), key=lambda x: x["count"], reverse=True),
        "top_tools": top_tools,
        "sources": [
            {
                "id": s.id,
                "name": s.name,
                "kind": s.kind,
                "scope": s.scope,
                "site_url": s.site_url,
                "item_count": src_counts.get(s.id, 0),
            }
            for s in CURATED_SOURCES
        ],
        "last_sync": last_sync,
    }
