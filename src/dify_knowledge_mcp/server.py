from __future__ import annotations

import asyncio
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from dataclasses import dataclass

import httpx
from mcp.server.fastmcp import Context, FastMCP

from dify_knowledge_mcp.config import Settings
from dify_knowledge_mcp.dify_client import DifyClient

_VALID_SEARCH_METHODS = frozenset(
    {"hybrid_search", "semantic_search", "full_text_search", "keyword_search"}
)


@dataclass
class AppContext:
    settings: Settings
    dify: DifyClient


@asynccontextmanager
async def app_lifespan(server: FastMCP) -> AsyncIterator[AppContext]:
    settings = Settings.from_env()
    http = httpx.AsyncClient(
        base_url=settings.base_url,
        headers={"Authorization": f"Bearer {settings.api_key}"},
        timeout=httpx.Timeout(connect=5.0, read=20.0, write=10.0, pool=5.0),
        limits=httpx.Limits(max_connections=10, max_keepalive_connections=5),
    )
    try:
        yield AppContext(settings=settings, dify=DifyClient(http, settings))
    finally:
        await http.aclose()


mcp = FastMCP("dify-knowledge-mcp", lifespan=app_lifespan)


@mcp.tool()
async def dify_knowledge_retrieve(
    query: str,
    dataset_id: str | None = None,
    top_k: int = 5,
    search_method: str = "hybrid_search",
    score_threshold: float | None = None,
    ctx: Context = None,
) -> str:
    """Search Dify knowledge bases for relevant document segments.

    Returns matching segments with source document info and relevance scores.
    If dataset_id is omitted, searches all configured datasets in parallel.
    """
    app: AppContext = ctx.request_context.lifespan_context

    if not query.strip():
        return "Error: query must not be empty"

    top_k = max(1, min(top_k, 20))

    if search_method not in _VALID_SEARCH_METHODS:
        return (
            f"Error: invalid search_method '{search_method}'. "
            f"Must be one of: {', '.join(sorted(_VALID_SEARCH_METHODS))}"
        )

    if score_threshold is not None and not 0.0 <= score_threshold <= 1.0:
        return "Error: score_threshold must be between 0.0 and 1.0"

    try:
        ids = app.settings.resolve_dataset_ids(dataset_id)
    except ValueError as e:
        return f"Error: {e}"

    result = await app.dify.retrieve_many(
        ids, query, top_k, search_method, score_threshold
    )

    if not result.records and not result.partial_failures:
        return f"No results found for query: {query}"

    lines: list[str] = []
    lines.append(f"## Results (query: \"{query}\", {len(result.records)} hits)\n")

    for i, rec in enumerate(result.records, 1):
        lines.append(
            f"### [{i}] Score: {rec.score:.2f} | Source: {rec.document_name}"
        )
        lines.append(f"> {rec.content}\n")
        lines.append(
            f"Dataset: {rec.dataset_id} | "
            f"Document: {rec.document_id} | "
            f"Segment: {rec.segment_id}"
        )
        if rec.keywords:
            lines.append(f"Keywords: {', '.join(rec.keywords)}")
        lines.append("\n---\n")

    if result.partial_failures:
        lines.append("⚠ Partial failures:")
        for f in result.partial_failures:
            lines.append(f"  - {f['dataset_id']}: {f['error']}")

    return "\n".join(lines)


@mcp.tool()
async def dify_knowledge_info(
    dataset_id: str | None = None,
    ctx: Context = None,
) -> str:
    """Get metadata and statistics about connected Dify knowledge bases.

    Returns dataset name, description, document count, word count, and indexing info.
    If dataset_id is omitted, returns info for all configured datasets.
    """
    app: AppContext = ctx.request_context.lifespan_context

    try:
        ids = app.settings.resolve_dataset_ids(dataset_id)
    except ValueError as e:
        return f"Error: {e}"

    lines: list[str] = []

    tasks = [app.dify.get_dataset_info(did) for did in ids]
    outcomes = await asyncio.gather(*tasks, return_exceptions=True)

    for did, outcome in zip(ids, outcomes):
        if isinstance(outcome, Exception):
            lines.append(f"## {did}\n⚠ Error: {outcome}\n---\n")
            continue

        info = outcome
        lines.append(f"## {info.get('name', did)}")
        lines.append(f"- ID: {info.get('id', did)}")
        if info.get("description"):
            lines.append(f"- Description: {info['description']}")
        lines.append(f"- Documents: {info.get('document_count', 'N/A')}")
        lines.append(f"- Word count: {info.get('word_count', 'N/A')}")
        if info.get("indexing_technique"):
            lines.append(f"- Indexing: {info['indexing_technique']}")
        if info.get("embedding_model"):
            lines.append(f"- Embedding model: {info['embedding_model']}")
        lines.append(f"- Created: {info.get('created_at', 'N/A')}")
        lines.append("\n---\n")

    return "\n".join(lines) if lines else "No datasets configured"
