"""Stage 3b: Elasticsearch storage, exact-theme cosine search, and verbatim resolutions.

PRIVACY ARCHITECTURE:
- echo-thoughts stores only message_id, humanised_text, theme_category, sentiment_vector,
  timestamp_week (ISO week bucket), and has_resolution.
- echo-resolutions stores only message_id, anonymised_text, and submitted_at (ISO date).
- Zero user IDs, email addresses, raw thoughts, or IP addresses ever enter Elasticsearch.
"""

import logging
from datetime import date
from typing import Any

from elasticsearch import AsyncElasticsearch, NotFoundError, TransportError

from config import config

logger = logging.getLogger("echo")

_es_client: AsyncElasticsearch | None = None

THOUGHTS_INDEX_MAPPING: dict[str, Any] = {
    "mappings": {
        "properties": {
            "message_id": {"type": "keyword"},
            "humanised_text": {"type": "text"},
            "theme_category": {"type": "keyword"},
            "sentiment_vector": {
                "type": "dense_vector",
                "dims": 384,
                "index": True,
                "similarity": "cosine",
            },
            "timestamp_week": {"type": "keyword"},
            "has_resolution": {"type": "boolean"},
        }
    }
}

RESOLUTIONS_INDEX_MAPPING: dict[str, Any] = {
    "mappings": {
        "properties": {
            "message_id": {"type": "keyword"},
            "anonymised_text": {"type": "text"},
            "submitted_at": {"type": "date"},
        }
    }
}


def current_iso_week() -> str:
    iso = date.today().isocalendar()
    return f"{iso[0]}-W{iso[1]:02d}"


async def _ensure_indices_exist(client: AsyncElasticsearch) -> None:
    for index_name, mapping in (
        (config.ELASTIC_THOUGHTS_INDEX, THOUGHTS_INDEX_MAPPING),
        (config.ELASTIC_RESOLUTIONS_INDEX, RESOLUTIONS_INDEX_MAPPING),
    ):
        if not await client.indices.exists(index=index_name):
            await client.indices.create(index=index_name, body=mapping)
            logger.info("Created Elasticsearch index: %s", index_name)


async def init_elasticsearch() -> None:
    global _es_client
    _es_client = None

    if config.use_elastic_cloud:
        try:
            _es_client = AsyncElasticsearch(
                cloud_id=config.ELASTIC_CLOUD_ID,
                api_key=config.ELASTIC_API_KEY,
            )
        except ValueError as exc:
            logger.warning("Invalid Elastic Cloud credentials (%s); falling back to ELASTIC_HOST", exc)

    if _es_client is None:
        kwargs: dict[str, Any] = {"hosts": [config.ELASTIC_HOST]}
        if config.ELASTIC_API_KEY:
            kwargs["api_key"] = config.ELASTIC_API_KEY
        _es_client = AsyncElasticsearch(**kwargs)

    try:
        await _ensure_indices_exist(_es_client)
    except Exception as exc:
        logger.warning("Elasticsearch index check skipped at startup: %s", exc)


async def close_elasticsearch() -> None:
    global _es_client
    if _es_client is not None:
        await _es_client.close()
        _es_client = None


async def index_thought(
    message_id: str,
    humanised_text: str,
    theme_category: str,
    sentiment_vector: list[float],
) -> bool:
    if _es_client is None:
        return False

    document = {
        "message_id": message_id,
        "humanised_text": humanised_text,
        "theme_category": theme_category,
        "sentiment_vector": sentiment_vector,
        "timestamp_week": current_iso_week(),
        "has_resolution": False,
    }
    try:
        await _es_client.index(
            index=config.ELASTIC_THOUGHTS_INDEX,
            id=message_id,
            document=document,
            refresh="true",
        )
        return True
    except TransportError as exc:
        logger.error("Failed to index thought %s: %s", message_id, exc)
        return False


async def delete_thought(message_id: str) -> bool:
    if _es_client is None:
        return False

    for index in (config.ELASTIC_RESOLUTIONS_INDEX, config.ELASTIC_THOUGHTS_INDEX):
        try:
            await _es_client.delete(index=index, id=message_id, refresh="true")
        except NotFoundError:
            continue
        except Exception:
            return False
    return True


