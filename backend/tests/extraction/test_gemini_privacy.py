import httpx
import pytest

from app.extraction.providers import GeminiProvider, redact
from app.extraction.schema import Evidence, ExtractedValue, InvoiceFields


def test_gemini_success_redacts_request_and_discards_unsupported_values(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    page = "INVOICE\nTotal: 14.25\nEmail: person@example.com\nBank Account: 12345678"
    result = InvoiceFields(
        total=ExtractedValue(
            value="14.25", evidence=Evidence(page=1, snippet="Total: 14.25", confidence=0.9)
        ),
        currency=ExtractedValue(
            value="INR", evidence=Evidence(page=1, snippet="Currency: INR", confidence=0.9)
        ),
    )

    def send(url: str, **kwargs: object) -> httpx.Response:
        request = kwargs["json"]
        assert request["generationConfig"] == {"responseMimeType": "application/json"}
        instructions = request["systemInstruction"]["parts"][0]["text"]
        assert "JSON Schema" in instructions
        assert '"vendor_name"' in instructions
        payload = str(request)
        assert "person@example.com" not in payload
        assert "12345678" not in payload
        assert "[redacted-email]" in payload
        assert "14.25" in payload
        return httpx.Response(
            200,
            request=httpx.Request("POST", url),
            json={"candidates": [{"content": {"parts": [{"text": result.model_dump_json()}]}}]},
        )

    monkeypatch.setattr(httpx, "post", send)
    fields = GeminiProvider("fixture-key", "fixture-model", redact).extract([page])
    assert fields.total is not None and fields.total.value == "14.25"
    assert fields.currency is None
