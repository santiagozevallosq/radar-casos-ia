"""Almacenamiento en Firestore Enterprise (REST API v1, puro Python) para Radar de Casos de Uso de IA."""

import json
import os
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any, Dict, List, Optional

from collector.sources import CURATED_SOURCES

METADATA_TOKEN_URL = (
    "http://metadata.google.internal/computeMetadata/v1/instance/service-accounts/default/token"
)


def _load_firebase_config() -> Dict[str, Any]:
    cfg_path = Path(__file__).resolve().parent.parent / "firebase-applet-config.json"
    if cfg_path.exists():
        try:
            return json.loads(cfg_path.read_text(encoding="utf-8"))
        except Exception:
            return {}
    return {}


def _to_fs_value(val: Any) -> Dict[str, Any]:
    if val is None:
        return {"nullValue": None}
    if isinstance(val, bool):
        return {"booleanValue": val}
    if isinstance(val, int):
        return {"integerValue": str(val)}
    if isinstance(val, float):
        return {"doubleValue": val}
    if isinstance(val, str):
        return {"stringValue": val}
    if isinstance(val, list):
        return {"arrayValue": {"values": [_to_fs_value(v) for v in val]}}
    if isinstance(val, dict):
        return {"mapValue": {"fields": {str(k): _to_fs_value(v) for k, v in val.items()}}}
    return {"stringValue": str(val)}


def _from_fs_value(val: Dict[str, Any]) -> Any:
    if "nullValue" in val:
        return None
    if "booleanValue" in val:
        return bool(val["booleanValue"])
    if "integerValue" in val:
        return int(val["integerValue"])
    if "doubleValue" in val:
        return float(val["doubleValue"])
    if "stringValue" in val:
        return val["stringValue"]
    if "arrayValue" in val:
        return [_from_fs_value(v) for v in val["arrayValue"].get("values", [])]
    if "mapValue" in val:
        return {k: _from_fs_value(v) for k, v in val["mapValue"].get("fields", {}).items()}
    return None


def _to_fs_fields(doc: Dict[str, Any]) -> Dict[str, Any]:
    return {"fields": {k: _to_fs_value(v) for k, v in doc.items()}}


def _from_fs_doc(doc: Dict[str, Any]) -> Dict[str, Any]:
    return {k: _from_fs_value(v) for k, v in doc.get("fields", {}).items()}


