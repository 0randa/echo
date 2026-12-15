"""Direct unit tests for Echo's three-stage pipeline services.

Covers:
- Stage 1 (services/anonymiser.py): JSON token-replacement allowlist & Ollama HTTP failure modes
- Stage 2 (services/ai.py): Single-call NanoGPT JSON parsing, unknown-theme fallback, & HTTP errors
- Stage 3 (services/embeddings.py & services/elastic.py): MiniLM thread offloading, cosine search,
  search_after cursor pagination, weekly aggregates, and verbatim resolution indexing
"""

import json
from unittest.mock import AsyncMock, MagicMock, patch

import httpx
import pytest
from elasticsearch import NotFoundError, TransportError

from services import ai, elastic, embeddings
from services.ai import VALID_THEMES, NanoGPTAPIError, NanoGPTRateLimitError
from services.anonymiser import (
    AnonymiserService,
    OllamaConnectionError,
    OllamaResponseError,
    OllamaTimeoutError,
    anonymize_text,
)
from tests.conftest import SAMPLE_VECTOR


class TestStage1Anonymiser:
    def test_apply_replacements_substitutes_validated_placeholders(self):
        raw = "My lead Casey at Initech messaged me from Carlton."
        model_json = json.dumps(
            {
                "replacements": [
                    {"original": "Casey", "replacement": "[female name]"},
                    {"original": "Initech", "replacement": "[company]"},
                    {"original": "Carlton", "replacement": "[location]"},
                ]
            }
        )
        result = AnonymiserService._apply_replacements(raw, model_json)
        assert result == "My lead [female name] at [company] messaged me from [location]."

    def test_apply_replacements_allows_empty_list_and_repeated_mentions(self):
        raw = "I feel overwhelmed by everything on my plate this week."
        assert AnonymiserService._apply_replacements(raw, '{"replacements": []}') == raw

        repeated = "Casey told Casey that the meeting moved today."
        dup_json = (
            '{"replacements": [{"original": "Casey", "replacement": "[person]"}, '
            '{"original": "Casey", "replacement": "[person]"}, '
            '{"original": "today", "replacement": ""}]}'
        )
        assert (
            AnonymiserService._apply_replacements(repeated, dup_json)
            == "[person] told [person] that the meeting moved today."
        )

    @pytest.mark.parametrize(
        "bad_output",
        [
            "not valid json",
            '{"wrong_key": []}',
            '{"replacements": "not-a-list"}',
            '{"replacements": [{"original": "MissingToken", "replacement": "[male name]"}]}',
            '{"replacements": [{"original": "   ", "replacement": "[male name]"}]}',
            '{"replacements": [{"original": "Casey", "replacement": "not_bracketed"}]}',
            '{"replacements": [{"original": "Casey", "replacement": "[inject_123]"}]}',
            '{"replacements": [{"original": "[company]", "replacement": "[company]"}]}',
        ],
    )
    def test_apply_replacements_rejects_malformed_or_hallucinated_output(self, bad_output):
        with pytest.raises(OllamaResponseError):
            AnonymiserService._apply_replacements("Casey works at [company].", bad_output)

    @pytest.mark.asyncio
    async def test_anonymise_maps_ollama_network_timeout_and_http_errors(self):
        svc = AnonymiserService(ollama_base_url="http://localhost:11434", model_name="qwen3.5:0.8b")
        mock_http = AsyncMock()
        mock_http.is_closed = False
        svc._client = mock_http

        mock_http.post.side_effect = httpx.ConnectError("refused")
        with pytest.raises(OllamaConnectionError):
            await svc.anonymise("Fictional draft")

        mock_http.post.side_effect = httpx.ReadTimeout("timed out")
        with pytest.raises(OllamaTimeoutError):
            await svc.anonymise("Fictional draft")
        assert mock_http.post.await_args.kwargs["json"]["options"] == {
            "temperature": 0.0,
            "presence_penalty": 0.0,
            "num_predict": 256,
            "num_thread": 4,
        }

        bad_resp = MagicMock(status_code=500)
        mock_http.post.side_effect = None
        mock_http.post.return_value = bad_resp
        with pytest.raises(OllamaResponseError):
            await svc.anonymise("Fictional draft")


class TestAnonymiserPatternBackstop:
    @staticmethod
    async def _anonymize_with_model_output(text: str, replacements: list[dict]) -> str:
        """Run anonymize_text with Ollama mocked to return the given replacements."""
        content = json.dumps({"replacements": replacements})
        response = MagicMock(status_code=200)
        response.json.return_value = {"message": {"content": content}}
        mock_http = AsyncMock()
        mock_http.is_closed = False
        mock_http.post.return_value = response
        service = AnonymiserService(ollama_base_url="http://localhost:11434", model_name="test")
        service._client = mock_http
        with patch("services.anonymiser._default_service", service):
            return await anonymize_text(text)

    @pytest.mark.asyncio
    async def test_masks_email_url_and_phone_when_model_returns_nothing(self):
        raw = (
            "Write to sam.fiction@example.com or see https://example.com/me?x=1 and www.example.org. "
            "Call 0412 345 678, +61 412 345 678 or (02) 9123 4567."
        )
        result = await self._anonymize_with_model_output(raw, [])
        assert result == (
            "Write to [email] or see [link] and [link]. "
            "Call [phone], [phone] or [phone]."
        )

    @pytest.mark.asyncio
    async def test_leaves_ordinary_numbers_unchanged(self):
        raw = "I have felt this for 10 years since 2016, about 3 times a week, at 100% effort."
        assert await self._anonymize_with_model_output(raw, []) == raw

    @pytest.mark.asyncio
    async def test_model_replacements_still_apply_with_backstop(self):
        raw = "Casey said to email casey@example.com."
        result = await self._anonymize_with_model_output(
            raw, [{"original": "Casey", "replacement": "[person]"}]
        )
        assert result == "[person] said to email [email]."


