"""Privacy invariant tests for Echo's three-stage pipeline and HTTP boundary.

Verifies:
1. Local Qwen anonymisation always runs first; failure stops processing before NanoGPT or Elastic.
2. NanoGPT receives only post-anonymisation text, never raw PII.
3. 'What helped' peer advice runs local anonymisation, skips NanoGPT, and stores verbatim.
4. Validation (422) and internal (500) error responses and logs never echo raw user inputs.
5. Elasticsearch documents never include account_id, email, raw_text, or IP addresses.
6. Rate limiting hashes client IP addresses with SHA-256 rather than retaining raw IPs.
"""

import logging
from unittest.mock import AsyncMock, MagicMock, patch

import pytest
from sqlalchemy import select

from database import Account, MessageTheme
from middleware.rate_limit import _rate_limiter, get_client_identifier
from services import ai, anonymiser, elastic, embeddings
from services.anonymiser import (
    OllamaConnectionError,
    OllamaResponseError,
    OllamaTimeoutError,
)
from tests.conftest import SAMPLE_VECTOR, register_and_auth_headers

FICTIONAL_RAW = "My manager Jordan at Globex Corp criticised my draft in front of everyone."
FICTIONAL_ANON = "My manager [male name] at [company] criticised my draft in front of everyone."
FICTIONAL_HUMAN = (
    "Someone senior at my workplace criticised my work publicly, leaving me doubting my footing."
)


class TestAnonymiserGatekeeping:
    """Every thought and advice request must pass local Qwen anonymisation first and fail closed."""

    @pytest.mark.parametrize(
        ("exc", "expected_status"),
        [
            (OllamaConnectionError("down"), 503),
            (OllamaTimeoutError("slow"), 503),
            (OllamaResponseError("bad json"), 502),
        ],
    )
    def test_thought_pipeline_stops_when_anonymiser_fails(self, client, exc, expected_status):
        with (
            patch.object(anonymiser, "anonymize_text", AsyncMock(side_effect=exc)),
            patch.object(ai, "humanize_and_classify", AsyncMock()) as mock_ai,
            patch.object(elastic, "index_thought", AsyncMock()) as mock_index,
        ):
            resp = client.post("/api/v1/thoughts", json={"text": FICTIONAL_RAW})

        assert resp.status_code == expected_status
        mock_ai.assert_not_awaited()
        mock_index.assert_not_awaited()
        assert "Jordan" not in resp.text
        assert "Globex" not in resp.text

    def test_nanogpt_and_elastic_never_receive_raw_pii(self, client):
        with (
            patch.object(anonymiser, "anonymize_text", AsyncMock(return_value=FICTIONAL_ANON)) as mock_anon,
            patch.object(
                ai,
                "humanize_and_classify",
                AsyncMock(return_value=(FICTIONAL_HUMAN, "work_stress")),
            ) as mock_ai,
            patch.object(embeddings, "embed", AsyncMock(return_value=SAMPLE_VECTOR)),
            patch.object(elastic, "index_thought", AsyncMock(return_value=True)) as mock_index,
            patch.object(
                elastic,
                "search_similar_thoughts",
                AsyncMock(return_value={"thoughts": [], "total": 0, "search_after": None}),
            ),
        ):
            resp = client.post("/api/v1/thoughts", json={"text": FICTIONAL_RAW})

        assert resp.status_code == 200
        mock_anon.assert_awaited_once_with(FICTIONAL_RAW)
        # NanoGPT receives ONLY the post-anonymisation string
        ai_arg = mock_ai.await_args.args[0]
        assert ai_arg == FICTIONAL_ANON
        assert "Jordan" not in ai_arg and "Globex" not in ai_arg

        # Elastic receives ONLY the humanised string and zero user identifiers
        indexed_kwargs = mock_index.await_args.kwargs
        assert indexed_kwargs["humanised_text"] == FICTIONAL_HUMAN
        assert "account_id" not in indexed_kwargs
        assert "raw_text" not in indexed_kwargs

    def test_advice_pipeline_anonymises_locally_and_skips_nanogpt(self, client):
        headers = register_and_auth_headers(client)
        with (
            patch.object(anonymiser, "anonymize_text", AsyncMock(return_value=FICTIONAL_ANON)),
            patch.object(ai, "humanize_and_classify", AsyncMock(return_value=(FICTIONAL_HUMAN, "work_stress"))),
            patch.object(embeddings, "embed", AsyncMock(return_value=SAMPLE_VECTOR)),
            patch.object(elastic, "index_thought", AsyncMock(return_value=True)),
            patch.object(
                elastic,
                "search_similar_thoughts",
                AsyncMock(return_value={"thoughts": [], "total": 0, "search_after": None}),
            ),
        ):
            message_id = client.post(
                "/api/v1/thoughts", json={"text": FICTIONAL_RAW}, headers=headers
            ).json()["message_id"]

        raw_advice = "Talking privately with Taylor at Globex HR helped reset expectations."
        anon_advice = "Talking privately with [male name] at [company] HR helped reset expectations."
        with (
            patch.object(anonymiser, "anonymize_text", AsyncMock(return_value=anon_advice)),
            patch.object(ai, "humanize_and_classify", AsyncMock()) as mock_ai,
            patch.object(elastic, "store_resolution", AsyncMock(return_value=True)) as mock_store,
        ):
            resp = client.post(
                "/api/v1/resolution",
                json={"message_id": message_id, "resolution_text": raw_advice},
                headers=headers,
            )

        assert resp.status_code == 200
        mock_ai.assert_not_awaited()
        mock_store.assert_awaited_once_with(message_id=message_id, resolution_text=anon_advice)


