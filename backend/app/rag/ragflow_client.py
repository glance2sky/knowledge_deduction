from dataclasses import dataclass
import json
import os
from typing import Any
from urllib import error, request

from app.schemas import SourceChunk


@dataclass(frozen=True)
class RagflowConfig:
    base_url: str
    api_key: str
    dataset_ids: list[str]
    document_ids: list[str]
    page_size: int = 5
    top_k: int = 20
    similarity_threshold: float = 0.0
    vector_similarity_weight: float = 0.3
    keyword: bool = True
    timeout_seconds: float = 20.0

    @classmethod
    def from_env(cls) -> "RagflowConfig | None":
        if not _bool_env("RAGFLOW_ENABLED", False):
            return None

        base_url = os.getenv("RAGFLOW_BASE_URL", "").rstrip("/")
        api_key = os.getenv("RAGFLOW_API_KEY", "")
        dataset_ids = _split_env("RAGFLOW_DATASET_IDS")
        document_ids = _split_env("RAGFLOW_DOCUMENT_IDS")

        if not base_url or not api_key or not dataset_ids:
            return None

        return cls(
            base_url=base_url,
            api_key=api_key,
            dataset_ids=dataset_ids,
            document_ids=document_ids,
            page_size=_int_env("RAGFLOW_PAGE_SIZE", 5),
            top_k=_int_env("RAGFLOW_TOP_K", 20),
            similarity_threshold=_float_env("RAGFLOW_SIMILARITY_THRESHOLD", 0.0),
            vector_similarity_weight=_float_env("RAGFLOW_VECTOR_SIMILARITY_WEIGHT", 0.3),
            keyword=_bool_env("RAGFLOW_KEYWORD", True),
            timeout_seconds=_float_env("RAGFLOW_TIMEOUT_SECONDS", 20.0),
        )


class RagflowClient:
    def __init__(self, config: RagflowConfig | None = None) -> None:
        self.config = config or RagflowConfig.from_env()

    @property
    def enabled(self) -> bool:
        return self.config is not None

    def retrieve(self, query: str) -> list[SourceChunk]:
        if not self.config:
            return []

        payload: dict[str, Any] = {
            "question": query,
            "dataset_ids": self.config.dataset_ids,
            "page": 1,
            "page_size": self.config.page_size,
            "similarity_threshold": self.config.similarity_threshold,
            "vector_similarity_weight": self.config.vector_similarity_weight,
            "top_k": self.config.top_k,
            "keyword": self.config.keyword,
            "highlight": False,
        }
        if self.config.document_ids:
            payload["document_ids"] = self.config.document_ids

        try:
            response = self._post_json("/api/v1/retrieval", payload)
        except RuntimeError as exc:
            if self.config.similarity_threshold <= 0 or not _is_similarity_filter_error(exc):
                raise
            payload["similarity_threshold"] = 0.0
            response = self._post_json("/api/v1/retrieval", payload)
        data = response.get("data") or {}
        chunks = data.get("chunks", []) if isinstance(data, dict) else []
        if not isinstance(chunks, list):
            return []
        return [self._to_source_chunk(chunk) for chunk in chunks if isinstance(chunk, dict)]

    def _post_json(self, path: str, payload: dict[str, Any]) -> dict[str, Any]:
        assert self.config is not None
        body = json.dumps(payload, ensure_ascii=False).encode("utf-8")
        req = request.Request(
            url=f"{self.config.base_url}{path}",
            data=body,
            method="POST",
            headers={
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            },
        )
        try:
            with request.urlopen(req, timeout=self.config.timeout_seconds) as resp:
                raw = resp.read().decode("utf-8")
        except error.HTTPError as exc:
            detail = _read_error_body(exc)
            raise RuntimeError(f"RAGFlow retrieval request failed: HTTP {exc.code} {detail}") from exc
        except error.URLError as exc:
            raise RuntimeError(f"RAGFlow retrieval request failed: {exc}") from exc

        try:
            data = json.loads(raw)
        except json.JSONDecodeError as exc:
            raise RuntimeError("RAGFlow retrieval returned invalid JSON") from exc
        if not isinstance(data, dict):
            raise RuntimeError("RAGFlow retrieval returned an unexpected response")
        if data.get("code") not in (0, None):
            raise RuntimeError(f"RAGFlow retrieval failed: {data.get('message')}")
        return data

    @staticmethod
    def _to_source_chunk(chunk: dict[str, Any]) -> SourceChunk:
        document_name = (
            chunk.get("document_keyword")
            or chunk.get("document_name")
            or chunk.get("doc_name")
            or chunk.get("docnm_kwd")
            or "RAGFlow 检索片段"
        )
        document_id = chunk.get("document_id") or chunk.get("doc_id")
        dataset_id = chunk.get("dataset_id") or chunk.get("kb_id")
        chunk_id = chunk.get("id") or chunk.get("chunk_id") or ""
        source_parts = [str(document_name)]
        if document_id:
            source_parts.append(f"document_id={document_id}")
        if dataset_id:
            source_parts.append(f"dataset_id={dataset_id}")
        source = (
            "；".join(source_parts)
            if source_parts
            else "RAGFlow"
        )
        return SourceChunk(
            id=str(chunk_id),
            title=str(document_name),
            source=str(source),
            score=_as_float(chunk.get("similarity") or chunk.get("score")),
            content=str(chunk.get("content") or chunk.get("content_with_weight") or ""),
        )


def _split_env(name: str) -> list[str]:
    value = os.getenv(name, "")
    return [item.strip() for item in value.split(",") if item.strip()]


def _int_env(name: str, default: int) -> int:
    try:
        return int(os.getenv(name, str(default)))
    except ValueError:
        return default


def _float_env(name: str, default: float) -> float:
    try:
        return float(os.getenv(name, str(default)))
    except ValueError:
        return default


def _bool_env(name: str, default: bool) -> bool:
    value = os.getenv(name)
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


def _as_float(value: Any) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return 0.0


def _read_error_body(exc: error.HTTPError) -> str:
    try:
        raw = exc.read().decode("utf-8")
    except Exception:
        return ""
    if not raw:
        return ""
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        return raw[:500]
    if isinstance(data, dict):
        return str(data.get("message") or data)[:500]
    return str(data)[:500]


def _is_similarity_filter_error(exc: RuntimeError) -> bool:
    message = str(exc)
    return "SIMILARITY()" in message or "SIMILARITY_FACTORS()" in message