class TestStage2NanoGPT:
    @pytest.mark.asyncio
    async def test_humanize_and_classify_parses_json_and_falls_back_unknown_theme(self):
        payload = '{"humanised": "Someone at my workplace dismissed my effort.", "theme": "work_stress"}'
        with patch.object(ai, "_chat", AsyncMock(return_value=payload)):
            humanised, theme = await ai.humanize_and_classify("My boss [male name] dismissed me.")
        assert humanised == "Someone at my workplace dismissed my effort."
        assert theme == "work_stress"

        unknown_theme_payload = '{"humanised": "Feeling adrift lately.", "theme": "invented_label"}'
        with patch.object(ai, "_chat", AsyncMock(return_value=unknown_theme_payload)):
            _, fallback_theme = await ai.humanize_and_classify("Feeling adrift lately.")
        assert fallback_theme == "other"
        assert "other" in VALID_THEMES

    @pytest.mark.asyncio
    async def test_humanize_and_classify_rejects_empty_or_unparseable_responses(self):
        with pytest.raises(ValueError):
            await ai.humanize_and_classify("   ")

        with patch.object(ai, "_chat", AsyncMock(return_value="No JSON object here")):
            with pytest.raises(NanoGPTAPIError):
                await ai.humanize_and_classify("Sample anonymised input")

    @pytest.mark.asyncio
    async def test_chat_maps_429_and_network_errors_without_echoing_payloads(self):
        resp_429 = MagicMock(status_code=429)
        with patch("services.ai.httpx.AsyncClient.post", AsyncMock(return_value=resp_429)):
            with pytest.raises(NanoGPTRateLimitError):
                await ai.humanize_and_classify("Sample anonymised input")

        with patch(
            "services.ai.httpx.AsyncClient.post",
            AsyncMock(side_effect=httpx.ConnectError("secret-internal-host")),
        ):
            with pytest.raises(NanoGPTAPIError) as exc_info:
                await ai.humanize_and_classify("Sample anonymised input")
            assert "secret-internal-host" not in str(exc_info.value)


class TestStage3EmbeddingsAndElastic:
    @pytest.mark.asyncio
    async def test_embed_returns_384_float_list_via_worker_thread(self):
        fake_array = MagicMock()
        fake_array.tolist.return_value = SAMPLE_VECTOR
        fake_model = MagicMock()
        fake_model.encode.return_value = fake_array

        with patch.object(embeddings, "_get_model", return_value=fake_model):
            vec = await embeddings.embed("Humanised sample text")

        assert len(vec) == 384
        fake_model.encode.assert_called_once_with("Humanised sample text", normalize_embeddings=True)

    @pytest.mark.asyncio
    async def test_search_similar_thoughts_builds_exact_theme_cosine_query_and_cursor(self):
        mock_es = AsyncMock()
        mock_es.search.return_value = {
            "hits": {
                "total": {"value": 5},
                "hits": [
                    {
                        "_score": 0.94,
                        "_source": {
                            "message_id": "m-1",
                            "humanised_text": "First match",
                            "theme_category": "burnout",
                            "has_resolution": True,
                        },
                        "sort": [0.94, "m-1"],
                    },
                    {
                        "_score": 0.88,
                        "_source": {
                            "message_id": "m-2",
                            "humanised_text": "Second match",
                            "theme_category": "burnout",
                            "has_resolution": False,
                        },
                        "sort": [0.88, "m-2"],
                    },
                ],
            }
        }
        with patch.object(elastic, "_es_client", mock_es):
            page = await elastic.search_similar_thoughts(
                theme_category="burnout",
                sentiment_vector=SAMPLE_VECTOR,
                limit=2,
                exclude_message_id="submitted-id",
            )

        assert page["total"] == 5
        assert page["search_after"] == [0.88, "m-2"]
        assert page["thoughts"][0]["similarity_score"] == 0.94

        sent_body = mock_es.search.await_args.kwargs["body"]
        bool_q = sent_body["query"]["script_score"]["query"]["bool"]
        assert {"term": {"theme_category": "burnout"}} in bool_q["filter"]
        assert bool_q["must_not"] == [{"term": {"message_id": "submitted-id"}}]

    @pytest.mark.asyncio
    async def test_store_delete_and_transport_error_fallbacks_in_elastic(self):
        mock_es = AsyncMock()
        with patch.object(elastic, "_es_client", mock_es):
            assert await elastic.store_resolution("msg-1", "Walks without my phone helped.") is True
            mock_es.index.assert_awaited_once()
            mock_es.update.assert_awaited_once()

            # delete_thought ignores missing resolution doc (NotFoundError)
            mock_es.delete.side_effect = [
                NotFoundError("not_found", MagicMock(), {}),
                {"result": "deleted"},
            ]
            assert await elastic.delete_thought("msg-1") is True

            # A search outage must not be reported as zero matching entries.
            mock_es.search.side_effect = TransportError("cluster unavailable")
            with pytest.raises(RuntimeError, match="Search unavailable"):
                await elastic.search_similar_thoughts("burnout", SAMPLE_VECTOR)
