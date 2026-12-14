"""HTTP route contract tests for thoughts, resolutions, aggregates, and body-size guard."""

import json
from unittest.mock import AsyncMock, patch

from services import ai, anonymiser, elastic, embeddings
from services.ai import VALID_THEMES, NanoGPTAPIError, NanoGPTRateLimitError
from tests.conftest import SAMPLE_VECTOR, register_and_auth_headers


class TestThoughtRoutes:
    def test_submit_thought_returns_matches_and_pagination_cursor(self, client):
        headers = register_and_auth_headers(client)
        sample_matches = [
            {
                "message_id": "peer-1",
                "humanised_text": "My calendar leaves no room to think until late evening.",
                "theme_category": "work_stress",
                "has_resolution": True,
                "similarity_score": 0.93,
            }
        ]
        with (
            patch.object(anonymiser, "anonymize_text", AsyncMock(return_value="Anonymised draft")),
            patch.object(
                ai,
                "humanize_and_classify",
                AsyncMock(return_value=("Humanised thought expression.", "work_stress")),
            ),
            patch.object(embeddings, "embed", AsyncMock(return_value=SAMPLE_VECTOR)),
            patch.object(elastic, "index_thought", AsyncMock(return_value=True)),
            patch.object(
                elastic,
                "search_similar_thoughts",
                AsyncMock(
                    return_value={
                        "thoughts": sample_matches,
                        "total": 14,
                        "search_after": [0.93, "peer-1"],
                    }
                ),
            ),
        ):
            resp = client.post(
                "/api/v1/thoughts",
                json={"text": "Back to back meetings leave me working late."},
                headers=headers,
            )

        assert resp.status_code == 200
        body = resp.json()
        assert body["anonymised_text"] == "Anonymised draft"
        assert body["theme_category"] == "work_stress"
        assert body["match_count"] == 14
        assert body["similar_thoughts"][0]["message_id"] == "peer-1"
        assert body["search_after"] == [0.93, "peer-1"]

    def test_submit_thought_maps_nanogpt_429_and_502(self, client):
        with (
            patch.object(anonymiser, "anonymize_text", AsyncMock(return_value="Clean text")),
            patch.object(ai, "humanize_and_classify", AsyncMock(side_effect=NanoGPTRateLimitError())),
        ):
            assert client.post("/api/v1/thoughts", json={"text": "Sample"}).status_code == 429

        with (
            patch.object(anonymiser, "anonymize_text", AsyncMock(return_value="Clean text")),
            patch.object(ai, "humanize_and_classify", AsyncMock(side_effect=NanoGPTAPIError())),
        ):
            assert client.post("/api/v1/thoughts", json={"text": "Sample"}).status_code == 502

    def test_similar_thoughts_validates_cursor_and_paginates(self, client):
        resp_bad = client.get(
            "/api/v1/thoughts/similar",
            params={"message_id": "m-1", "search_after": '{"not": "an-array"}'},
        )
        assert resp_bad.status_code == 422

        with patch.object(elastic, "get_thought_by_id", AsyncMock(return_value=None)):
            resp_404 = client.get("/api/v1/thoughts/similar", params={"message_id": "missing"})
            assert resp_404.status_code == 404

        stored_doc = {
            "message_id": "origin-1",
            "humanised_text": "Stored thought",
            "theme_category": "loneliness",
            "sentiment_vector": SAMPLE_VECTOR,
            "has_resolution": False,
        }
        with (
            patch.object(elastic, "get_thought_by_id", AsyncMock(return_value=stored_doc)),
            patch.object(
                elastic,
                "search_similar_thoughts",
                AsyncMock(return_value={"thoughts": [], "total": 3, "search_after": None}),
            ) as mock_search,
        ):
            cursor = json.dumps([0.85, "peer-2"])
            resp_ok = client.get(
                "/api/v1/thoughts/similar",
                params={"message_id": "origin-1", "size": 10, "search_after": cursor},
            )

        assert resp_ok.status_code == 200
        assert resp_ok.json()["total"] == 3
        assert mock_search.await_args.kwargs["search_after"] == [0.85, "peer-2"]
        assert mock_search.await_args.kwargs["exclude_message_id"] == "origin-1"

    def test_aggregates_returns_live_counts_or_labeled_demo_fallback(self, client):
        live = [{"theme": "work_stress", "count": 12, "resolution_count": 4, "resolution_rate": 33}]
        with patch.object(elastic, "get_aggregates", AsyncMock(return_value=live)):
            resp_live = client.get("/api/v1/thoughts/aggregates")
        assert resp_live.status_code == 200
        assert resp_live.headers.get("x-echo-demo") is None
        assert resp_live.json() == live

        with patch.object(elastic, "get_aggregates", AsyncMock(return_value=[])):
            resp_demo = client.get("/api/v1/thoughts/aggregates")
        assert resp_demo.status_code == 200
        assert resp_demo.headers.get("x-echo-demo") == "true"
        assert all(item["theme"] in VALID_THEMES for item in resp_demo.json())


