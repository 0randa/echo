"""Stage 1: Local PII anonymiser via Ollama (Qwen3.5-0.8B).

Instead of trusting a small 0.8B model to freely rewrite sensitive text (which risks
hallucinations or prompt injection), the model returns a JSON list of exact token
replacements: {"replacements": [{"original": "David", "replacement": "[male name]"}]}.
_apply_replacements validates every token and bracketed placeholder before substituting,
failing closed if the output is malformed.
"""

import json
import re

import httpx

from config import config

_PLACEHOLDER_PATTERN = re.compile(r"\[[a-zA-Z -]+\]")
# Deterministic backstop patterns, applied after the model (see _mask_patterns).
_EMAIL_PATTERN = re.compile(r"[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
# Ends on a non-punctuation character so a trailing "." or ")" stays in the sentence.
_URL_PATTERN = re.compile(r"(?:https?://|www\.)\S*[^\s.,;:!?)\]'\"]", re.IGNORECASE)
# Digits with optional leading +, spaces, hyphens, dots and parentheses between them.
# The match is only masked when it holds at least _MIN_PHONE_DIGITS digits.
_PHONE_PATTERN = re.compile(r"\+?\(?\d[\d ().-]*\d")
_MIN_PHONE_DIGITS = 8
_PRONOUNS = frozenset({"i", "me", "my", "mine", "myself", "you", "your", "we", "us", "our"})


class AnonymiserError(Exception):
    """Base exception for local anonymiser failures."""


class OllamaConnectionError(AnonymiserError):
    """Raised when Ollama cannot be reached."""


class OllamaTimeoutError(AnonymiserError):
    """Raised when an Ollama request exceeds the configured timeout."""


class OllamaResponseError(AnonymiserError):
    """Raised when Ollama returns a non-200 status or invalid replacement JSON."""


class AnonymiserService:
    """Async Ollama client for Qwen3.5-0.8B structured token replacement."""

    _SYSTEM_PROMPT = (
        "You are a PII anonymizer. Output ONLY valid JSON.\n"
        "Replace personal names (NOT pronouns like I/me/my/you/we/our) with [male name], [female name], or [person].\n"
        "Replace private company/employer names with [company].\n"
        "Replace specific cities, addresses, and locations with [location].\n"
        "Replace emails with [email], phone numbers with [phone], and usernames with [username].\n"
        "Do NOT replace ordinary nouns, times, days, or feelings. If there is no PII, return {\"replacements\": []}.\n"
        'Output: {"replacements": [{"original": "exact token", "replacement": "[placeholder]"}]}\n'
        "\n"
        "Examples:\n"
        'Input: "My boss James at Amazon keeps undermining me."\n'
        'Output: {"replacements": [{"original": "James", "replacement": "[male name]"}, {"original": "Amazon", "replacement": "[company]"}]}\n'
        "\n"
        'Input: "Talking with Dr. Lin in Sydney helped me reset expectations with my team."\n'
        'Output: {"replacements": [{"original": "Dr. Lin", "replacement": "[person]"}, {"original": "Sydney", "replacement": "[location]"}]}\n'
        "\n"
        'Input: "I cannot stop replaying tomorrow standup after closing my laptop for the night."\n'
        'Output: {"replacements": []}'
    )

    # Note: qwen3.5:0.8b's Modelfile defaults to presence_penalty=1.5 (for <think> mode),
    # which penalizes closing JSON brackets. Explicitly overriding presence_penalty=0.0
    # disables the penalty sampler for deterministic JSON token extraction.
    _OPTIONS = {
        "temperature": 0.0,
        "presence_penalty": 0.0,
        "num_predict": 256,
        "num_thread": 4,  # Limit CPU contention under Docker.
    }

    def __init__(
        self,
        ollama_base_url: str | None = None,
        model_name: str | None = None,
        timeout_seconds: float = 120.0,
    ) -> None:
        self._explicit_base_url = ollama_base_url.rstrip("/") if ollama_base_url else None
        self._explicit_model = model_name
        self._timeout = timeout_seconds
        self._client: httpx.AsyncClient | None = None

    def _get_client(self) -> httpx.AsyncClient:
        if self._client is None or self._client.is_closed:
            self._client = httpx.AsyncClient(timeout=self._timeout)
        return self._client

    async def close(self) -> None:
        if self._client and not self._client.is_closed:
            await self._client.aclose()

    async def anonymise(self, raw_text: str) -> str:
        """Strip PII tokens locally via Ollama; never logs or persists raw_text."""
        base_url = self._explicit_base_url or config.OLLAMA_HOST.rstrip("/")
        model = self._explicit_model or config.OLLAMA_MODEL
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": self._SYSTEM_PROMPT},
                {"role": "user", "content": f"Anonymize: {raw_text}"},
            ],
            "stream": False,
            "format": "json",
            "think": False,
            "options": self._OPTIONS,
        }

        try:
            response = await self._get_client().post(f"{base_url}/api/chat", json=payload)
        except httpx.TimeoutException as exc:
            raise OllamaTimeoutError("Ollama request timed out.") from exc
        except httpx.RequestError as exc:
            raise OllamaConnectionError("Could not connect to Ollama.") from exc

        if response.status_code != 200:
            raise OllamaResponseError(f"Ollama returned HTTP {response.status_code}.")

        try:
            model_output = response.json()["message"]["content"].strip()
        except Exception as exc:
            raise OllamaResponseError("Could not parse Ollama response JSON.") from exc

        return self._apply_replacements(raw_text, model_output)

    @staticmethod
    def _apply_replacements(original: str, model_output: str) -> str:
        """Apply validated token replacements; reject hallucinated tokens or malformed tags."""
        try:
            items = json.loads(model_output)["replacements"]
            if not isinstance(items, list):
                raise ValueError
            result = original
            for item in items:
                token, placeholder = item["original"], item["replacement"]
                if not isinstance(token, str) or not isinstance(placeholder, str):
                    raise ValueError
                if placeholder == "" or token.strip().lower() in _PRONOUNS:
                    continue
                if not token.strip() or token not in original:
                    raise ValueError
                if not _PLACEHOLDER_PATTERN.fullmatch(placeholder) or token == placeholder:
                    raise ValueError
                if token in result:
                    if token.isalnum():
                        result = re.sub(rf"\b{re.escape(token)}\b", placeholder, result)
                    else:
                        result = result.replace(token, placeholder)
            return result
        except (KeyError, TypeError, ValueError):
            raise OllamaResponseError("Invalid anonymisation response.") from None


