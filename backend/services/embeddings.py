"""Stage 3a: Local 384-dim sentence embeddings via all-MiniLM-L6-v2.

Runs CPU-bound encoding in a worker thread via asyncio.to_thread so FastAPI's event
loop stays responsive. Only receives post-anonymisation, post-humanisation text.
"""

import asyncio
from functools import lru_cache

from sentence_transformers import SentenceTransformer

_MODEL_NAME = "all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def _get_model() -> SentenceTransformer:
    return SentenceTransformer(_MODEL_NAME)


async def embed(text: str) -> list[float]:
    """Return a unit-normalised 384-float vector suitable for cosine similarity."""
    return await asyncio.to_thread(
        lambda: _get_model().encode(text, normalize_embeddings=True).tolist()
    )