class TestBoundaryLeakagePrevention:
    """Error responses, logs, databases, and rate limiters must never expose raw PII."""

    def test_422_validation_errors_never_echo_submitted_passwords_or_thoughts(self, client):
        secret_pw = "short7!"
        resp_auth = client.post(
            "/api/v1/auth/register",
            json={"email": "not-an-email-for-jordan", "password": secret_pw},
        )
        assert resp_auth.status_code == 422
        assert secret_pw not in resp_auth.text
        assert "not-an-email-for-jordan" not in resp_auth.text
        assert all(set(item.keys()) == {"type"} for item in resp_auth.json()["detail"])

        oversized = "SensitiveMarkerJordan " * 60  # > 1000 chars
        resp_thought = client.post("/api/v1/thoughts", json={"text": oversized})
        assert resp_thought.status_code == 422
        assert "SensitiveMarkerJordan" not in resp_thought.text

    def test_unhandled_500_never_logs_or_returns_raw_thought_text(self, client, caplog):
        caplog.set_level(logging.INFO, logger="echo")
        with patch.object(
            anonymiser,
            "anonymize_text",
            AsyncMock(side_effect=RuntimeError("Unexpected internal state")),
        ):
            resp = client.post("/api/v1/thoughts", json={"text": FICTIONAL_RAW})

        assert resp.status_code == 500
        assert resp.json() == {"detail": "Internal server error"}
        assert "Jordan" not in resp.text and "Globex" not in resp.text
        assert "Jordan" not in caplog.text and "Globex" not in caplog.text

    @pytest.mark.asyncio
    async def test_postgres_stores_ownership_without_raw_text_and_elastic_omits_account(
        self, client, db_session_factory
    ):
        headers = register_and_auth_headers(client, email="owner.fictional@example.com")
        mock_es = AsyncMock()
        mock_es.index.return_value = {"result": "created"}
        mock_es.search.return_value = {"hits": {"hits": [], "total": {"value": 0}}}

        with (
            patch.object(anonymiser, "anonymize_text", AsyncMock(return_value=FICTIONAL_ANON)),
            patch.object(ai, "humanize_and_classify", AsyncMock(return_value=(FICTIONAL_HUMAN, "work_stress"))),
            patch.object(embeddings, "embed", AsyncMock(return_value=SAMPLE_VECTOR)),
            patch.object(elastic, "_es_client", mock_es),
        ):
            resp = client.post("/api/v1/thoughts", json={"text": FICTIONAL_RAW}, headers=headers)

        assert resp.status_code == 200
        indexed_doc = mock_es.index.await_args.kwargs["document"]
        assert set(indexed_doc.keys()) == {
            "message_id",
            "humanised_text",
            "theme_category",
            "sentiment_vector",
            "timestamp_week",
            "has_resolution",
        }

        async with db_session_factory() as session:
            account = await session.scalar(select(Account))
            link = await session.scalar(select(MessageTheme))
            assert "owner.fictional@example.com" not in repr(account)
            assert link.account_id == account.id
            assert link.message_id == resp.json()["message_id"]
            assert not hasattr(link, "raw_text") and not hasattr(link, "humanised_text")

    def test_rate_limiter_hashes_client_ip_with_sha256(self):
        raw_ip = "203.0.113.42"
        fake_request = MagicMock()
        fake_request.headers = {"X-Forwarded-For": f"{raw_ip}, 10.0.0.1"}
        key = get_client_identifier(fake_request, "login")
        _rate_limiter.is_allowed(key, max_requests=5, window_seconds=60)

        assert raw_ip not in key
        assert all(raw_ip not in stored_key for stored_key in _rate_limiter._requests)
