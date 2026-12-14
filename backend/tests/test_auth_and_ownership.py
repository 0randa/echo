"""Authentication, canonical JWT, cross-account ownership, account deletion, and rate-limit tests."""

from datetime import UTC, datetime, timedelta
from unittest.mock import AsyncMock, patch

from jose import jwt

from config import config
from services import ai, anonymiser, elastic, embeddings
from services.auth import create_access_token, decode_access_token
from tests.conftest import SAMPLE_VECTOR, register_and_auth_headers


class TestAuthAndCanonicalJWT:
    def test_register_normalises_email_blocks_duplicates_and_authenticates_login(self, client):
        reg = client.post(
            "/api/v1/auth/register",
            json={"email": "  Demo.User@Example.com ", "password": "fictional-password"},
        )
        assert reg.status_code == 200
        assert reg.json()["token_type"] == "bearer"

        dup = client.post(
            "/api/v1/auth/register",
            json={"email": "demo.user@example.com", "password": "another-password"},
        )
        assert dup.status_code == 409

        bad_login = client.post(
            "/api/v1/auth/login",
            json={"email": "demo.user@example.com", "password": "wrong-password"},
        )
        assert bad_login.status_code == 401

        good_login = client.post(
            "/api/v1/auth/login",
            json={"email": "DEMO.USER@example.com", "password": "fictional-password"},
        )
        assert good_login.status_code == 200
        assert decode_access_token(good_login.json()["access_token"]) is not None

    def test_decode_access_token_rejects_expired_wrong_secret_and_non_canonical_padding(self):
        valid = create_access_token("user-123")
        assert decode_access_token(valid) == "user-123"
        assert decode_access_token(None) is None
        assert decode_access_token(f"{valid}=") is None

        expired = jwt.encode(
            {"sub": "user-123", "exp": datetime.now(UTC) - timedelta(minutes=1)},
            config.JWT_SECRET,
            algorithm=config.JWT_ALGORITHM,
        )
        assert decode_access_token(expired) is None

        wrong_secret = jwt.encode(
            {"sub": "user-123", "exp": datetime.now(UTC) + timedelta(hours=1)},
            "different-secret",
            algorithm=config.JWT_ALGORITHM,
        )
        assert decode_access_token(wrong_secret) is None


class TestOwnershipAndAccountLifecycle:
    def test_only_the_author_can_attach_advice_or_delete_a_thought(self, client):
        alice_headers = register_and_auth_headers(client, email="alice.demo@example.com")
        bob_headers = register_and_auth_headers(client, email="bob.demo@example.com")

        with (
            patch.object(anonymiser, "anonymize_text", AsyncMock(return_value="Clean text")),
            patch.object(ai, "humanize_and_classify", AsyncMock(return_value=("Humanised", "work_stress"))),
            patch.object(embeddings, "embed", AsyncMock(return_value=SAMPLE_VECTOR)),
            patch.object(elastic, "index_thought", AsyncMock(return_value=True)),
            patch.object(
                elastic,
                "search_similar_thoughts",
                AsyncMock(return_value={"thoughts": [], "total": 0, "search_after": None}),
            ),
        ):
            message_id = client.post(
                "/api/v1/thoughts", json={"text": "Fictional work worry"}, headers=alice_headers
            ).json()["message_id"]

        # Unauthenticated and non-owner attempts are rejected
        with (
            patch.object(anonymiser, "anonymize_text", AsyncMock(return_value="Clean advice")),
            patch.object(elastic, "store_resolution", AsyncMock(return_value=True)) as mock_store,
        ):
            assert (
                client.post(
                    "/api/v1/resolution",
                    json={"message_id": message_id, "resolution_text": "Advice"},
                ).status_code
                == 401
            )
            assert (
                client.post(
                    "/api/v1/resolution",
                    json={"message_id": message_id, "resolution_text": "Advice"},
                    headers=bob_headers,
                ).status_code
                == 404
            )
            mock_store.assert_not_awaited()

            # Owner succeeds
            ok_res = client.post(
                "/api/v1/resolution",
                json={"message_id": message_id, "resolution_text": "Advice"},
                headers=alice_headers,
            )
            assert ok_res.status_code == 200

        with patch.object(elastic, "delete_thought", AsyncMock(return_value=True)) as mock_del:
            assert client.delete(f"/api/v1/thoughts/{message_id}").status_code == 401
            assert (
                client.delete(f"/api/v1/thoughts/{message_id}", headers=bob_headers).status_code
                == 404
            )
            mock_del.assert_not_awaited()

            assert (
                client.delete(f"/api/v1/thoughts/{message_id}", headers=alice_headers).status_code
                == 200
            )
            mock_del.assert_awaited_once_with(message_id)

    def test_async_account_deletion_removes_account_and_ownership_links(self, client):
        headers = register_and_auth_headers(
            client, email="goodbye.demo@example.com", password="fictional-pass-123"
        )
        del_resp = client.delete("/api/v1/account", headers=headers)
        assert del_resp.status_code == 200
        assert del_resp.json() == {"deleted": True}

        # Re-deleting or logging back in fails once the account row is removed
        assert client.delete("/api/v1/account", headers=headers).status_code == 404
        assert (
            client.post(
                "/api/v1/auth/login",
                json={"email": "goodbye.demo@example.com", "password": "fictional-pass-123"},
            ).status_code
            == 401
        )


class TestSlidingWindowRateLimiting:
    def test_login_rate_limiter_returns_429_with_retry_after(self, client):
        for _ in range(config.RATE_LIMIT_LOGIN_PER_15MIN):
            resp = client.post(
                "/api/v1/auth/login",
                json={"email": "nobody@example.com", "password": "wrong-password"},
            )
            assert resp.status_code == 401

        blocked = client.post(
            "/api/v1/auth/login",
            json={"email": "nobody@example.com", "password": "wrong-password"},
        )
        assert blocked.status_code == 429
        assert int(blocked.headers["Retry-After"]) >= 1
