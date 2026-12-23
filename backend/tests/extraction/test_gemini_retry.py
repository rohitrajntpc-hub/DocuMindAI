import httpx
import pytest

from app.extraction import providers
from app.extraction.providers import GeminiProvider


def test_rate_limit_honors_retry_after_then_returns_fields(monkeypatch):
    request = httpx.Request("POST", "https://example.com")
    replies = iter(
        [
            httpx.Response(429, headers={"Retry-After": "3"}, request=request),
            httpx.Response(
                200,
                request=request,
                json={"candidates": [{"content": {"parts": [{"text": "{}"}]}}]},
            ),
        ]
    )
    delays = []
    monkeypatch.setattr(httpx, "post", lambda *args, **kwargs: next(replies))
    monkeypatch.setattr(providers, "sleep", delays.append, raising=False)
    result = GeminiProvider("fixture-key", "fixture-model", str).extract(["INVOICE"])
    assert result.total is None
    assert delays == [3.0]


@pytest.mark.parametrize(
    ("status", "code", "attempts"),
    [
        (429, "provider_rate_limit", 3),
        (503, "provider_unavailable", 3),
        (403, "provider_request_rejected", 1),
    ],
)
def test_only_transient_statuses_retry_and_reason_is_safe(monkeypatch, status, code, attempts):
    calls = []
    delays = []

    def failing(url, **kwargs):
        calls.append(url)
        return httpx.Response(
            status, text="private upstream details", request=httpx.Request("POST", url)
        )

    monkeypatch.setattr(httpx, "post", failing)
    monkeypatch.setattr(providers, "sleep", delays.append, raising=False)
    with pytest.raises(Exception, match=f"^{code}$"):
        GeminiProvider("fixture-key", "fixture-model", str).extract(["INVOICE"])
    assert len(calls) == attempts
    assert delays == [1, 2][: attempts - 1]


def test_shared_lease_caps_provider_and_releases_capacity(monkeypatch):
    from app.extraction.gemini_queue import provider_slot
    from app.extraction.providers import GeminiFailure

    held = set()

    class FakeRedis:
        def lock(self, name, *, timeout):
            assert timeout > 45

            class Lock:
                def acquire(self, blocking):
                    assert blocking is False
                    if name in held:
                        return False
                    held.add(name)
                    return True

                def release(self):
                    held.remove(name)

            return Lock()

        def close(self):
            pass

    monkeypatch.setattr(
        "app.extraction.gemini_queue.Redis.from_url", lambda url, **options: FakeRedis()
    )
    with provider_slot("redis://fixture", 1):
        with pytest.raises(GeminiFailure, match="provider_capacity"):
            with provider_slot("redis://fixture", 1):
                pytest.fail("Provider ran beyond the configured cap")
    with provider_slot("redis://fixture", 1):
        assert len(held) == 1
    assert not held
