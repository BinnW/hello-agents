"""
vector_stores.py — Qdrant vector store integration.
"""

from __future__ import annotations

import json
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from hello_agents.memory.schema import MemoryItem, MemoryType


class QdrantVectorStore:
    """Minimal Qdrant REST client using only the Python standard library."""

    def __init__(
        self,
        url: str = "http://localhost:6333",
        api_key: str = "",
        collection: str = "ha_mem",
        vector_size: int = 64,
        timeout: float = 5.0,
    ) -> None:
        self.url = url.rstrip("/")
        self.api_key = api_key
        self.collection = collection
        self.vector_size = vector_size
        self.timeout = timeout

    def health_check(self) -> bool:
        try:
            self._request("GET", "/collections")
            return True
        except Exception:
            return False

    def ensure_collection(self, collection: Optional[str] = None, vector_size: Optional[int] = None) -> None:
        collection = collection or self.collection
        vector_size = vector_size or self.vector_size
        if self.collection_exists(collection):
            return
        self._request(
            "PUT",
            f"/collections/{collection}",
            {
                "vectors": {
                    "size": vector_size,
                    "distance": "Cosine",
                }
            },
        )

    def collection_exists(self, collection: Optional[str] = None) -> bool:
        collection = collection or self.collection
        try:
            self._request("GET", f"/collections/{collection}")
            return True
        except urllib.error.HTTPError as exc:
            if exc.code == 404:
                return False
            raise

    def delete_collection(self, collection: Optional[str] = None) -> bool:
        collection = collection or self.collection
        if not self.collection_exists(collection):
            return False
        self._request("DELETE", f"/collections/{collection}")
        return True

    def upsert(self, item: MemoryItem, vector: List[float], collection: Optional[str] = None) -> None:
        collection = collection or self.collection
        self.ensure_collection(collection, len(vector))
        payload = self._item_to_payload(item)
        self._request(
            "PUT",
            f"/collections/{collection}/points?wait=true",
            {"points": [{"id": item.id, "vector": vector, "payload": payload}]},
        )

    def search(
        self,
        vector: List[float],
        collection: Optional[str] = None,
        top_k: int = 5,
        session_id: Optional[str] = None,
    ) -> List[Dict[str, Any]]:
        collection = collection or self.collection
        self.ensure_collection(collection, len(vector))
        body: Dict[str, Any] = {"vector": vector, "limit": top_k, "with_payload": True}
        if session_id:
            body["filter"] = {
                "must": [{"key": "session_id", "match": {"value": session_id}}],
            }
        data = self._request("POST", f"/collections/{collection}/points/search", body)
        return data.get("result", [])

    def delete(self, memory_id: str, collection: Optional[str] = None) -> bool:
        collection = collection or self.collection
        if not self.collection_exists(collection):
            return False
        self._request(
            "POST",
            f"/collections/{collection}/points/delete?wait=true",
            {"points": [memory_id]},
        )
        return True

    def _request(self, method: str, path: str, body: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        data = None if body is None else json.dumps(body).encode("utf-8")
        headers = {"Content-Type": "application/json"}
        if self.api_key:
            headers["api-key"] = self.api_key
        req = urllib.request.Request(
            f"{self.url}{path}",
            data=data,
            headers=headers,
            method=method,
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.HTTPError:
            raise
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Qdrant 请求失败 [{self.url}{path}]: {exc}") from exc

    def _item_to_payload(self, item: MemoryItem) -> Dict[str, Any]:
        return {
            "id": item.id,
            "type": item.type.value,
            "content": item.content,
            "session_id": item.session_id,
            "importance": item.importance,
            "metadata": item.metadata,
            "created_at": item.created_at,
            "updated_at": item.updated_at,
            "ttl_seconds": item.ttl_seconds,
        }


def qdrant_payload_to_item(payload: Dict[str, Any]) -> MemoryItem:
    """Rebuild a MemoryItem from Qdrant payload."""

    return MemoryItem(
        id=payload.get("id", ""),
        type=MemoryType(payload.get("type", MemoryType.SEMANTIC.value)),
        content=payload.get("content", ""),
        session_id=payload.get("session_id", "default"),
        importance=payload.get("importance", 0.5),
        metadata=payload.get("metadata") or {},
        created_at=payload.get("created_at", 0.0),
        updated_at=payload.get("updated_at", 0.0),
        ttl_seconds=payload.get("ttl_seconds"),
    )
