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
