from __future__ import annotations

import os
from dataclasses import dataclass, field


@dataclass(frozen=True)
class Settings:
    base_url: str
    api_key: str
    dataset_ids: list[str] = field(default_factory=list)

    @classmethod
    def from_env(cls) -> Settings:
        api_key = os.environ.get("DIFY_DATASET_API_KEY", "").strip()
        if not api_key:
            raise ValueError("DIFY_DATASET_API_KEY is required")
        if not api_key.startswith("dataset-"):
            raise ValueError(
                "DIFY_DATASET_API_KEY must start with 'dataset-'"
            )

        raw_ids = os.environ.get("DIFY_DATASET_IDS", "").strip()
        if not raw_ids:
            raise ValueError("DIFY_DATASET_IDS is required")
        dataset_ids = list(dict.fromkeys(
            sid for s in raw_ids.split(",") if (sid := s.strip())
        ))
        if not dataset_ids:
            raise ValueError(
                "DIFY_DATASET_IDS contains no valid IDs after parsing"
            )

        base_url = os.environ.get(
            "DIFY_BASE_URL", "https://api.dify.ai/v1"
        ).strip().rstrip("/") + "/"

        return cls(
            base_url=base_url,
            api_key=api_key,
            dataset_ids=dataset_ids,
        )

    def resolve_dataset_ids(self, dataset_id: str | None) -> list[str]:
        if dataset_id is None:
            return self.dataset_ids
        if dataset_id not in self.dataset_ids:
            raise ValueError(
                f"Dataset '{dataset_id}' not in configured list: "
                f"{self.dataset_ids}"
            )
        return [dataset_id]
