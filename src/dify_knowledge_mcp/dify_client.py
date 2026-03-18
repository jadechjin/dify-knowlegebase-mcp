from __future__ import annotations

import asyncio
from dataclasses import dataclass, field
from typing import Any

import httpx

from dify_knowledge_mcp.config import Settings

_MAX_RETRIES = 3
_BACKOFF_BASE = 1.0


@dataclass
class RetrievalRecord:
    content: str
    segment_id: str
    keywords: list[str]
    word_count: int
    document_id: str
    document_name: str
    data_source_type: str
    score: float
    dataset_id: str


@dataclass
class RetrievalResult:
    records: list[RetrievalRecord] = field(default_factory=list)
    partial_failures: list[dict[str, str]] = field(default_factory=list)


class DifyClient:
    def __init__(self, http: httpx.AsyncClient, settings: Settings) -> None:
        self._http = http
        self._settings = settings

    async def _request_with_retry(
        self, method: str, path: str, **kwargs: Any
    ) -> httpx.Response:
        last_exc: Exception | None = None
        for attempt in range(_MAX_RETRIES):
            resp = await self._http.request(method, path, **kwargs)
            if resp.status_code != 429:
                return resp
            raw_retry = resp.headers.get("Retry-After")
            try:
                wait = float(raw_retry) if raw_retry else _BACKOFF_BASE * 2**attempt
            except (ValueError, TypeError):
                wait = _BACKOFF_BASE * 2**attempt
            last_exc = httpx.HTTPStatusError(
                f"429 Too Many Requests", request=resp.request, response=resp
            )
            await asyncio.sleep(wait)
        raise last_exc  # type: ignore[misc]

    async def retrieve(
        self,
        dataset_id: str,
        query: str,
        top_k: int = 5,
        search_method: str = "hybrid_search",
        score_threshold: float | None = None,
    ) -> list[RetrievalRecord]:
        body: dict[str, Any] = {
            "query": query,
            "retrieval_model": {
                "search_method": search_method,
                "reranking_enable": False,
                "top_k": top_k,
                "score_threshold_enabled": score_threshold is not None,
            },
        }
        if score_threshold is not None:
            body["retrieval_model"]["score_threshold"] = score_threshold

        resp = await self._request_with_retry(
            "POST", f"datasets/{dataset_id}/retrieve", json=body
        )
        resp.raise_for_status()
        data = resp.json()

        return [
            RetrievalRecord(
                content=r["segment"]["content"],
                segment_id=r["segment"]["id"],
                keywords=r["segment"].get("keywords", []),
                word_count=r["segment"].get("word_count", 0),
                document_id=r["segment"]["document"]["id"],
                document_name=r["segment"]["document"]["name"],
                data_source_type=r["segment"]["document"].get("data_source_type", ""),
                score=r.get("score", 0.0),
                dataset_id=dataset_id,
            )
            for r in data.get("records", [])
        ]

    async def retrieve_many(
        self,
        dataset_ids: list[str],
        query: str,
        top_k: int = 5,
        search_method: str = "hybrid_search",
        score_threshold: float | None = None,
    ) -> RetrievalResult:
        tasks = [
            self.retrieve(did, query, top_k, search_method, score_threshold)
            for did in dataset_ids
        ]
        outcomes = await asyncio.gather(*tasks, return_exceptions=True)

        all_records: list[RetrievalRecord] = []
        failures: list[dict[str, str]] = []
        for did, outcome in zip(dataset_ids, outcomes):
            if isinstance(outcome, Exception):
                failures.append({"dataset_id": did, "error": str(outcome)})
            else:
                all_records.extend(outcome)

        all_records.sort(key=lambda r: r.score, reverse=True)
        return RetrievalResult(
            records=all_records[:top_k],
            partial_failures=failures,
        )

    async def get_dataset_info(
        self, dataset_id: str
    ) -> dict[str, Any]:
        resp = await self._request_with_retry(
            "GET", f"datasets/{dataset_id}"
        )
        resp.raise_for_status()
        return resp.json()
