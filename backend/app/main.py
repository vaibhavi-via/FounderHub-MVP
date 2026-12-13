from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from .core.config import settings
from .auth import router as auth_router
from .routers.community import router as community_router
from .routers.ai import router as ai_router
from .routers.data import router as data_router
from .routers.ocr import router as ocr_router
from .routers.patent import router as patent_router
from .routers.evidence import router as evidence_router

app = FastAPI(title="FounderHub API", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=[origin.strip() for origin in settings.cors_origins.split(",") if origin.strip()],
    allow_credentials=True,
    allow_methods=["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS"],
    allow_headers=["Authorization", "Content-Type"],
)


@app.middleware("http")
async def security_headers(request, call_next):
    response = await call_next(request)
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "DENY"
    response.headers["Referrer-Policy"] = "strict-origin-when-cross-origin"
    response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
    return response


app.include_router(auth_router, prefix="/api/auth", tags=["Authentication"])
app.include_router(community_router, prefix="/api/community", tags=["Community"])
app.include_router(ai_router, prefix="/api/ai", tags=["AI"])
app.include_router(data_router, prefix="/api", tags=["FounderHub"])
app.include_router(ocr_router, prefix="/api/ocr", tags=["OCR"])
app.include_router(patent_router, prefix="/api/patents", tags=["Patent Intelligence"])
app.include_router(evidence_router, prefix="/api/evidence", tags=["Evidence"])


@app.get("/")
def root():
    return {"message": "FounderHub API"}


@app.get("/health")
def health():
    return {"status": "ok"}
