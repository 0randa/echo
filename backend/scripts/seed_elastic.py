"""Seed Elasticsearch development indices with synthetic demo thoughts and advice.

Usage:
    python -m scripts.seed_elastic              # Seed if empty
    python -m scripts.seed_elastic --dry-run    # Preview plan without loading MiniLM or connecting
    python -m scripts.seed_elastic --force      # Delete and recreate demo indices
"""

import argparse
import sys
import uuid
from collections import Counter
from collections.abc import Iterator
from datetime import date, timedelta
from typing import Any

from elasticsearch import Elasticsearch
from elasticsearch.helpers import bulk

from config import config
from services.elastic import RESOLUTIONS_INDEX_MAPPING, THOUGHTS_INDEX_MAPPING

from .seed_data import RESOLUTIONS, THOUGHTS_BY_THEME

_WEEK_WEIGHTS = [45, 20, 15, 10, 10]  # Spread across 5 weeks, weighted toward current week


def _iso_week(weeks_ago: int) -> str:
    iso = (date.today() - timedelta(weeks=weeks_ago)).isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


def _distribute_weeks(total: int) -> list[tuple[int, int]]:
    weight_sum = sum(_WEEK_WEIGHTS)
    plan: list[tuple[int, int]] = []
    allocated = 0
    for idx, weight in enumerate(_WEEK_WEIGHTS):
        count = (total - allocated) if idx == len(_WEEK_WEIGHTS) - 1 else round(total * weight / weight_sum)
        if count > 0:
            plan.append((idx, count))
            allocated += count
    return plan


def _embed_text(text: str) -> list[float]:
    from services.embeddings import _get_model

    return _get_model().encode(text, normalize_embeddings=True).tolist()


def _seed_entries() -> Iterator[tuple[str, str, str | None, int]]:
    """Assign weeks per theme once for both preview and indexing."""
    for theme, texts in THOUGHTS_BY_THEME.items():
        advice = RESOLUTIONS.get(theme, {})
        weeks = (
            week
            for week, count in _distribute_weeks(len(texts))
            for _ in range(count)
        )
        for idx, text in enumerate(texts):
            yield theme, text, advice.get(idx), next(weeks)


def _build_actions() -> tuple[list[dict[str, Any]], int, int]:
    actions: list[dict[str, Any]] = []
    thoughts_total = 0
    resolutions_total = 0

    for theme, text, advice, weeks_ago in _seed_entries():
        message_id = str(uuid.uuid4())
        week = _iso_week(weeks_ago)

        actions.append(
            {
                "_index": config.ELASTIC_THOUGHTS_INDEX,
                "_id": message_id,
                "_source": {
                    "message_id": message_id,
                    "humanised_text": text,
                    "theme_category": theme,
                    "sentiment_vector": _embed_text(text),
                    "timestamp_week": week,
                    "has_resolution": advice is not None,
                },
            }
        )
        thoughts_total += 1

        if advice is not None:
            submitted_day = (date.today() - timedelta(weeks=weeks_ago)).isoformat()
            actions.append(
                {
                    "_index": config.ELASTIC_RESOLUTIONS_INDEX,
                    "_id": message_id,
                    "_source": {
                        "message_id": message_id,
                        "anonymised_text": advice,
                        "submitted_at": submitted_day,
                    },
                }
            )
            resolutions_total += 1

    return actions, thoughts_total, resolutions_total


def dry_run() -> None:
    weekly: Counter[int] = Counter()
    total_resolutions = 0
    for _, _, advice, weeks_ago in _seed_entries():
        weekly[weeks_ago] += 1
        total_resolutions += advice is not None
    total_thoughts = sum(weekly.values())
    print("[DRY RUN] Echo synthetic seed preview")
    print(f"  Themes:      {len(THOUGHTS_BY_THEME)}")
    print(f"  Thoughts:    {total_thoughts}")
    print(f"  Resolutions: {total_resolutions}")
    print(f"  Indices:     {config.ELASTIC_THOUGHTS_INDEX}, {config.ELASTIC_RESOLUTIONS_INDEX}")
    print("  Weekly distribution:")
    for weeks_ago, count in sorted(weekly.items()):
        suffix = " (current week)" if weeks_ago == 0 else ""
        print(f"    {_iso_week(weeks_ago)}: {count} thoughts{suffix}")


def _connect() -> Elasticsearch | None:
    if config.use_elastic_cloud:
        try:
            client = Elasticsearch(
                cloud_id=config.ELASTIC_CLOUD_ID,
                api_key=config.ELASTIC_API_KEY,
                request_timeout=30,
            )
            client.info()
            return client
        except Exception as exc:
            print(f"Elastic Cloud connection failed ({exc}); trying ELASTIC_HOST...")

    try:
        kwargs: dict[str, Any] = {"hosts": [config.ELASTIC_HOST], "request_timeout": 30}
        if config.ELASTIC_API_KEY:
            kwargs["api_key"] = config.ELASTIC_API_KEY
        client = Elasticsearch(**kwargs)
        client.info()
        return client
    except Exception as exc:
        print(f"ERROR: Could not connect to Elasticsearch at {config.ELASTIC_HOST}: {exc}", file=sys.stderr)
        return None


def seed(client: Elasticsearch, *, force: bool) -> None:
    for index_name, mapping in (
        (config.ELASTIC_THOUGHTS_INDEX, THOUGHTS_INDEX_MAPPING),
        (config.ELASTIC_RESOLUTIONS_INDEX, RESOLUTIONS_INDEX_MAPPING),
    ):
        if client.indices.exists(index=index_name) and force:
            client.indices.delete(index=index_name)
            print(f"Deleted index: {index_name}")
        if not client.indices.exists(index=index_name):
            client.indices.create(index=index_name, body=mapping)
            print(f"Created index: {index_name}")

    if not force:
        existing = int(client.count(index=config.ELASTIC_THOUGHTS_INDEX).get("count", 0))
        if existing > 0:
            print(f"Index '{config.ELASTIC_THOUGHTS_INDEX}' already has {existing} entries; skipping.")
            return

    actions, thought_count, resolution_count = _build_actions()
    indexed, errors = bulk(
        client.options(request_timeout=60), actions, chunk_size=100, raise_on_error=False
    )
    client.indices.refresh(index=config.ELASTIC_THOUGHTS_INDEX)
    client.indices.refresh(index=config.ELASTIC_RESOLUTIONS_INDEX)

    if errors:
        print(f"WARNING: {len(errors)} bulk errors occurred")
    print(f"Seeded {thought_count} thoughts and {resolution_count} resolutions ({indexed} total docs).")


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed Elasticsearch with synthetic Echo demo entries")
    parser.add_argument("--force", action="store_true", help="Delete and recreate target indices")
    parser.add_argument("--dry-run", action="store_true", help="Preview counts without connecting")
    args = parser.parse_args()

    if args.dry_run:
        dry_run()
        return

    client = _connect()
    if client is None:
        sys.exit(1)
    seed(client, force=args.force)


if __name__ == "__main__":
    main()
