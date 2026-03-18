# dify-knowledge-mcp

MCP Server for Dify knowledge base retrieval. Connects Dify Cloud knowledge bases to Claude Code via stdio transport.

## Installation

```bash
uvx --from git+https://github.com/<your-user>/dify-knowledge-mcp dify-knowledge-mcp
```

## Configuration

### Environment Variables

| Variable | Required | Default | Description |
|---|---|---|---|
| `DIFY_BASE_URL` | No | `https://api.dify.ai/v1` | Dify API base URL |
| `DIFY_DATASET_API_KEY` | Yes | - | Dify dataset API key (starts with `dataset-`) |
| `DIFY_DATASET_IDS` | Yes | - | Comma-separated dataset IDs |

### Claude Code Integration

Add to your MCP settings (`claude mcp add`):

```json
{
  "command": "uvx",
  "args": [
    "--from",
    "git+https://github.com/<your-user>/dify-knowledge-mcp",
    "dify-knowledge-mcp"
  ],
  "env": {
    "DIFY_BASE_URL": "https://api.dify.ai/v1",
    "DIFY_DATASET_API_KEY": "dataset-xxxxx",
    "DIFY_DATASET_IDS": "id1,id2,id3"
  },
  "type": "stdio"
}
```

## Tools

### `dify_knowledge_retrieve`
Search knowledge bases for relevant document segments.

Parameters:
- `query` (string, required): Search query
- `dataset_id` (string, optional): Specific dataset ID. Omit to search all configured datasets
- `top_k` (integer, optional, default=5): Number of results (1-20)
- `search_method` (string, optional, default="hybrid_search"): One of hybrid_search, semantic_search, full_text_search, keyword_search
- `score_threshold` (float, optional): Minimum relevance score (0.0-1.0)

### `dify_knowledge_info`
Get metadata about connected knowledge bases.

Parameters:
- `dataset_id` (string, optional): Specific dataset ID. Omit to get info for all configured datasets
