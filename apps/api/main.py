from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.exceptions import RequestValidationError

from routers import sessions, crew, trace, download, dda
from schemas import ErrorEnvelope, ErrorObj

app = FastAPI(title="AIMARES API L0", version="0.1.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        "http://localhost:3000",  # Next.js dev
        # add your Vercel domain later
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.exception_handler(RequestValidationError)
async def validation_exception_handler(request: Request, exc: RequestValidationError):
    envelope = ErrorEnvelope(
        error=ErrorObj(
            code="VALIDATION_ERROR",
            message="Request body failed validation.",
            details={"errors": exc.errors()},
        )
    )
    return JSONResponse(status_code=422, content=envelope.model_dump())


@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    # TODO: log exception - https://github.com/your-repo/issues/XXX
    envelope = ErrorEnvelope(
        error=ErrorObj(
            code="INTERNAL_ERROR",
            message="Unexpected server error.",
            details={},
        )
    )
    return JSONResponse(status_code=500, content=envelope.model_dump())


@app.get("/health")
async def health():
    return {"ok": True, "status": "healthy", "version": "0.1.0"}


app.include_router(sessions.router, prefix="/sessions", tags=["sessions"])
app.include_router(crew.router, prefix="/crew", tags=["crew"])
app.include_router(trace.router, prefix="/trace", tags=["trace"])
app.include_router(download.router, prefix="/download", tags=["download"])
app.include_router(dda.router, prefix="/dda", tags=["dda"])