def _mask_phone(match: re.Match[str]) -> str:
    """Replace a digit run with [phone] only when it has enough digits to be a phone number."""
    digits = sum(char.isdigit() for char in match.group())
    return "[phone]" if digits >= _MIN_PHONE_DIGITS else match.group()


def _mask_patterns(text: str) -> str:
    """Mask emails, URLs and phone numbers the model may have missed.

    Emails and URLs go first so their digits are never read as phone numbers.
    """
    text = _EMAIL_PATTERN.sub("[email]", text)
    text = _URL_PATTERN.sub("[link]", text)
    return _PHONE_PATTERN.sub(_mask_phone, text)


_default_service: AnonymiserService | None = None


async def anonymize_text(raw_text: str) -> str:
    """Run local Qwen anonymisation, then mask emails, URLs and phones with patterns.

    The pattern pass is a deterministic backstop: the 0.8B model can return no
    replacements, and anything it misses would otherwise reach NanoGPT and Elasticsearch.
    Model failures still raise AnonymiserError; nothing is returned unmasked.
    """
    global _default_service
    if _default_service is None:
        _default_service = AnonymiserService()
    return _mask_patterns(await _default_service.anonymise(raw_text))


async def close_anonymiser() -> None:
    """Close the shared Ollama HTTP client on application shutdown."""
    global _default_service
    if _default_service is not None:
        await _default_service.close()
        _default_service = None