class RadarFirestoreDB:
    """Backend Firestore Enterprise dedicado (`radar-ia-db`)."""

    def __init__(self, project_id: Optional[str] = None, database_id: Optional[str] = None):
        cfg = _load_firebase_config()
        self.project_id = project_id or os.environ.get("GOOGLE_CLOUD_PROJECT") or cfg.get("projectId", "")
        self.database_id = database_id or os.environ.get("FIRESTORE_DATABASE_ID") or cfg.get("firestoreDatabaseId", "radar-ia-db")
        if not self.project_id:
            raise RuntimeError("No se encontró projectId para Firestore.")
        self.base_url = (
            f"https://firestore.googleapis.com/v1/projects/{self.project_id}"
            f"/databases/{self.database_id}/documents"
        )

    def _get_access_token(self) -> str:
        token_env = os.environ.get("FIRESTORE_ACCESS_TOKEN") or os.environ.get("CLOUDSDK_AUTH_ACCESS_TOKEN")
        if token_env:
            return token_env.strip()
        req = urllib.request.Request(METADATA_TOKEN_URL, headers={"Metadata-Flavor": "Google"})
        with urllib.request.urlopen(req, timeout=4) as resp:
            return json.loads(resp.read().decode("utf-8"))["access_token"]

    def _request(self, method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        url = f"{self.base_url}{path}"
        headers = {
            "Authorization": f"Bearer {self._get_access_token()}",
            "Content-Type": "application/json",
        }
        data = json.dumps(body, ensure_ascii=False).encode("utf-8") if body is not None else None
        req = urllib.request.Request(url, data=data, headers=headers, method=method)
        try:
            with urllib.request.urlopen(req, timeout=15) as resp:
                raw = resp.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError as exc:
            detail = exc.read().decode("utf-8", errors="replace")
            raise RuntimeError(f"Firestore {method} {path} failed ({exc.code}): {detail}") from exc

    def _batch_commit(self, writes: List[Dict[str, Any]]) -> None:
        if not writes:
            return
        url = f"https://firestore.googleapis.com/v1/projects/{self.project_id}/databases/{self.database_id}/documents:commit"
        headers = {
            "Authorization": f"Bearer {self._get_access_token()}",
            "Content-Type": "application/json",
        }
        for i in range(0, len(writes), 400):
            chunk = writes[i : i + 400]
            req = urllib.request.Request(
                url,
                data=json.dumps({"writes": chunk}, ensure_ascii=False).encode("utf-8"),
                headers=headers,
                method="POST",
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                resp.read()

    def _list_collection(self, collection: str, page_size: int = 300) -> List[Dict[str, Any]]:
        docs: List[Dict[str, Any]] = []
        page_token = ""
        while True:
            qs = f"?pageSize={page_size}" + (f"&pageToken={urllib.parse.quote(page_token)}" if page_token else "")
            res = self._request("GET", f"/{collection}{qs}")
            for d in res.get("documents", []):
                docs.append(_from_fs_doc(d))
            page_token = res.get("nextPageToken", "")
            if not page_token or len(docs) >= 400:
                break
        return docs

    def save_items(self, items: List[Dict[str, Any]], ran_at: str, errors: List[str], fetched_raw: int) -> None:
        doc_prefix = f"projects/{self.project_id}/databases/{self.database_id}/documents"
        writes: List[Dict[str, Any]] = []

        for it in items:
            payload = {
                "uid": it["uid"],
                "title": it["title"][:300],
                "summary": it["summary"][:400],
                "excerpt": it["excerpt"][:900],
                "url": it["url"][:2048],
                "published_at": it["published_at"],
                "source_id": it["source_id"],
                "source_name": it["source_name"][:120],
                "kind": it["kind"],
                "scope": it["scope"],
                "language": it["language"],
                "industry": it["industry"],
                "industry_label": it["industry_label"][:100],
                "pattern": it["pattern"],
                "pattern_label": it["pattern_label"][:100],
                "profile": it["profile"],
                "profile_label": it["profile_label"][:100],
                "tools": list(it.get("tools", [])[:8]),
                "thumbnail_url": it.get("thumbnail_url", "")[:1024],
                "youtube_id": it.get("youtube_id", "")[:32],
            }
            writes.append({
                "update": {
                    "name": f"{doc_prefix}/items/{it['uid']}",
                    **_to_fs_fields(payload),
                }
            })

        writes.append({
            "update": {
                "name": f"{doc_prefix}/sync_runs/latest",
                **_to_fs_fields({
                    "ran_at": ran_at,
                    "items_fetched": int(fetched_raw),
                    "items_saved": int(len(items)),
                    "errors": list(errors[:50]),
                }),
            }
        })
        self._batch_commit(writes)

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
        rows = self._list_collection("items")
        q = (search or "").strip().lower()
        results: List[Dict[str, Any]] = []
        for item in rows:
            if "uid" not in item:
                continue
            item.setdefault("tools", [])
            if kind and kind != "todos" and item.get("kind") != kind:
                continue
            if scope and scope != "todos" and item.get("scope") != scope:
                continue
            if industry and industry != "todas" and item.get("industry") != industry:
                continue
            if pattern and pattern != "todos" and item.get("pattern") != pattern:
                continue
            if profile and profile != "todos" and item.get("profile") != profile:
                continue
            if tool and tool != "todas" and tool not in item.get("tools", []):
                continue
            if q:
                hay = f"{item.get('title','')} {item.get('summary','')} {item.get('excerpt','')} {item.get('source_name','')} {' '.join(item.get('tools',[]))}".lower()
                if q not in hay:
                    continue
            results.append(item)

        results.sort(key=lambda x: x.get("published_at", ""), reverse=True)
        return results[:limit]

    def get_stats(self) -> Dict[str, Any]:
        items = self.query_items(limit=400)
        last_sync = None
        try:
            doc = self._request("GET", "/sync_runs/latest")
            parsed = _from_fs_doc(doc)
            if parsed.get("ran_at"):
                last_sync = parsed
        except Exception:
            last_sync = None

        by_industry: Dict[str, Dict[str, Any]] = {}
        by_pattern: Dict[str, Dict[str, Any]] = {}
        tool_counts: Dict[str, int] = {}
        src_counts: Dict[str, int] = {}

        yt_count = 0
        peru_count = 0
        for it in items:
            if it.get("kind") == "youtube":
                yt_count += 1
            if it.get("scope") == "peru_latam":
                peru_count += 1

            ind_id = it.get("industry", "negocios_operaciones")
            ind = by_industry.setdefault(ind_id, {"id": ind_id, "label": it.get("industry_label", ind_id), "count": 0})
            ind["count"] += 1

            pat_id = it.get("pattern", "copilotos_asistentes")
            pat = by_pattern.setdefault(pat_id, {"id": pat_id, "label": it.get("pattern_label", pat_id), "count": 0})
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
