"""Stage 2: NanoGPT service (Qwen3.5-122B-A10B) for rewriting and theme classification.

PRIVACY INVARIANT: Only post-anonymisation text from services/anonymiser.py may enter
this module. Peer 'What helped' advice bypasses this module so advice stays verbatim.
"""

import json
import re

import httpx

from config import config

VALID_THEMES: list[str] = [
    # Work & career
    "work_stress",
    "burnout",
    "career_uncertainty",
    "workplace_conflict",
    # Relationships
    "relationship_conflict",
    "loneliness",
    "family_tension",
    "friendship_issues",
    "romantic_heartbreak",
    # Identity & self
    "self_doubt",
    "low_self_esteem",
    "identity_confusion",
    "perfectionism",
    "falling_behind",
    # Anxiety & mood
    "general_anxiety",
    "social_anxiety",
    "depression",
    "grief",
    "overwhelm",
    # Existential
    "life_purpose",
    "existential_dread",
    "future_uncertainty",
    # Crisis & safety (trigger local safety banner on the client)
    "self_harm",
    "suicidal_ideation",
    "crisis",
    "substance_abuse",
    "eating_disorder",
    "abuse",
    "domestic_violence",
    # Catch-all
    "other",
]

_SYSTEM_PROMPT = (
    "You are an empathetic rewriter and emotional theme classifier. "
    "Given an anonymized thought, do two things:\n"
    "1. Rewrite it as a warm, natural first-person expression between 50 and 60 words. "
    "Replace bracketed placeholders like [male name], [female name], [company], [location] "
    "with natural generic references (e.g. 'someone', 'a person', 'my workplace', 'where I live'). "
    "Preserve the emotional specificity and core feeling. Do not add advice, questions, or affirmations.\n"
    "2. Classify the emotional theme using EXACTLY ONE label from:\n"
    + "\n".join(f"- {t}" for t in VALID_THEMES)
    + "\n\nRespond ONLY with valid JSON — no preamble, no commentary:\n"
    '{"humanised": "<rewritten thought>", "theme": "<theme_label>"}'
)


class NanoGPTError(Exception):
    """Base exception for NanoGPT API errors."""


class NanoGPTRateLimitError(NanoGPTError):
    """Raised when NanoGPT returns HTTP 429."""


class NanoGPTAPIError(NanoGPTError):
    """Raised when NanoGPT fails or returns unparseable output."""


async def _chat(system_prompt: str, user_content: str, max_tokens: int = 300) -> str:
    base_url = config.NANOGPT_BASE_URL.rstrip("/")
    payload = {
        "model": config.NANOGPT_MODEL,
        "messages": [
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_content},
        ],
        "max_tokens": max_tokens,
        "stream": False,
    }
    if config.NANOGPT_MODEL.startswith("qwen3.5"):
        payload["reasoning_effort"] = "none"
        payload["presence_penalty"] = 0.1

    async with httpx.AsyncClient(timeout=60.0) as client:
        try:
            response = await client.post(
                f"{base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {config.NANOGPT_API_KEY}",
                    "Content-Type": "application/json",
                },
                json=payload,
            )
        except httpx.TimeoutException as exc:
            raise NanoGPTAPIError("NanoGPT API request timed out.") from exc
        except httpx.RequestError as exc:
            raise NanoGPTAPIError("Could not reach NanoGPT API.") from exc

    if response.status_code == 429:
        raise NanoGPTRateLimitError("NanoGPT API rate limit exceeded.")
    if response.status_code != 200:
        raise NanoGPTAPIError(f"NanoGPT API returned HTTP {response.status_code}.")

    try:
        content = response.json()["choices"][0]["message"]["content"].strip()
    except Exception as exc:
        raise NanoGPTAPIError("Could not parse NanoGPT API response.") from exc

    if not content:
        raise NanoGPTAPIError("NanoGPT API returned an empty response.")
    return content


async def humanize_and_classify(anonymised_text: str) -> tuple[str, str]:
    """Rewrite placeholders into natural prose and classify the theme in a single round-trip."""
    if not anonymised_text or not anonymised_text.strip():
        raise ValueError("anonymised_text must not be empty.")

    raw = await _chat(_SYSTEM_PROMPT, anonymised_text.strip(), max_tokens=300)
    raw = re.sub(r"<think>.*?</think>", "", raw, flags=re.DOTALL)
    match = re.search(r"\{[^{}]*\}", raw, re.DOTALL)
    if match:
        try:
            data = json.loads(match.group())
            humanised = str(data.get("humanised", "")).strip()
            theme = str(data.get("theme", "other")).lower().strip()
            if humanised:
                return humanised, theme if theme in VALID_THEMES else "other"
        except (json.JSONDecodeError, KeyError):
            pass

    raise NanoGPTAPIError("Could not parse combined humanise/classify JSON from NanoGPT.")
