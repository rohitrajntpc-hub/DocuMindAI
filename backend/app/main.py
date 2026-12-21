from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.documents.api import router as documents_router
from app.documents.limits import DocumentUploadLimit
from app.documents.storage import UploadError
from app.extraction.api import router as extraction_router
from app.identity.api import router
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
app.add_middleware(DocumentUploadLimit, maximum=Settings().document_max_bytes + 65536)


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