class TestResolutionAndRequestGuards:
    def test_get_resolution_returns_verbatim_advice_or_404(self, client):
        with patch.object(
            elastic,
            "get_resolution",
            AsyncMock(
                return_value={
                    "message_id": "peer-1",
                    "anonymised_text": "Writing down tomorrow's first step let me close my laptop.",
                }
            ),
        ):
            resp = client.get("/api/v1/resolution/peer-1")
        assert resp.status_code == 200
        assert resp.json() == {
            "message_id": "peer-1",
            "resolution_text": "Writing down tomorrow's first step let me close my laptop.",
        }

        with patch.object(elastic, "get_resolution", AsyncMock(return_value=None)):
            assert client.get("/api/v1/resolution/unknown").status_code == 404

    def test_unauthenticated_advice_is_rejected_before_anonymising(self, client):
        mock_anonymise = AsyncMock(return_value="Should not be used")
        with patch.object(anonymiser, "anonymize_text", mock_anonymise):
            resp = client.post(
                "/api/v1/resolution",
                json={"message_id": "peer-1", "resolution_text": "A short walk helped me reset."},
            )
        assert resp.status_code == 401
        mock_anonymise.assert_not_called()

    def test_request_size_guard_rejects_payloads_over_10kb(self, client):
        oversized_payload = json.dumps({"text": "a" * 11_000})
        resp = client.post(
            "/api/v1/thoughts",
            content=oversized_payload,
            headers={"Content-Type": "application/json"},
        )
        assert resp.status_code == 413

    def test_health_and_unknown_routes(self, client):
        assert client.get("/health").json() == {"status": "healthy"}
        assert client.get("/api/v1/nonexistent").status_code == 404


def test_failed_search_never_publishes_a_thought(client):
    with (
        patch.object(anonymiser, "anonymize_text", AsyncMock(return_value="Processed")),
        patch.object(ai, "humanize_and_classify", AsyncMock(return_value=("Sample", "burnout"))),
        patch.object(embeddings, "embed", AsyncMock(return_value=SAMPLE_VECTOR)),
        patch.object(elastic, "search_similar_thoughts", AsyncMock(side_effect=RuntimeError)),
        patch.object(elastic, "index_thought", AsyncMock()) as index,
    ):
        response = client.post("/api/v1/thoughts", json={"text": "Fictional sample"})
    assert response.status_code == 503
    assert "match_count" not in response.json()
    index.assert_not_awaited()


def test_failed_index_does_not_commit_ownership(client):
    headers = register_and_auth_headers(client)
    with (
        patch.object(anonymiser, "anonymize_text", AsyncMock(return_value="Processed")),
        patch.object(ai, "humanize_and_classify", AsyncMock(return_value=("Sample", "burnout"))),
        patch.object(embeddings, "embed", AsyncMock(return_value=SAMPLE_VECTOR)),
        patch.object(elastic, "search_similar_thoughts", AsyncMock(return_value={
            "thoughts": [], "total": 0, "search_after": None,
        })),
        patch.object(elastic, "index_thought", AsyncMock(return_value=False)) as index,
    ):
        response = client.post("/api/v1/thoughts", headers=headers, json={"text": "Fictional sample"})
    assert response.status_code == 503
    message_id = index.await_args.kwargs["message_id"]
    assert client.delete(f"/api/v1/thoughts/{message_id}", headers=headers).status_code == 404


def test_pagination_distinguishes_outage_from_missing_entry(client):
    with patch.object(elastic, "get_thought_by_id", AsyncMock(side_effect=RuntimeError)):
        response = client.get("/api/v1/thoughts/similar", params={"message_id": "missing"})
    assert response.status_code == 503
