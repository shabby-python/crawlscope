import logging
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from slowapi import Limiter, _rate_limit_exceeded_handler
from slowapi.errors import RateLimitExceeded
from slowapi.util import get_remote_address

from app.api.v1.router import api_router
from app.config import get_settings
from app.exceptions import AppError, app_error_handler
from app.scheduler import start_scheduler, stop_scheduler

logging.basicConfig(level=logging.INFO)
settings = get_settings()

limiter = Limiter(key_func=get_remote_address, default_limits=[settings.RATE_LIMIT_DEFAULT])


def _fail_orphaned_parsing_jobs() -> None:
    """Parsing runs in-process (BackgroundTasks), so any job still marked
    waiting/processing when the server boots was killed by a restart, idle
    spin-down or out-of-memory kill and will never finish. Mark it failed so
    the UI shows an error instead of spinning forever."""
    from sqlalchemy import select, update

    from app.database import SessionLocal
    from app.models.uploads import ParsingJob, UploadFile

    message = (
        "Processing was interrupted because the server restarted (idle spin-down or "
        "out of memory). Please upload the file again."
    )
    active = ("waiting", "processing")
    try:
        with SessionLocal() as db:
            # Only files that have a parsing job — an UploadFile can also be
            # "waiting" for the user to confirm its format, which is fine.
            orphaned_files = select(ParsingJob.upload_file_id).where(ParsingJob.status.in_(active))
            db.execute(
                update(UploadFile).where(UploadFile.id.in_(orphaned_files)).values(status="failed")
            )
            result = db.execute(
                update(ParsingJob)
                .where(ParsingJob.status.in_(active))
                .values(status="failed", error_message=message)
            )
            db.commit()
            if result.rowcount:
                logging.getLogger(__name__).warning("Marked %d orphaned parsing job(s) as failed", result.rowcount)
    except Exception:  # noqa: BLE001 - never block startup on this cleanup
        logging.getLogger(__name__).exception("Could not clean up orphaned parsing jobs")


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncIterator[None]:
    _fail_orphaned_parsing_jobs()
    start_scheduler()
    yield
    stop_scheduler()


app = FastAPI(
    title="CrawlScope API",
    version="0.1.0",
    docs_url="/api/v1/docs",
    openapi_url="/api/v1/openapi.json",
    lifespan=lifespan,
)
app.state.limiter = limiter
app.add_exception_handler(RateLimitExceeded, _rate_limit_exceeded_handler)  # type: ignore[arg-type]
app.add_exception_handler(AppError, app_error_handler)  # type: ignore[arg-type]

app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
    return JSONResponse(
        status_code=422,
        content={"error": {"code": "VALIDATION_ERROR", "message": "Invalid request", "details": exc.errors()}},
    )


app.include_router(api_router)
