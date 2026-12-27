"""In-memory Azure AI Search and Qdrant transports for offline tests and evals."""

from __future__ import annotations

import json
import re
from typing import Any

from azure_ai_search_rag_adapter.errors import BackendRequestError
from azure_ai_search_rag_adapter.schema import VECTOR_FIELD
from azure_ai_search_rag_adapter.scoring import (
    bm25_scores,
    cosine_similarity,
    rank_ids,
    reciprocal_rank_fusion,
)

ODATA_EQ = re.compile(r"(\w+) eq '((?:[^']|'')*)'")


def _parse_odata_filter(expression: str | None) -> dict[str, str]:
    if not expression:
        return {}
    parsed: dict[str, str] = {}
    for field, raw in ODATA_EQ.findall(expression):
        parsed[field] = raw.replace("''", "'")
    return parsed


def _matches(document: dict[str, Any], filters: dict[str, str]) -> bool:
    return all(str(document.get(field, "")) == value for field, value in filters.items())


class AzureSearchMemoryTransport:
    """Faithful Azure REST fake: indexes, uploads, OData filters, hybrid RRF."""

    def __init__(self) -> None:
        self.indexes: dict[str, dict[str, Any]] = {}
        self.documents: dict[str, dict[str, dict[str, Any]]] = {}
        self.last_search_payload: dict[str, Any] | None = None
        self.last_search_params: dict[str, str] | None = None

    def request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        if path == "/servicestats" and method == "GET":
            return {"counters": {"index_count": len(self.indexes)}}
        if path.startswith("/indexes/") and path.endswith("/docs/search") and method == "POST":
            index_name = path.split("/")[2]
            return self._search(index_name, json or {}, params or {})
        if path.startswith("/indexes/") and path.endswith("/docs/index") and method == "POST":
            index_name = path.split("/")[2]
            return self._index_docs(index_name, json or {})
        if path.startswith("/indexes/") and method == "PUT":
            index_name = path.split("/")[2]
            self.indexes[index_name] = json or {}
            self.documents.setdefault(index_name, {})
            return self.indexes[index_name]
        if path.startswith("/indexes/") and method == "GET" and path.count("/") == 2:
            index_name = path.split("/")[2]
            if index_name not in self.indexes:
                raise BackendRequestError("index not found")
            return self.indexes[index_name]
        raise BackendRequestError(f"unsupported Azure fake route {method} {path}")

    def _index_docs(self, index_name: str, payload: dict[str, Any]) -> dict[str, Any]:
        store = self.documents.setdefault(index_name, {})
        results: list[dict[str, Any]] = []
        for item in payload.get("value", []):
            action = item.get("@search.action", "upload")
            doc_id = str(item.get("id", ""))
            if action == "delete":
                store.pop(doc_id, None)
                results.append({"key": doc_id, "status": True})
                continue
            store[doc_id] = dict(item)
            results.append({"key": doc_id, "status": True})
        return {"value": results}

    def _search(
        self,
        index_name: str,
        payload: dict[str, Any],
        params: dict[str, str],
    ) -> dict[str, Any]:
        self.last_search_payload = payload
        self.last_search_params = params
        store = self.documents.get(index_name, {})
        filters = _parse_odata_filter(payload.get("filter"))
        if "tenant_id" not in filters:
            raise BackendRequestError("tenant_id filter is required")
        candidates = [doc for doc in store.values() if _matches(doc, filters)]
        top = int(payload.get("top") or 5)
        text = str(payload.get("search") or "")
        vector_queries = payload.get("vectorQueries") or []
        ranked_lists: list[list[str]] = []
        score_maps: dict[str, dict[str, float]] = {}

        if text and text != "*":
            bm25 = bm25_scores(
                text, [(str(doc["id"]), str(doc.get("content", ""))) for doc in candidates]
            )
            ranked_lists.append(rank_ids(bm25, limit=max(top * 4, 20)))
            score_maps["bm25"] = bm25
        if vector_queries:
            vector = list(vector_queries[0].get("vector") or [])
            cosine = {
                str(doc["id"]): cosine_similarity(vector, list(doc.get(VECTOR_FIELD) or []))
                for doc in candidates
                if doc.get(VECTOR_FIELD)
            }
            ranked_lists.append(rank_ids(cosine, limit=max(top * 4, 20)))
            score_maps["vector"] = cosine

        if len(ranked_lists) >= 2:
            fused = reciprocal_rank_fusion(ranked_lists)
            ordered = rank_ids(fused, limit=top)
            scores = fused
        elif len(ranked_lists) == 1:
            scores = next(iter(score_maps.values()))
            ordered = rank_ids(scores, limit=top)
        else:
            ordered = [str(doc["id"]) for doc in candidates[:top]]
            scores = {doc_id: 0.0 for doc_id in ordered}

        by_id = {str(doc["id"]): doc for doc in candidates}
        hits = []
        for doc_id in ordered:
            document = by_id[doc_id]
            hit = {
                "@search.score": scores.get(doc_id, 0.0),
                "id": document["id"],
                "content": document.get("content", ""),
                "tenant_id": document.get("tenant_id", ""),
                "collection": document.get("collection", ""),
                "source_id": document.get("source_id", ""),
                "metadata_json": document.get("metadata_json", "{}"),
            }
            hits.append(hit)
        return {"value": hits}


