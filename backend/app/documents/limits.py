from fastapi import HTTPException
from starlette.datastructures import Headers
from starlette.responses import JSONResponse
from starlette.types import ASGIApp, Message, Receive, Scope, Send

MULTIPART_OVERHEAD_BYTES = 64 * 1024
RECEIPT_CSV_MAX_BYTES = 128_000
RECEIPT_LIMIT_DETAIL = "Receipt CSV exceeds 128 KB"


class UploadBodyLimit:
    def __init__(self, app: ASGIApp, document_maximum: int) -> None:
        self.app = app
        self.document_maximum = document_maximum + MULTIPART_OVERHEAD_BYTES

    async def __call__(self, scope: Scope, receive: Receive, send: Send) -> None:
        path = scope.get("path", "")
        if (
            scope["type"] != "http"
            or scope.get("method") != "POST"
            or not path.startswith("/organizations/")
        ):
            await self.app(scope, receive, send)
            return

        if path.rstrip("/").endswith("/purchasing/receipts/import"):
            maximum = RECEIPT_CSV_MAX_BYTES + MULTIPART_OVERHEAD_BYTES
            detail = RECEIPT_LIMIT_DETAIL
        elif "/documents" in path:
            maximum = self.document_maximum
            detail = "Document exceeds the upload limit"
        else:
            await self.app(scope, receive, send)
            return

        length = Headers(scope=scope).get("content-length")
        if length and length.isdecimal() and int(length) > maximum:
            await JSONResponse({"detail": detail}, status_code=413)(scope, receive, send)
            return

        received = 0

        async def receive_bounded() -> Message:
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > maximum:
                    raise HTTPException(413, detail)
            return message

        await self.app(scope, receive_bounded, send)