async def search_similar_thoughts(
    theme_category: str,
    sentiment_vector: list[float],
    limit: int = 20,
    search_after: list | None = None,
    exclude_message_id: str | None = None,
) -> dict[str, Any]:
    """Rank entries in the same theme by exact cosine similarity with search_after pagination."""
    if _es_client is None:
        return {"thoughts": [], "total": 0, "search_after": None}

    bool_query: dict[str, Any] = {
        "filter": [
            {"term": {"theme_category": theme_category}},
            {"exists": {"field": "sentiment_vector"}},
        ]
    }
    if exclude_message_id:
        bool_query["must_not"] = [{"term": {"message_id": exclude_message_id}}]

    query_body: dict[str, Any] = {
        "query": {
            "script_score": {
                "query": {"bool": bool_query},
                "script": {
                    "source": "(1.0 + cosineSimilarity(params.vector, 'sentiment_vector')) / 2.0",
                    "params": {"vector": sentiment_vector},
                },
            }
        },
        "sort": [
            {"_score": {"order": "desc"}},
            {"message_id": {"order": "asc"}},
        ],
        "size": limit,
        "_source": ["message_id", "humanised_text", "theme_category", "has_resolution"],
        "track_total_hits": True,
    }
    if search_after is not None:
        query_body["search_after"] = search_after

    try:
        response = await _es_client.search(index=config.ELASTIC_THOUGHTS_INDEX, body=query_body)
        hits = response["hits"]["hits"]
        raw_total = response["hits"]["total"]
        total = raw_total["value"] if isinstance(raw_total, dict) else int(raw_total)

        thoughts = [
            {
                "message_id": hit["_source"]["message_id"],
                "humanised_text": hit["_source"]["humanised_text"],
                "theme_category": hit["_source"]["theme_category"],
                "has_resolution": hit["_source"].get("has_resolution", False),
                "similarity_score": float(hit["_score"]) if hit.get("_score") is not None else None,
            }
            for hit in hits
        ]
        next_cursor = hits[-1]["sort"] if hits and len(hits) == limit else None
        return {"thoughts": thoughts, "total": total, "search_after": next_cursor}
    except TransportError as exc:
        logger.error("Failed to search similar thoughts for theme %s: %s", theme_category, exc)
        return {"thoughts": [], "total": 0, "search_after": None}


async def get_aggregates() -> list[dict[str, Any]]:
    """Return anonymous per-theme entry and resolution counts for the current ISO week."""
    if _es_client is None:
        return []

    week = current_iso_week()
    query_body: dict[str, Any] = {
        "size": 0,
        "query": {"term": {"timestamp_week": week}},
        "aggs": {
            "themes": {
                "terms": {"field": "theme_category", "size": 100},
                "aggs": {"resolved": {"filter": {"term": {"has_resolution": True}}}},
            }
        },
    }
    try:
        response = await _es_client.search(index=config.ELASTIC_THOUGHTS_INDEX, body=query_body)
        buckets = response.get("aggregations", {}).get("themes", {}).get("buckets", [])
        results: list[dict[str, Any]] = []
        for bucket in buckets:
            count = int(bucket["doc_count"])
            resolved = int(bucket.get("resolved", {}).get("doc_count", 0))
            results.append(
                {
                    "theme": bucket["key"],
                    "count": count,
                    "resolution_count": resolved,
                    "resolution_rate": round((resolved / count) * 100) if count > 0 else 0,
                }
            )
        return results
    except Exception as exc:
        logger.error("Failed to get theme aggregates for %s: %s", week, exc)
        return []


async def get_thought_by_id(message_id: str) -> dict[str, Any] | None:
    if _es_client is None:
        return None

    try:
        response = await _es_client.search(
            index=config.ELASTIC_THOUGHTS_INDEX,
            body={
                "query": {"term": {"message_id": message_id}},
                "fields": ["sentiment_vector"],
                "_source": True,
                "size": 1,
            },
        )
        hits = response["hits"]["hits"]
        if not hits:
            return None
        hit = hits[0]
        source = hit["_source"]
        vector = hit.get("fields", {}).get("sentiment_vector") or source.get("sentiment_vector")
        return {
            "message_id": source["message_id"],
            "humanised_text": source["humanised_text"],
            "theme_category": source["theme_category"],
            "sentiment_vector": vector,
            "has_resolution": source.get("has_resolution", False),
        }
    except Exception:
        return None


async def store_resolution(message_id: str, resolution_text: str) -> bool:
    """Index verbatim post-anonymisation advice and flag has_resolution=True on the thought."""
    if _es_client is None:
        return False

    document = {
        "message_id": message_id,
        "anonymised_text": resolution_text,
        "submitted_at": date.today().isoformat(),
    }
    try:
        await _es_client.index(
            index=config.ELASTIC_RESOLUTIONS_INDEX,
            id=message_id,
            document=document,
            refresh="true",
        )
        await _es_client.update(
            index=config.ELASTIC_THOUGHTS_INDEX,
            id=message_id,
            doc={"has_resolution": True},
            refresh="true",
        )
        return True
    except TransportError as exc:
        logger.error("Failed to store resolution for thought %s: %s", message_id, exc)
        return False


async def get_resolution(message_id: str) -> dict[str, Any] | None:
    if _es_client is None:
        return None

    try:
        response = await _es_client.search(
            index=config.ELASTIC_RESOLUTIONS_INDEX,
            body={
                "query": {"term": {"message_id": message_id}},
                "size": 1,
                "_source": ["message_id", "anonymised_text"],
            },
        )
        hits = response["hits"]["hits"]
        if not hits:
            return None
        source = hits[0]["_source"]
        return {
            "message_id": source["message_id"],
            "anonymised_text": source["anonymised_text"],
        }
    except Exception:
        return None