class QdrantMemoryTransport:
    """Faithful Qdrant REST fake with tenant payload filters and hybrid RRF."""

    def __init__(self) -> None:
        self.collections: dict[str, dict[str, Any]] = {}
        self.points: dict[str, dict[str, dict[str, Any]]] = {}
        self.last_search_payload: dict[str, Any] | None = None

    def request(
        self,
        method: str,
        path: str,
        *,
        json: dict[str, Any] | None = None,
        params: dict[str, str] | None = None,
    ) -> dict[str, Any]:
        parts = [part for part in path.split("/") if part]
        if path == "/healthz" and method == "GET":
            return {"status": "ok"}
        if len(parts) == 2 and parts[0] == "collections" and method == "PUT":
            name = parts[1]
            self.collections[name] = json or {}
            self.points.setdefault(name, {})
            return {"result": True, "status": "ok"}
        if len(parts) == 2 and parts[0] == "collections" and method == "GET":
            name = parts[1]
            if name not in self.collections:
                raise BackendRequestError("collection not found")
            return {"result": self.collections[name], "status": "ok"}
        if (
            len(parts) == 3
            and parts[0] == "collections"
            and parts[2] == "points"
            and method == "PUT"
        ):
            return self._upsert(parts[1], json or {})
        if (
            len(parts) == 4
            and parts[0] == "collections"
            and parts[2] == "points"
            and parts[3] == "delete"
            and method == "POST"
        ):
            return self._delete(parts[1], json or {})
        if (
            len(parts) == 4
            and parts[0] == "collections"
            and parts[2] == "points"
            and parts[3] == "scroll"
            and method == "POST"
        ):
            return self._scroll(parts[1], json or {})
        if (
            len(parts) == 4
            and parts[0] == "collections"
            and parts[2] == "points"
            and parts[3] == "search"
            and method == "POST"
        ):
            return self._search(parts[1], json or {})
        raise BackendRequestError(f"unsupported Qdrant fake route {method} {path}")

    def _tenant_from_filter(self, payload: dict[str, Any]) -> dict[str, str]:
        filters: dict[str, str] = {}
        must = payload.get("filter", {}).get("must", [])
        for clause in must:
            key = clause.get("key")
            match = clause.get("match", {})
            if key and "value" in match:
                filters[str(key)] = str(match["value"])
        if "tenant_id" not in filters:
            raise BackendRequestError("tenant_id filter is required")
        return filters

    def _upsert(self, collection: str, payload: dict[str, Any]) -> dict[str, Any]:
        store = self.points.setdefault(collection, {})
        for point in payload.get("points", []):
            store[str(point["id"])] = dict(point)
        return {"result": {"status": "completed"}, "status": "ok"}

    def _delete(self, collection: str, payload: dict[str, Any]) -> dict[str, Any]:
        store = self.points.setdefault(collection, {})
        filters = self._tenant_from_filter(payload)
        ids = {str(item) for item in payload.get("points", [])}
        removed = 0
        for point_id in list(store):
            point = store[point_id]
            tenant_payload = point.get("payload") or {}
            if point_id in ids and _matches(tenant_payload, filters):
                store.pop(point_id, None)
                removed += 1
        return {"result": {"status": "completed", "removed": removed}, "status": "ok"}

    def _scroll(self, collection: str, payload: dict[str, Any]) -> dict[str, Any]:
        filters = self._tenant_from_filter(payload)
        store = self.points.get(collection, {})
        points = []
        for point in store.values():
            tenant_payload = point.get("payload") or {}
            if _matches(tenant_payload, filters):
                points.append(point)
        return {"result": {"points": points}, "status": "ok"}

    def _search(self, collection: str, payload: dict[str, Any]) -> dict[str, Any]:
        self.last_search_payload = payload
        filters = self._tenant_from_filter(payload)
        store = self.points.get(collection, {})
        candidates = []
        for point in store.values():
            tenant_payload = point.get("payload") or {}
            if _matches(tenant_payload, filters):
                candidates.append(point)
        limit = int(payload.get("limit") or 5)
        mode = str(payload.get("mode") or "vector")
        text = str(payload.get("query_text") or "")
        vector = list(payload.get("vector") or [])
        ranked_lists: list[list[str]] = []
        scores: dict[str, float] = {}
        if mode in {"bm25", "hybrid"} and text:
            bm25 = bm25_scores(
                text,
                [
                    (str(point["id"]), str((point.get("payload") or {}).get("content", "")))
                    for point in candidates
                ],
            )
            ranked_lists.append(rank_ids(bm25, limit=max(limit * 4, 20)))
            scores = bm25
        if mode in {"vector", "hybrid"} and vector:
            cosine = {
                str(point["id"]): cosine_similarity(vector, list(point.get("vector") or []))
                for point in candidates
            }
            ranked_lists.append(rank_ids(cosine, limit=max(limit * 4, 20)))
            if mode == "vector":
                scores = cosine
        if mode == "hybrid" and len(ranked_lists) >= 2:
            scores = reciprocal_rank_fusion(ranked_lists)
        ordered = (
            rank_ids(scores, limit=limit) if scores else [str(p["id"]) for p in candidates[:limit]]
        )
        by_id = {str(point["id"]): point for point in candidates}
        hits = []
        for point_id in ordered:
            point = by_id[point_id]
            hits.append(
                {
                    "id": point["id"],
                    "score": scores.get(point_id, 0.0),
                    "payload": point.get("payload") or {},
                    "vector": point.get("vector") or [],
                }
            )
        return {"result": hits, "status": "ok"}


def dumps_metadata(metadata: dict[str, Any]) -> str:
    return json.dumps(metadata, sort_keys=True, separators=(",", ":"))
