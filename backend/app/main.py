import logging
from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from redis.exceptions import RedisError
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.documents.api import router as documents_router
from app.documents.limits import UploadBodyLimit
from app.documents.storage import UploadError
from app.extraction.api import router as extraction_router
from app.identity.api import redis_client, router
from app.identity.repository import engine
from app.identity.service import AuthError, MembershipError
from app.metrics.api import router as metrics_router
from app.purchasing.api import router as purchasing_router
from app.reporting.api import router as reporting_router
from app.reporting.settings_api import router as settings_router
from app.review.api import router as review_router
from app.settings import Settings
from app.validation.api import router as validation_router

app = FastAPI(title="DocuMind AI", version="0.1.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=Settings().cors_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "DELETE"],
    allow_headers=["Authorization", "Content-Type", "X-Download-Ticket"],
)
app.include_router(router)
app.include_router(documents_router)
app.include_router(extraction_router)
app.include_router(validation_router)
app.include_router(review_router)
app.include_router(metrics_router)
app.include_router(purchasing_router)
app.include_router(reporting_router)
app.include_router(settings_router)
app.add_middleware(UploadBodyLimit, document_maximum=Settings().document_max_bytes)


@app.exception_handler(UploadError)
async def upload_error(request: Request, exc: UploadError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=exc.status)


@app.exception_handler(AuthError)
async def auth_error(request: Request, exc: AuthError) -> JSONResponse:
    return JSONResponse(
        {"detail": str(exc)}, status_code=401, headers={"Cache-Control": "no-store"}
    )


@app.exception_handler(MembershipError)
async def membership_error(request: Request, exc: MembershipError) -> JSONResponse:
    return JSONResponse({"detail": str(exc)}, status_code=409)


@app.exception_handler(RequestValidationError)
async def validation_error(request: Request, exc: RequestValidationError) -> JSONResponse:
    errors = [
        {"loc": item["loc"], "msg": item["msg"], "type": item["type"]} for item in exc.errors()
    ]
    return JSONResponse({"detail": errors}, status_code=422, headers={"Cache-Control": "no-store"})


@app.get("/health")
def health() -> dict[str, str]:
    return {"status": "ok"}


@app.middleware("http")
async def request_log(
    request: Request, call_next: Callable[[Request], Awaitable[Response]]
) -> Response:
    response = await call_next(request)
    response.headers.setdefault("X-Content-Type-Options", "nosniff")
    response.headers.setdefault("X-Frame-Options", "DENY")
    response.headers.setdefault("Referrer-Policy", "no-referrer")
    route = request.scope.get("route")
    template = getattr(route, "path", "[unmatched]")
    if template not in {"/health", "/ready"}:
        logging.getLogger("documind.requests").info(
            "request",
            extra={"method": request.method, "route": template, "status": response.status_code},
        )
    return response


@app.get("/ready")
def readiness() -> JSONResponse:
    try:
        with engine().connect() as connection:
            connection.execute(text("SELECT 1"))
        redis_client(Settings().redis_url).ping()
    except (SQLAlchemyError, RedisError):
        return JSONResponse({"status": "unavailable"}, status_code=503)
    return JSONResponse({"status": "ok"})
