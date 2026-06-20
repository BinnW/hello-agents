"""
graph_stores.py — Neo4j graph store integration.
"""

from __future__ import annotations

import base64
import json
import re
import urllib.error
import urllib.request
from typing import Any, Dict, List, Optional

from hello_agents.memory.schema import MemoryItem

_TOKEN_RE = re.compile(r"[\w\u4e00-\u9fff]+", re.UNICODE)


class Neo4jGraphStore:
    """Neo4j transactional HTTP client using the Python standard library."""

    def __init__(
        self,
        uri: str = "bolt://localhost:7687",
        username: str = "neo4j",
        password: str = "password123",
        database: str = "neo4j",
        http_url: str = "",
        timeout: float = 5.0,
    ) -> None:
        self.uri = uri
        self.username = username
        self.password = password
        self.database = database
        self.http_url = (http_url or self._derive_http_url(uri)).rstrip("/")
        self.timeout = timeout

    def health_check(self) -> bool:
        try:
            data = self.run("RETURN 1 AS ok")
            return bool(data)
        except Exception:
            return False

    def ensure_schema(self) -> None:
        statements = [
            "CREATE CONSTRAINT memory_id IF NOT EXISTS FOR (m:Memory) REQUIRE m.id IS UNIQUE",
            "CREATE CONSTRAINT concept_name IF NOT EXISTS FOR (c:Concept) REQUIRE c.name IS UNIQUE",
            "CREATE CONSTRAINT session_id IF NOT EXISTS FOR (s:Session) REQUIRE s.id IS UNIQUE",
        ]
        for statement in statements:
            self.run(statement)

    def upsert_memory(
        self,
        item: MemoryItem,
        concepts: Optional[List[str]] = None,
        related_ids: Optional[List[str]] = None,
    ) -> None:
        self.ensure_schema()
        concepts = concepts if concepts is not None else self.extract_concepts(item)
        related_ids = related_ids or []
        self.run(
            """
            MERGE (m:Memory {id: $id})
            SET m.type = $type,
                m.session_id = $session_id,
                m.content = $content,
                m.importance = $importance,
                m.created_at = $created_at,
                m.updated_at = $updated_at
            MERGE (s:Session {id: $session_id})
            MERGE (m)-[:IN_SESSION]->(s)
            """,
            self._item_params(item),
        )
        for concept in concepts:
            self.run(
                """
                MATCH (m:Memory {id: $id})
                MERGE (c:Concept {name: $concept})
                MERGE (m)-[:MENTIONS]->(c)
                """,
                {"id": item.id, "concept": concept},
            )
        for related_id in related_ids:
            self.run(
                """
                MATCH (m:Memory {id: $id})
                MATCH (other:Memory {id: $related_id})
                MERGE (m)-[:RELATED_TO]->(other)
                """,
                {"id": item.id, "related_id": related_id},
            )

    def search_related(self, concept: str, limit: int = 5, session_id: Optional[str] = None) -> List[Dict[str, Any]]:
        params: Dict[str, Any] = {"concept": concept.lower(), "limit": limit, "session_id": session_id}
        session_clause = "AND m.session_id = $session_id" if session_id else ""
        return self.run(
            f"""
            MATCH (m:Memory)-[:MENTIONS]->(c:Concept)
            WHERE toLower(c.name) CONTAINS $concept {session_clause}
            RETURN m.id AS id,
                   m.type AS type,
                   m.session_id AS session_id,
                   m.content AS content,
                   m.importance AS importance,
                   m.created_at AS created_at,
                   m.updated_at AS updated_at,
                   collect(c.name) AS concepts
            LIMIT $limit
            """,
            params,
        )

    def delete_memory(self, memory_id: str) -> bool:
        rows = self.run(
            """
            MATCH (m:Memory {id: $id})
            WITH count(m) AS count
            MATCH (m2:Memory {id: $id})
            DETACH DELETE m2
            RETURN count AS deleted
            """,
            {"id": memory_id},
        )
        return bool(rows and rows[0].get("deleted", 0) > 0)

    def run(self, statement: str, parameters: Optional[Dict[str, Any]] = None) -> List[Dict[str, Any]]:
        body = {
            "statements": [
                {
                    "statement": statement,
                    "parameters": parameters or {},
                    "resultDataContents": ["row"],
                }
            ]
        }
        data = self._request(body)
        errors = data.get("errors") or []
        if errors:
            message = errors[0].get("message", "unknown Neo4j error")
            raise RuntimeError(f"Neo4j 查询失败 [{self.http_url}]: {message}")
        results = data.get("results") or []
        if not results:
            return []
        columns = results[0].get("columns") or []
        rows = []
        for item in results[0].get("data") or []:
            values = item.get("row") or []
            rows.append(dict(zip(columns, values)))
        return rows

    def extract_concepts(self, item: MemoryItem) -> List[str]:
        metadata = item.metadata or {}
        concepts = metadata.get("concepts")
        if isinstance(concepts, str):
            return [concepts.lower()]
        if isinstance(concepts, list):
            return [str(concept).lower() for concept in concepts]
        concept = metadata.get("concept")
        if concept:
            return [str(concept).lower()]
        tokens = [token.lower() for token in _TOKEN_RE.findall(item.content)]
        seen = []
        for token in tokens:
            if len(token) < 2 or token in seen:
                continue
            seen.append(token)
            if len(seen) >= 5:
                break
        return seen

    def _request(self, body: Dict[str, Any]) -> Dict[str, Any]:
        auth = base64.b64encode(f"{self.username}:{self.password}".encode("utf-8")).decode("ascii")
        req = urllib.request.Request(
            f"{self.http_url}/db/{self.database}/tx/commit",
            data=json.dumps(body).encode("utf-8"),
            headers={
                "Content-Type": "application/json",
                "Authorization": f"Basic {auth}",
            },
            method="POST",
        )
        try:
            with urllib.request.urlopen(req, timeout=self.timeout) as response:
                raw = response.read().decode("utf-8")
                return json.loads(raw) if raw else {}
        except urllib.error.URLError as exc:
            raise RuntimeError(f"Neo4j 请求失败 [{self.http_url}]: {exc}") from exc

    def _derive_http_url(self, uri: str) -> str:
        if uri.startswith("bolt://"):
            host = uri[len("bolt://"):].split(":")[0]
            return f"http://{host}:7474"
        return uri

    def _item_params(self, item: MemoryItem) -> Dict[str, Any]:
        return {
            "id": item.id,
            "type": item.type.value,
            "session_id": item.session_id,
            "content": item.content,
            "importance": item.importance,
            "created_at": item.created_at,
            "updated_at": item.updated_at,
        }
